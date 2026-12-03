"""Exploration on pre-cutoff data: targets, autocorrelation, lead-lag, H1.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/explore.py

Needs $DATA_DIR/derived/grid_1s.parquet from build_grid.py (pre-cutoff only).
Reads raw data one hour at a time. Writes reports/exploration.md and its
plots to reports/figures/. The feature-decile plot also needs
$DATA_DIR/derived/features_1s.parquet from build_features.py.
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
    bin_hour_sums,
    bootstrap_bin_means,
    bootstrap_hours,
    boundary_class,
    cross_corr,
    distribution_stats,
    event_windows,
    hour_sums,
    log_returns_bp,
    per_second,
    quantile_bins,
    share_above,
    window_has_funding,
)
from research.features import FEATURES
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
FIRST_10S = slice(180, 190)  # 0..+10 s
N_BOOT = 1000
MEASURES = {
    "Trades per second": "trades",
    "Volume (BTC/s)": "volume",
    "|1 s mid return| (bp)": "abs_return",
}
SEED = 7
N_DECILES = 10
# What each decile shape shows, written after looking at the plot. Reread
# against the figure whenever the data is rerun (e.g. at freeze).
DECILE_NOTES = {
    "spot_imbalance": "Steepest feature; rises steadily across all deciles",
    "perp_imbalance": "Almost a straight line; a bit flatter than spot",
    "spot_ofi_1s": "Rising; steepest in the outer deciles, flat in 4–8",
    "spot_ofi_5s": "Rising but levels off from decile 7; half the 1 s spread",
    "perp_ofi_1s": "Like spot OFI 1 s: flat middle, steep tails",
    "perp_ofi_5s": "Rising, flattening at the top; weaker than 1 s",
    "spot_trade_imb_1s": "Flat around 0 in deciles 4–7 (21% exact 0), signal in tails",
    "spot_trade_imb_5s": "Weakest flow feature; shallow rise, wide bands",
    "perp_trade_imb_1s": "Rising, tails steeper; a bit stronger than spot",
    "perp_trade_imb_5s": "Shallow steady rise; weaker than 1 s",
    "spot_ret_1s": "Only the tails move (71% exact 0): same-direction on its own",
    "spot_ret_1_5s": "Weak, shallow rise; decile 10 dips below 9 (bands overlap)",
    "perp_ret_1s": "Like spot 1 s return: flat middle, same-direction tails",
    "basis_bp": "Flat in deciles 3–9; only the extremes lean toward closing the gap",
}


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


def event_study(grid: dict, series: dict, events: dict, rng) -> tuple:
    """Return plot curves and table rows for every class, with and without funding.

    Hourly, 15 min and 5 min boundaries are compared with plain minute
    boundaries, which sit at the same seconds of the minute; the :30 placebo
    is kept only as a rough check on the minute class.
    """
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
                event_windows(series[key], first_s, ev, BEFORE_S, AFTER_S), ev, hours
            )
            for g, ev in groups.items()
        }
        result = {"before": {}, "after": {}, "check": {}}
        for suffix in ["", ", no funding"]:
            part = {
                g: s
                for g, s in sums.items()
                if g.endswith(", no funding") == bool(suffix)
            }
            ref = f"minute{suffix}"
            for name, window in [("before", LAST_10S), ("after", FIRST_10S)]:
                result[name] |= bootstrap_hours(
                    part, ref, window, BASELINE, N_BOOT, rng
                )
            pair = {g: part[g] for g in [ref, f"placebo :30{suffix}"]}
            result["check"] |= bootstrap_hours(
                pair, f"placebo :30{suffix}", LAST_10S, BASELINE, N_BOOT, rng
            )
        curves[label] = {g: r["curve"] for g, r in result["before"].items()}
        stats[key] = result
    rows = []
    for g, ev in groups.items():
        signed = event_windows(series["signed"], first_s, ev, BEFORE_S, AFTER_S)
        row = {
            "class": g,
            "n": len(ev),
            "hours": len(np.unique(ev // 3600)),
            "signed_last10": float(signed[:, LAST_10S].mean()),
        }
        for key in MEASURES.values():
            row[key] = {name: stats[key][name].get(g) for name in stats[key]}
        rows.append(row)
    return curves, rows


def feature_deciles(data_dir: Path, grid: dict, rng) -> dict[str, tuple]:
    """Return mean y5 per decile of each baseline feature, with hour-block bands.

    Same rows as the baseline: kept by the gap mask, every feature present,
    y5 known. Bins use all pre-cutoff rows at once (descriptive, in-sample).
    """
    table = pq.read_table(data_dir / "derived" / "features_1s.parquet")
    if not np.array_equal(table["t"].to_numpy(), grid["t"]):
        raise SystemExit("grid and features are out of step; rebuild features")
    x = {f: table[f].to_numpy() for f in FEATURES}
    usable = grid["keep"] & np.isfinite(grid["y5"])
    for values in x.values():
        usable &= np.isfinite(values)
    y5 = grid["y5"][usable]
    _, hour_index = np.unique(grid["t"][usable] // US_PER_HOUR, return_inverse=True)
    n_hours = int(hour_index.max()) + 1
    out = {}
    for f in FEATURES:
        values = x[f][usable]
        bins = quantile_bins(values, N_DECILES)
        sums, counts = bin_hour_sums(bins, y5, hour_index, N_DECILES, n_hours)
        curve, spread = bootstrap_bin_means(sums, counts, N_BOOT, rng)
        out[f] = {
            "curve": curve,
            "spread": spread,
            "zero_share": float(np.mean(values == 0)),
        }
    out["_n"] = int(usable.sum()), n_hours
    return out


def deciles_markdown(deciles: dict) -> list[str]:
    """Return the feature-decile section of reports/exploration.md."""
    n_rows, n_hours = deciles["_n"]
    out = ["### Mean y5 by feature decile\n"]
    out.append(
        f"{n_rows:,} grid points (the baseline's rows) over {n_hours} hours, "
        "pre-cutoff and in-sample: the deciles use all rows at once, so this "
        "describes the data, it does not test a forecast. Equal-count bins by "
        "rank; where a feature is often exactly 0, ties are split by time "
        "order, so neighbouring deciles can hold the same value. 95% bands "
        "and the spread CI resample whole UTC hours.\n"
    )
    out.append(
        "| feature | exact 0 | decile 1 (bp) | decile 10 (bp) "
        "| 10 − 1 (bp) [95% CI] | what the shape shows |"
    )
    out.append("|---|---|---|---|---|---|")
    for f in FEATURES:
        r = deciles[f]
        mean = r["curve"][0]
        d, lo, hi = r["spread"]
        out.append(
            f"| {f} | {r['zero_share']:.0%} | {mean[0]:+.3f} | {mean[-1]:+.3f} "
            f"| {d:+.3f} [{lo:+.3f}, {hi:+.3f}] | {DECILE_NOTES[f]} |"
        )
    out.append("\n![Mean y5 by feature decile](reports/figures/feature_deciles.png)\n")
    return out


def fmt_q(stats: dict) -> str:
    """Format the quantiles of a stats dict as a table row."""
    return " | ".join(f"{stats['quantiles'][q]:.2f}" for q in QUANTILES)


def markdown(
    target_stats, shares, acfs, lags_ms, ccf, h1_rows, deciles, period_text
) -> str:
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

    out.append("### Event study around boundaries\n")
    out.append(
        "Ratio = mean in a window / mean in −180…−60 s, per class. Δ = class "
        "ratio − plain-minute ratio: minute boundaries sit at the same seconds "
        "of the minute, so the within-minute cycle cancels. 95% bootstrap CI "
        "resampling whole UTC hours, paired. *No funding* drops events whose "
        "window holds a funding settlement (00, 08, 16 UTC). Trades and volume: "
        "spot aggTrade on exchange trade time T. |r|: mean |1 s spot mid "
        "return| on the `ts_local` grid (about 0.12 s after T).\n"
    )

    def cell(stat: dict | None) -> str:
        if stat is None:
            return "-"
        d = stat["diff"]
        return f"{d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}]"

    for suffix, title in [("", "all boundaries"), (", no funding", "no funding")]:
        rows = [
            r for r in h1_rows if r["class"].endswith(", no funding") == bool(suffix)
        ]
        out.append(f"**H1, last 10 s before the boundary ({title})**\n")
        out.append(
            "| class | events | hours | trades ratio | Δ trades vs minute "
            "| volume ratio | Δ volume vs minute | signed flow (BTC/s) |"
        )
        out.append("|---|---|---|---|---|---|---|---|")
        for r in rows:
            name = r["class"].removesuffix(suffix)
            if name == "placebo :30":
                continue
            t, v = r["trades"]["before"], r["volume"]["before"]
            ref = name == "minute"
            out.append(
                f"| {name} | {r['n']} | {r['hours']} | {t['ratio']:.2f} "
                f"| {'reference' if ref else cell(t)} | {v['ratio']:.2f} "
                f"| {'reference' if ref else cell(v)} | {r['signed_last10']:+.3f} |"
            )
        minute = next(r for r in rows if r["class"] == f"minute{suffix}")
        out.append(
            f"\nRough check, minute vs :30 placebo: Δ trades "
            f"{cell(minute['trades']['check'])}, Δ volume "
            f"{cell(minute['volume']['check'])}. The :30 window sits 20–30 s "
            "after a minute burst, so this mixes the within-minute cycle in.\n"
        )
        out.append(f"**First 10 s after the boundary ({title})**\n")
        out.append(
            "| class | trades ratio | Δ trades vs minute | \\|r\\| ratio "
            "| Δ \\|r\\| vs minute |"
        )
        out.append("|---|---|---|---|---|")
        for r in rows:
            name = r["class"].removesuffix(suffix)
            if name == "placebo :30":
                continue
            t, a = r["trades"]["after"], r["abs_return"]["after"]
            ref = name == "minute"
            out.append(
                f"| {name} | {t['ratio']:.2f} | {'reference' if ref else cell(t)} "
                f"| {a['ratio']:.2f} | {'reference' if ref else cell(a)} |"
            )
        out.append("")
    for name in ["trades", "volume", "abs_return"]:
        out.append(f"![Event study, {name}](reports/figures/event_study_{name}.png)\n")
    out += deciles_markdown(deciles)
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

    # 4. Event study: activity on trade time T, |1 s return| on the grid.
    first_s = int(grid["t"][0]) // 1_000_000
    series = activity(data_dir, first_s, len(grid["t"]))
    series["abs_return"] = np.abs(r1)
    events = boundaries(grid)
    curves, h1_rows = event_study(grid, series, events, rng)
    offsets = np.arange(-BEFORE_S, AFTER_S) + 0.5  # bin centres
    counts = {r["class"]: r["n"] for r in h1_rows}
    panels = [
        ("hourly", "minute"),
        ("hourly, no funding", "minute, no funding"),
        ("15 min", "minute"),
        ("5 min", "minute"),
        ("minute", "placebo :30"),
    ]
    clocks = {
        "trades": "exchange trade time T",
        "volume": "exchange trade time T",
        "abs_return": "ts_local grid, about 0.12 s after T",
    }
    for label, key in MEASURES.items():
        plots.event_study(
            offsets, curves[label], counts, label, panels, clocks[key]
        ).savefig(FIGURE_DIR / f"event_study_{key}.png", dpi=110)

    # 5. Mean y5 by decile of each baseline feature.
    deciles = feature_deciles(data_dir, grid, rng)
    curves_by_feature = {f: deciles[f]["curve"] for f in FEATURES}
    plots.feature_deciles(curves_by_feature, "y5").savefig(
        FIGURE_DIR / "feature_deciles.png", dpi=110
    )

    period_text = (
        f"Kept grid points from {us_label(int(grid['t'][0]))} to "
        f"{us_label(int(grid['t'][-1]))} ({kept.sum():,} of {len(kept):,}). "
        "Rerun at freeze; numbers here are preliminary."
    )
    text = markdown(
        target_stats, shares, acfs, lags_ms, ccf, h1_rows, deciles, period_text
    )
    (REPO_DIR / "reports" / "exploration.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
