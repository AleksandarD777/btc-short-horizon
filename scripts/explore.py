"""Exploration on pre-cutoff data: targets, autocorrelation, lead-lag, H1.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/explore.py

Needs $DATA_DIR/derived/grid_1s.parquet from build_grid.py (pre-cutoff only).
Reads raw data one hour at a time. Writes reports/exploration.md and four
plots to reports/figures/.
"""

import os
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from research import plots
from research.data import REPO_DIR, US_PER_HOUR, iter_hours, load_period
from research.explore import (
    CLASSES,
    QUANTILES,
    autocorr,
    bootstrap_hours,
    boundary_class,
    cross_corr,
    distribution_stats,
    event_windows,
    hour_sums,
    log_returns_bp,
    per_second,
    share_above,
    window_has_funding,
)
from research.gaps import us_label
from research.grid import mid_asof

FIGURE_DIR = REPO_DIR / "reports" / "figures"
HORIZONS_S = [5, 30]
THETAS_BP = {5: [0.25, 0.5, 1.0, 1.5, 2.0, 3.0], 30: [0.5, 1.0, 2.0, 2.5, 3.0, 5.0]}
MAX_ACF_LAG_S = 60
STEP_US = 100_000  # 100 ms returns for the lead-lag
MAX_XCORR_STEPS = 20  # ±2 s
BEFORE_S, AFTER_S = 180, 60  # event window around each boundary
BASELINE = slice(0, 120)  # -180..-60 s
LAST_10S = slice(170, 180)  # -10..0 s
N_BOOT = 1000
MEASURES = {"Trades per second": "trades", "Volume (BTC/s)": "volume"}
SEED = 7


def load_grid(data_dir: Path, cutoff_us: int) -> dict[str, np.ndarray]:
    """Read the 1 s grid and refuse it if it reaches the holdout."""
    table = pq.read_table(data_dir / "derived" / "grid_1s.parquet")
    grid = {c: table[c].to_numpy(zero_copy_only=False) for c in table.column_names}
    if grid["t"].max() >= cutoff_us:
        raise SystemExit("grid_1s.parquet reaches the holdout cutoff; rebuild it")
    return grid


def mid_on_steps(data_dir, venue, steps_us, start_us, end_us) -> np.ndarray:
    """Return the as-of mid of one venue's bookTicker on a fine time grid."""
    out = np.full(len(steps_us), np.nan)
    carry_ts, carry_mid = np.empty(0, dtype=np.int64), np.empty(0)
    for hour, rows in iter_hours(
        data_dir, venue, "bookTicker", start_us, end_us, ["bid_px", "ask_px"]
    ):
        ts = np.concatenate([carry_ts, rows["ts_local"].to_numpy()])
        mid = (rows["bid_px"].to_numpy() + rows["ask_px"].to_numpy()) / 2
        mid = np.concatenate([carry_mid, mid])
        lo, hi = np.searchsorted(steps_us, [hour, hour + US_PER_HOUR])
        out[lo:hi] = mid_asof(ts, mid, steps_us[lo:hi])
        carry_ts, carry_mid = ts[-1:], mid[-1:]
    return out


