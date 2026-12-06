"""Exploration on pre-cutoff data: targets, autocorrelation, lead-lag, H1.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/explore.py

Needs $DATA_DIR/derived/grid_1s.parquet from build_grid.py (pre-cutoff only).
Reads derived data only: also features_1s.parquet (build_features.py) and
activity_1s / mids_100ms (build_series.py). Writes reports/exploration.md
and its plots to reports/figures/.
"""

import os
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from research import plots
from research.data import REPORTS_DIR, US_PER_HOUR, load_model_rows, load_period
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
    dropped_spans,
    event_windows,
    hour_sums,
    hourly_realised_vol,
    log_returns_bp,
    quantile_bins,
    share_above,
    window_has_funding,
)
from research.features import FEATURES
from research.gaps import us_label
from research.grid import US_PER_S
from research.settings import load_research_config
from research.validation import folds_from_config, refuse_holdout

FIGURE_DIR = REPORTS_DIR / "figures"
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
    refuse_holdout(grid["t"], cutoff_us)
    return grid


def lead_lag(grid: dict, mids: pa.Table) -> tuple[np.ndarray, np.ndarray]:
    """Return lags (ms) and corr(perp r(t), spot r(t+k)) of 100 ms returns."""
    first = int(grid["t"][0])
    steps = mids["t"].to_numpy()
    # A 100 ms step is usable when its 1 s grid point was kept by the mask.
    keep = grid["keep"][(steps - first) // US_PER_S]
    returns = {}
    for venue, column in [("binance_spot", "spot_mid"), ("binance_um", "perp_mid")]:
        r = log_returns_bp(mids[column].to_numpy())
        r[~keep] = np.nan
        r[1:][~keep[:-1]] = np.nan  # the step starts in a dropped second
        returns[venue] = r
    ccf = cross_corr(returns["binance_um"], returns["binance_spot"], MAX_XCORR_STEPS)
    lags_ms = np.arange(-MAX_XCORR_STEPS, MAX_XCORR_STEPS + 1) * STEP_US // 1000
    return lags_ms, ccf


def load_series(data_dir: Path, grid: dict) -> tuple[dict, pa.Table]:
    """Read the per-second activity and the 100 ms mids (build_series.py)."""
    act = pq.read_table(data_dir / "derived" / "activity_1s.parquet")
    mids = pq.read_table(data_dir / "derived" / "mids_100ms.parquet")
    first_s = int(grid["t"][0]) // US_PER_S
    if act["t_s"][0].as_py() != first_s or len(act) != len(grid["t"]):
        raise SystemExit("activity_1s and the grid are out of step; rebuild series")
    series = {c: act[c].to_numpy() for c in ["trades", "volume", "signed"]}
    return series, mids


def boundaries(grid: dict) -> dict[str, np.ndarray]:
    """Return boundary seconds per class whose whole window has no masked second."""
    first_s = int(grid["t"][0]) // US_PER_S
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
    first_s = int(grid["t"][0]) // US_PER_S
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


def feature_deciles(data_dir: Path, cutoff_us: int, rng) -> dict[str, tuple]:
    """Return mean y5 per decile of each baseline feature, with hour-block bands.

    Same rows as the baseline: kept by the gap mask, every feature present,
    y5 known. Bins use all pre-cutoff rows at once (descriptive, in-sample).
    """
    rows = load_model_rows(data_dir, cutoff_us, [5], FEATURES)
    has_y = np.isfinite(rows[5])
    x, y5 = rows["x"][has_y], rows[5][has_y]
    _, hour_index = np.unique(rows["t"][has_y] // US_PER_HOUR, return_inverse=True)
    n_hours = int(hour_index.max()) + 1
    out = {}
    for j, f in enumerate(FEATURES):
        values = x[:, j]
        bins = quantile_bins(values, N_DECILES)
        sums, counts = bin_hour_sums(bins, y5, hour_index, N_DECILES, n_hours)
        curve, spread = bootstrap_bin_means(sums, counts, N_BOOT, rng)
        out[f] = {
            "curve": curve,
            "spread": spread,
            "zero_share": float(np.mean(values == 0)),
        }
    out["_n"] = int(has_y.sum()), n_hours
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
    target_stats, shares, acfs, lags_ms, ccf, h1_rows, deciles, period_text, market_text
) -> str:
    """Return reports/exploration.md."""
    out = ["## Exploration (pre-cutoff data)\n", period_text + "\n"]
    out.append("### The market\n")
    out.append(market_text + "\n")
    out.append("![Market overview](reports/figures/market_overview.png)\n")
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
    out.append(
        "The four classes side by side, ±30 s. The detailed panels below show "
        "the full −180…+60 s window, each class against its reference.\n"
    )
    out.append("![Event study, compact](reports/figures/event_study_compact.png)\n")
    out.append("**Detailed panels**\n")
    for name in ["trades", "volume", "abs_return"]:
        out.append(f"![Event study, {name}](reports/figures/event_study_{name}.png)\n")
    out += deciles_markdown(deciles)
    return "\n".join(out) + "\n"


def main() -> int:
    """Run the exploration; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    period = load_period()
    grid = load_grid(data_dir, period.cutoff_us)
    rng = np.random.default_rng(SEED)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    kept = grid["keep"]

    # 0. Where data was lost, for the notebook's data section.
    plots.drops_per_hour(grid["t"], grid["drop_reason"]).savefig(
        FIGURE_DIR / "drops_per_hour.png", dpi=110
    )

    # 0b. The market itself: price and volatility, with folds, gaps and cutoff.
    r1 = log_returns_bp(grid["mid"])
    minute = grid["t"] // (60 * US_PER_S)
    # The grid is contiguous, so each minute is one run of rows.
    minute_starts, first_row = np.unique(minute, return_index=True)
    minute_mid = np.array(
        [np.nanmedian(chunk) for chunk in np.split(grid["mid"], first_row[1:])]
    )
    vol_hours, vol_bp = hourly_realised_vol(grid["t"], r1, kept)
    folds = folds_from_config(grid["t"][kept], config)
    plots.market_overview(
        minute_starts * 60 * US_PER_S,
        minute_mid,
        vol_hours,
        vol_bp,
        folds,
        dropped_spans(grid["t"], grid["drop_reason"], "both"),
        dropped_spans(grid["t"], grid["drop_reason"], "late delivery"),
        period.cutoff_us,
    ).savefig(FIGURE_DIR / "market_overview.png", dpi=110)
    market_text = (
        f"Spot mid between {np.nanmin(grid['mid']):,.0f} and "
        f"{np.nanmax(grid['mid']):,.0f} USD; hourly realised volatility of the "
        f"1 s return between {np.nanmin(vol_bp):.0f} and {np.nanmax(vol_bp):.0f} bp "
        "per hour (kept seconds, scaled to a full hour)."
    )

    # 1. Target distribution.
    horizons = config["horizons_s"]
    y = {h: np.where(kept, grid[f"y{h}"], np.nan) for h in horizons}
    target_stats = {h: distribution_stats(v) for h, v in y.items()}
    shares = {h: share_above(y[h], THETAS_BP[h]) for h in horizons}
    plots.target_histograms(y, clip_bp=20).savefig(
        FIGURE_DIR / "target_hist.png", dpi=110
    )

    # 2. Autocorrelation, with 1 s returns to separate overlap from dependence.
    r1[~kept] = np.nan
    acfs = {"1 s return": autocorr(r1, MAX_ACF_LAG_S)}
    acfs |= {f"y{h}": autocorr(y[h], MAX_ACF_LAG_S) for h in horizons}
    plots.target_autocorr(acfs, horizons).savefig(
        FIGURE_DIR / "target_acf.png", dpi=110
    )
    print("  targets and autocorrelation done", flush=True)

    # 3. Spot-perp lead-lag.
    series, mids = load_series(data_dir, grid)
    lags_ms, ccf = lead_lag(grid, mids)
    plots.lead_lag(lags_ms, ccf).savefig(FIGURE_DIR / "spot_perp_xcorr.png", dpi=110)

    # 4. Event study: activity on trade time T, |1 s return| on the grid.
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
    plots.event_study_compact(offsets, curves, counts).savefig(
        FIGURE_DIR / "event_study_compact.png", dpi=110
    )

    # 5. Mean y5 by decile of each baseline feature.
    deciles = feature_deciles(data_dir, period.cutoff_us, rng)
    curves_by_feature = {f: deciles[f]["curve"] for f in FEATURES}
    plots.feature_deciles(curves_by_feature, "y5").savefig(
        FIGURE_DIR / "feature_deciles.png", dpi=110
    )

    period_text = (
        f"Kept grid points from {us_label(int(grid['t'][0]))} to "
        f"{us_label(int(grid['t'][-1]))} ({kept.sum():,} of {len(kept):,})."
    )
    text = markdown(
        target_stats,
        shares,
        acfs,
        lags_ms,
        ccf,
        h1_rows,
        deciles,
        period_text,
        market_text,
    )
    (REPORTS_DIR / "exploration.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