def lead_lag(data_dir: Path, grid: dict) -> tuple[np.ndarray, np.ndarray]:
    """Return lags (ms) and corr(perp r(t), spot r(t+k)) of 100 ms returns."""
    first, last = int(grid["t"][0]), int(grid["t"][-1])
    steps = np.arange(first, last + 1, STEP_US, dtype=np.int64)
    # A 100 ms step is usable when its 1 s grid point was kept by the mask.
    keep = grid["keep"][(steps - first) // 1_000_000]
    returns = {}
    for venue in ["binance_spot", "binance_um"]:
        mid = mid_on_steps(data_dir, venue, steps, first, last + 1)
        r = log_returns_bp(mid)
        r[~keep] = np.nan
        r[1:][~keep[:-1]] = np.nan  # the step starts in a dropped second
        returns[venue] = r
        print(f"  100 ms mids for {venue}", flush=True)
    ccf = cross_corr(returns["binance_um"], returns["binance_spot"], MAX_XCORR_STEPS)
    lags_ms = np.arange(-MAX_XCORR_STEPS, MAX_XCORR_STEPS + 1) * STEP_US // 1000
    return lags_ms, ccf


def activity(data_dir: Path, first_s: int, n_s: int) -> dict[str, np.ndarray]:
    """Return spot trades/s, volume and signed flow per second of trade time T."""
    sums = {"trades": [], "volume": [], "signed": []}
    start_us, end_us = first_s * 1_000_000, (first_s + n_s) * 1_000_000
    # T is ~0.1 s before ts_local, so read one hour more on each side.
    for _, rows in iter_hours(
        data_dir,
        "binance_spot",
        "aggTrade",
        start_us - US_PER_HOUR,
        end_us + US_PER_HOUR,
        ["ts_trade", "qty", "is_buyer_maker"],
    ):
        t = rows["ts_trade"].to_numpy()
        qty = rows["qty"].to_numpy()
        # The buyer is the taker when the buyer is not the maker.
        sign = np.where(rows["is_buyer_maker"].to_numpy(), -1.0, 1.0)
        sums["trades"].append(per_second(t, None, first_s, n_s))
        sums["volume"].append(per_second(t, qty, first_s, n_s))
        sums["signed"].append(per_second(t, qty * sign, first_s, n_s))
    return {k: np.sum(v, axis=0) for k, v in sums.items()}


def boundaries(grid: dict) -> dict[str, np.ndarray]:
    """Return boundary seconds per class whose whole window has no masked second."""
    first_s = int(grid["t"][0]) // 1_000_000
    kept_s = grid["keep"]
    candidates = np.arange(
        -(-(first_s + BEFORE_S) // 60) * 60,
        first_s + len(kept_s) - AFTER_S,
        60,
    )
    # A boundary is usable only if every second in its window was kept.
    bad = np.concatenate([[0], np.cumsum(~kept_s)])
    out = {c: [] for c in CLASSES}
    for b in candidates:
        for event, cls in [(b, boundary_class(b)), (b + 30, "placebo :30")]:
            lo, hi = event - BEFORE_S - first_s, event + AFTER_S - first_s
            if lo < 0 or hi > len(kept_s) or bad[hi] - bad[lo]:
                continue
            out[cls].append(event)
    return {c: np.array(v, dtype=np.int64) for c, v in out.items()}


def event_study(grid: dict, act: dict, events: dict, rng) -> tuple:
    """Return plot curves and H1 table rows, with and without funding windows."""
    first_s = int(grid["t"][0]) // 1_000_000
    # Every class twice: all events, and only those whose window holds no
    # funding settlement (for hourly: the 00, 08 and 16 UTC boundaries).
    groups = {}
    for cls, ev in events.items():
        groups[cls] = ev
        groups[f"{cls}, no funding"] = ev[~window_has_funding(ev, BEFORE_S, AFTER_S)]
    hours = np.unique(np.concatenate(list(events.values())) // 3600)
    curves, stats = {}, {}
    for label, key in MEASURES.items():
        sums = {
            g: hour_sums(
                event_windows(act[key], first_s, ev, BEFORE_S, AFTER_S), ev, hours
            )
            for g, ev in groups.items()
        }
        # Each group is compared with the placebo from the same funding set.
        result = {}
        for suffix in ["", ", no funding"]:
            part = {
                g: s
                for g, s in sums.items()
                if g.endswith(", no funding") == bool(suffix)
            }
            result |= bootstrap_hours(
                part, f"placebo :30{suffix}", LAST_10S, BASELINE, N_BOOT, rng
            )
        curves[label] = {g: r["curve"] for g, r in result.items()}
        stats[key] = result
    rows = []
    for g, ev in groups.items():
        signed = event_windows(act["signed"], first_s, ev, BEFORE_S, AFTER_S)
        rows.append(
            {
                "class": g,
                "n": len(ev),
                "hours": len(np.unique(ev // 3600)),
                "trades": stats["trades"][g],
                "volume": stats["volume"][g],
                "signed_last10": float(signed[:, LAST_10S].mean()),
            }
        )
    return curves, rows


def fmt_q(stats: dict) -> str:
    """Format the quantiles of a stats dict as a table row."""
    return " | ".join(f"{stats['quantiles'][q]:.2f}" for q in QUANTILES)


def markdown(target_stats, shares, acfs, lags_ms, ccf, h1_rows, period_text) -> str:
    """Return reports/exploration.md."""
    out = ["## Exploration (pre-cutoff data)\n", period_text + "\n"]
    out.append("### Targets\n")
    head = " | ".join(f"q{q * 100:g}" for q in QUANTILES)
    out.append(f"| | n | exact zeros | std (bp) | excess kurtosis | {head} |")
    out.append("|---" * (5 + len(QUANTILES)) + "|")
    for h, s in target_stats.items():
        out.append(
            f"| y{h} | {s['n']:,} | {s['zero_share']:.1%} | {s['std']:.2f} | "
            f"{s['excess_kurtosis']:.1f} | {fmt_q(s)} |"
        )
    out.append("\nShare of kept points with |y| > θ:\n")
    for h, by_theta in shares.items():
        cells = ", ".join(f"θ={t:g} bp: {v:.1%}" for t, v in by_theta.items())
        out.append(f"- y{h}: {cells}")
    out.append("\n![Targets](reports/figures/target_hist.png)\n")

    out.append("### Autocorrelation (lags in s)\n")
    out.append("| | lag 1 | 5 | 10 | 20 | 30 | 31 | 45 | 60 |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    for label, acf in acfs.items():
        cells = " | ".join(f"{acf[k - 1]:+.3f}" for k in [1, 5, 10, 20, 30, 31, 45, 60])
        out.append(f"| {label} | {cells} |")
    out.append("\n![Autocorrelation](reports/figures/target_acf.png)\n")

    out.append("### Spot-perp lead-lag (100 ms mid returns)\n")
    peak = int(np.nanargmax(ccf))
    out.append(
        f"corr(perp r(t), spot r(t+k)) peaks at k = {lags_ms[peak]:+d} ms "
        f"({ccf[peak]:.3f}); at k = 0: {ccf[len(ccf) // 2]:.3f}.\n"
    )
    cells = ", ".join(
        f"{lag:+d} ms: {c:.3f}"
        for lag, c in zip(lags_ms, ccf, strict=True)
        if abs(lag) <= 500
    )
    out.append(f"Within ±500 ms: {cells}.\n")
    out.append("![Lead-lag](reports/figures/spot_perp_xcorr.png)\n")

    out.append("### H1: activity in the last 10 s before a boundary\n")
    out.append(
        "Spot aggTrade on exchange trade time T. Ratio = mean in −10…0 s / mean "
        "in −180…−60 s; Δ = ratio − placebo ratio (same funding set), 95% "
        "bootstrap CI resampling whole UTC hours, paired with the placebo. "
        "*No funding* drops events whose window holds a funding settlement "
        "(00, 08, 16 UTC). Signed flow: mean taker buy − sell in −10…0 s.\n"
    )
    for suffix, title in [("", "All boundaries"), (", no funding", "No funding")]:
        out.append(f"**{title}**\n")
        out.append(
            "| class | events | hours | trades ratio | Δ trades [95% CI] "
            "| volume ratio | Δ volume [95% CI] | signed flow (BTC/s) |"
        )
        out.append("|---|---|---|---|---|---|---|---|")
        for r in h1_rows:
            if r["class"].endswith(", no funding") != bool(suffix):
                continue
            t, v = r["trades"], r["volume"]
            out.append(
                f"| {r['class'].removesuffix(suffix)} | {r['n']} | {r['hours']} "
                f"| {t['ratio']:.2f} | {t['diff'][0]:+.2f} "
                f"[{t['diff'][1]:+.2f}, {t['diff'][2]:+.2f}] | {v['ratio']:.2f} "
                f"| {v['diff'][0]:+.2f} [{v['diff'][1]:+.2f}, {v['diff'][2]:+.2f}] "
                f"| {r['signed_last10']:+.3f} |"
            )
        out.append("")
    out.append("\n![Event study, trades](reports/figures/event_study.png)\n")
    out.append("![Event study, volume](reports/figures/event_study_volume.png)\n")
    return "\n".join(out) + "\n"


def main() -> int:
    """Run the exploration; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    period = load_period()
    grid = load_grid(data_dir, period.cutoff_us)
    rng = np.random.default_rng(SEED)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    kept = grid["keep"]

    # 1. Target distribution.
    y = {h: np.where(kept, grid[f"y{h}"], np.nan) for h in HORIZONS_S}
    target_stats = {h: distribution_stats(v) for h, v in y.items()}
    shares = {h: share_above(y[h], THETAS_BP[h]) for h in HORIZONS_S}
    plots.target_histograms(y, clip_bp=20).savefig(
        FIGURE_DIR / "target_hist.png", dpi=110
    )

    # 2. Autocorrelation, with 1 s returns to separate overlap from dependence.
    r1 = log_returns_bp(grid["mid"])
    r1[~kept] = np.nan
    acfs = {"1 s return": autocorr(r1, MAX_ACF_LAG_S)}
    acfs |= {f"y{h}": autocorr(y[h], MAX_ACF_LAG_S) for h in HORIZONS_S}
    plots.target_autocorr(acfs, HORIZONS_S).savefig(
        FIGURE_DIR / "target_acf.png", dpi=110
    )
    print("  targets and autocorrelation done", flush=True)

    # 3. Spot-perp lead-lag.
    lags_ms, ccf = lead_lag(data_dir, grid)
    plots.lead_lag(lags_ms, ccf).savefig(FIGURE_DIR / "spot_perp_xcorr.png", dpi=110)

    # 4. H1 event study.
    first_s = int(grid["t"][0]) // 1_000_000
    act = activity(data_dir, first_s, len(grid["t"]))
    events = boundaries(grid)
    curves, h1_rows = event_study(grid, act, events, rng)
    offsets = np.arange(-BEFORE_S, AFTER_S) + 0.5  # bin centres
    counts = {r["class"]: r["n"] for r in h1_rows}
    shown = ["hourly", "hourly, no funding", "15 min", "5 min", "minute", "placebo :30"]
    curves = {m: {g: c[g] for g in shown} for m, c in curves.items()}
    plots.event_study(offsets, curves["Trades per second"], counts, "trades").savefig(
        FIGURE_DIR / "event_study.png", dpi=110
    )
    plots.event_study(offsets, curves["Volume (BTC/s)"], counts, "volume").savefig(
        FIGURE_DIR / "event_study_volume.png", dpi=110
    )

    period_text = (
        f"Kept grid points from {us_label(int(grid['t'][0]))} to "
        f"{us_label(int(grid['t'][-1]))} ({kept.sum():,} of {len(kept):,}). "
        "Rerun at freeze; numbers here are preliminary."
    )
    text = markdown(target_stats, shares, acfs, lags_ms, ccf, h1_rows, period_text)
    (REPO_DIR / "reports" / "exploration.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
