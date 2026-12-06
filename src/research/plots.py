"""Plots for the reports. Each function returns a Figure; the caller saves it."""

from datetime import UTC, datetime

import numpy as np
from matplotlib.dates import DateFormatter
from matplotlib.figure import Figure

from research.grid import US_PER_HOUR
from research.quality import LATENCY_BIN_MS


def us_to_dates(ts_us) -> list[datetime]:
    """Convert int64 µs UTC to datetimes for a time axis."""
    return [datetime.fromtimestamp(t / 1e6, tz=UTC) for t in ts_us]


def message_rates(rates: dict[str, list[tuple[int, float]]]) -> Figure:
    """Plot messages per second per stream, one point per UTC hour."""
    fig = Figure(figsize=(10, 5), layout="constrained")
    ax = fig.subplots()
    for stream, points in sorted(rates.items()):
        hours = [h for h, _ in points]
        ax.plot(us_to_dates(hours), [r for _, r in points], marker=".", label=stream)
    ax.set_yscale("log")
    ax.set_xlabel("Hour (UTC)")
    ax.set_ylabel("Messages per second (log scale)")
    ax.set_title("Message rate per stream, hourly")
    ax.xaxis.set_major_formatter(DateFormatter("%d %b %H:%M"))
    ax.tick_params(axis="x", labelrotation=30)
    ax.legend(fontsize="small", ncol=2)
    ax.grid(True, which="both", alpha=0.3)
    return fig


def latency_cdf(hists: dict[str, np.ndarray]) -> Figure:
    """Plot the cumulative latency distribution (ts_local - ts_exchange)."""
    fig = Figure(figsize=(8, 5), layout="constrained")
    ax = fig.subplots()
    for label, hist in hists.items():
        counts = hist[1:-1]  # drop the negative and overflow bins
        edges_ms = (np.arange(len(counts)) + 1) * LATENCY_BIN_MS
        cdf = (hist[0] + np.cumsum(counts)) / hist.sum()
        ax.plot(edges_ms, cdf, label=label)
    ax.set_xscale("log")
    ax.set_xlim(50, 5000)
    ax.set_xlabel("Latency, ts_local - ts_exchange (ms, log scale)")
    ax.set_ylabel("Share of messages at or below (fraction)")
    ax.set_title("Receive latency")
    ax.legend()
    ax.grid(True, which="both", alpha=0.3)
    return fig


def loop_lag(minute_ts_us: list[int], max_ms: list[float], p99_ms: list[float]):
    """Plot the collector's per-minute event-loop lag over time."""
    fig = Figure(figsize=(10, 4), layout="constrained")
    ax = fig.subplots()
    dates = us_to_dates(minute_ts_us)
    ax.plot(dates, max_ms, lw=0.8, label="max per minute")
    ax.plot(dates, p99_ms, lw=0.8, label="p99 per minute")
    ax.set_yscale("log")
    ax.set_xlabel("Time (UTC)")
    ax.set_ylabel("Event-loop lag (ms, log scale)")
    ax.set_title("Collector event-loop lag")
    ax.xaxis.set_major_formatter(DateFormatter("%d %b %H:%M"))
    ax.tick_params(axis="x", labelrotation=30)
    ax.legend()
    ax.grid(True, which="both", alpha=0.3)
    return fig


def target_histograms(targets_bp: dict[int, np.ndarray], clip_bp: float) -> Figure:
    """Plot the distribution of each target, log count axis, tails clipped."""
    fig = Figure(figsize=(10, 4), layout="constrained")
    axes = fig.subplots(1, len(targets_bp), sharey=True)
    for ax, (h, y) in zip(np.atleast_1d(axes), targets_bp.items(), strict=True):
        y = np.clip(y[~np.isnan(y)], -clip_bp, clip_bp)
        ax.hist(y, bins=np.linspace(-clip_bp, clip_bp, 161))
        ax.set_yscale("log")
        ax.set_xlabel(f"y{h}: {h} s mid log return (bp, clipped at ±{clip_bp:g})")
        ax.set_title(f"y{h}")
        ax.grid(True, alpha=0.3)
    np.atleast_1d(axes)[0].set_ylabel("Grid points (count, log scale)")
    fig.suptitle("Target distribution, kept grid points")
    return fig


def target_autocorr(acfs: dict[str, np.ndarray], horizons_s: list[int]) -> Figure:
    """Plot autocorrelation by lag, with the pure label-overlap curve (h-k)/h."""
    fig = Figure(figsize=(9, 4.5), layout="constrained")
    ax = fig.subplots()
    for label, acf in acfs.items():
        lags = np.arange(1, len(acf) + 1)
        ax.plot(lags, acf, marker=".", label=label)
    lags = np.arange(1, len(next(iter(acfs.values()))) + 1)
    for h in horizons_s:
        overlap = np.clip((h - lags) / h, 0, None)
        ax.plot(lags, overlap, ls="--", lw=0.8, color="grey")
    ax.axhline(0, color="black", lw=0.6)
    ax.set_xlabel("Lag (s)")
    ax.set_ylabel("Autocorrelation (unitless)")
    ax.set_title("Target autocorrelation (dashed: overlap alone, (h - lag) / h)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    return fig


def lead_lag(lags_ms: np.ndarray, ccf: np.ndarray) -> Figure:
    """Plot corr(perp return at t, spot return at t + lag) against the lag."""
    fig = Figure(figsize=(9, 4.5), layout="constrained")
    ax = fig.subplots()
    ax.bar(lags_ms, ccf, width=(lags_ms[1] - lags_ms[0]) * 0.8)
    ax.axvline(0, color="black", lw=0.6)
    ax.set_xlabel("Lag k (ms); k > 0: spot moves k ms after perp")
    ax.set_ylabel("Correlation of 100 ms mid returns (unitless)")
    ax.set_title("Spot-perp lead-lag: corr(perp r(t), spot r(t + k))")
    ax.grid(True, alpha=0.3)
    return fig


def event_study(
    offsets_s: np.ndarray,
    curves: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]],
    counts: dict[str, int],
    measure: str,
    panels: list[tuple[str, str]],
    clock: str,
) -> Figure:
    """Plot activity around boundaries: one panel per (class, reference) pair."""
    fig = Figure(figsize=(11, 2.2 * len(panels) + 0.8), layout="constrained")
    axes = np.atleast_1d(fig.subplots(len(panels), 1, sharex=True))
    for ax, (cls, ref) in zip(axes, panels, strict=True):
        for name, color in [(ref, "grey"), (cls, "C0")]:
            mid, lo, hi = curves[name]
            ax.fill_between(offsets_s, lo, hi, color=color, alpha=0.25)
            ax.plot(
                offsets_s, mid, color=color, lw=0.9, label=f"{name} (n={counts[name]})"
            )
        ax.axvline(0, color="black", lw=0.6)
        ax.axvspan(-10, 0, color="red", alpha=0.08)
        ax.axhline(1, color="black", lw=0.4, ls=":")
        ax.set_ylabel("Ratio to\n−180…−60 s mean")
        ax.legend(fontsize="small", loc="upper left")
        ax.grid(True, alpha=0.3)
    axes[-1].set_xlabel(f"Seconds from boundary (s), 1 s bins; clock: {clock}")
    fig.suptitle(
        f"Spot {measure} around boundaries vs reference (grey), 95% bands "
        "resampling whole hours (red: last 10 s)"
    )
    return fig


def event_study_compact(
    offsets_s: np.ndarray,
    curves_by_measure: dict[str, dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]],
    counts: dict[str, int],
    window_s: int = 30,
) -> Figure:
    """Plot the four boundary classes together, one panel per measure, near 0."""
    fig = Figure(figsize=(11, 3.4), layout="constrained")
    axes = fig.subplots(1, len(curves_by_measure), sharex=True)
    near = np.abs(offsets_s) <= window_s
    # Minute boundaries are the reference, so they go in grey and first.
    classes = [("minute", "grey"), ("5 min", "C2"), ("15 min", "C1"), ("hourly", "C0")]
    for ax, (measure, curves) in zip(axes, curves_by_measure.items(), strict=True):
        for cls, color in classes:
            mid, lo, hi = curves[cls]
            ax.fill_between(
                offsets_s[near], lo[near], hi[near], color=color, alpha=0.12
            )
            ax.plot(
                offsets_s[near],
                mid[near],
                color=color,
                lw=1.1,
                label=f"{cls} (n={counts[cls]})",
            )
        ax.axvline(0, color="black", lw=0.6)
        ax.axvspan(-10, 0, color="red", alpha=0.08)
        ax.axvspan(0, 10, color="blue", alpha=0.05)
        ax.axhline(1, color="black", lw=0.4, ls=":")
        ax.set_title(measure, fontsize="medium")
        ax.set_xlabel("Seconds from boundary (s), 1 s bins")
        ax.grid(True, alpha=0.3)
    axes[0].set_ylabel("Ratio to −180…−60 s mean")
    axes[0].legend(fontsize="small", loc="upper left")
    fig.suptitle(
        f"Spot activity ±{window_s} s around clock boundaries, 95% bands resampling "
        "whole hours (red: last 10 s before, blue: first 10 s after)"
    )
    return fig


def baseline_folds(per_fold: dict[int, list[dict]], models: list[str]) -> Figure:
    """Plot R²_zero and IC per walk-forward fold, per model and horizon."""
    fig = Figure(figsize=(11, 3.2 * len(per_fold) + 0.6), layout="constrained")
    axes = np.atleast_2d(fig.subplots(len(per_fold), 2))
    width = 0.8 / len(models)
    for row, (h, results) in zip(axes, per_fold.items(), strict=True):
        for ax, key, label in [
            (row[0], "r2_zero", "R²_zero (unitless; < 0: worse than zero)"),
            (row[1], "ic", "IC, Pearson (unitless)"),
        ]:
            for k, model in enumerate(models):
                values = [r for r in results if r["model"] == model]
                folds = np.array([r["fold"] for r in values])
                ax.bar(
                    folds + (k - (len(models) - 1) / 2) * width,
                    [r[key] for r in values],
                    width,
                    label=model,
                )
            ax.axhline(0, color="black", lw=0.6)
            ax.set_xticks(sorted({r["fold"] for r in results}))
            ax.set_xlabel("Walk-forward test fold (index)")
            ax.set_ylabel(label)
            ax.set_title(f"y{h}: {key.replace('_', ' ')}")
            ax.grid(True, axis="y", alpha=0.3)
    axes[0, 0].legend(fontsize="small")
    fig.suptitle("Baseline out of sample, per fold")
    return fig


def feature_deciles(
    curves: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]], target: str
) -> Figure:
    """Plot mean target per feature decile, one small panel per feature."""
    n_cols = 4
    n_rows = -(-len(curves) // n_cols)
    fig = Figure(figsize=(12, 2.6 * n_rows + 0.6), layout="constrained")
    axes = fig.subplots(n_rows, n_cols, sharey=True).ravel()
    deciles = np.arange(1, 11)
    for ax, (name, (mean, lo, hi)) in zip(axes, curves.items(), strict=False):
        ax.fill_between(deciles, lo, hi, color="C0", alpha=0.25)
        ax.plot(deciles, mean, color="C0", marker="o", ms=3, lw=1)
        ax.axhline(0, color="black", lw=0.5)
        ax.set_title(name, fontsize="medium")
        ax.set_xticks(deciles)
        ax.set_xlabel("Feature decile (1 = lowest)")
        ax.set_ylabel(f"Mean {target} (bp)")
        ax.grid(True, alpha=0.3)
    for ax in axes[len(curves) :]:
        ax.set_visible(False)
    fig.suptitle(
        f"Mean {target} by feature decile, 95% bands resampling whole hours "
        "(pre-cutoff, in-sample, same y axis)"
    )
    return fig


def clock_gain(
    panels: dict[str, dict[str, tuple[float, float, float]]], units: list[str]
) -> Figure:
    """Plot each comparison's gain with its 95% band, one panel per question.

    Values come in as fractions and are shown in percent (or points).
    """
    fig = Figure(figsize=(9, 2.6 * len(panels) + 0.6), layout="constrained")
    axes = np.atleast_1d(fig.subplots(len(panels), 1))
    for ax, (title, rows), unit in zip(axes, panels.items(), units, strict=True):
        names = list(rows)
        value, lo, hi = (100 * np.array([rows[n][k] for n in names]) for k in range(3))
        pos = np.arange(len(names))
        ax.errorbar(
            value, pos, xerr=[value - lo, hi - value], fmt="o", color="C0", capsize=3
        )
        ax.axvline(0, color="black", lw=0.6)
        ax.set_yticks(pos, names)
        ax.invert_yaxis()
        ax.set_xlabel(f"Gain ({unit}); right of 0: the clock helps")
        ax.set_ylabel("Test rows")
        ax.set_title(title, fontsize="medium")
        ax.grid(True, axis="x", alpha=0.3)
    fig.suptitle("Out-of-sample gain from the clock, 95% bands resampling whole hours")
    return fig


def cost_curve(
    costs_bp: np.ndarray,
    panels: dict[str, dict[str, tuple[np.ndarray, tuple[float, float, float], int]]],
) -> Figure:
    """Plot net PnL per trade against round-trip cost, marking break-even.

    A negative break-even (losing before costs) is stated as text, not marked.

    Each model's band is its break-even 95% band carried along the line
    (the curve is the mean gross minus the cost, so only the level is
    uncertain).
    """
    fig = Figure(figsize=(11, 4), layout="constrained")
    axes = np.atleast_1d(fig.subplots(1, len(panels), sharey=True))
    for ax, (title, models) in zip(axes, panels.items(), strict=True):
        for k, (name, (net, (be, lo, hi), n)) in enumerate(models.items()):
            color = f"C{k}"
            ax.plot(costs_bp, net, color=color, lw=1.2, label=f"{name} ({n} trades)")
            ax.fill_between(
                costs_bp, net + (lo - be), net + (hi - be), color=color, alpha=0.2
            )
            if n == 0:
                label, x = "no trades", costs_bp[0]
            elif be > 0:
                ax.axvline(be, color=color, ls=":", lw=1)
                label, x = f"break-even {be:.2f} bp", be
            else:
                label, x = f"loses even at 0 cost ({be:.2f} bp)", costs_bp[0]
            ax.annotate(
                label,
                (x, 0),
                xytext=(4, 8 + 14 * k),
                textcoords="offset points",
                color=color,
                fontsize="small",
            )
        ax.axhline(0, color="black", lw=0.6)
        ax.set_xlim(costs_bp[0], costs_bp[-1])
        ax.set_xlabel("Round-trip cost per trade (bp)")
        ax.set_ylabel("Mean net PnL per trade (bp)")
        ax.set_title(title, fontsize="medium")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize="small")
    fig.suptitle(
        "Trading the forecast's sign when |forecast| > θ: net PnL vs cost "
        "(out of sample, 95% bands resampling whole hours)"
    )
    return fig


def drops_per_hour(t_us: np.ndarray, reasons: np.ndarray) -> Figure:
    """Plot grid seconds dropped per UTC hour, stacked by reason."""
    hours = t_us // US_PER_HOUR
    first = int(hours.min())
    bins = np.arange(first, int(hours.max()) + 2)
    fig = Figure(figsize=(10, 3.5), layout="constrained")
    ax = fig.subplots()
    dates = us_to_dates(bins[:-1] * US_PER_HOUR)
    bottom = np.zeros(len(dates))
    for k, (reason, label) in enumerate(
        [
            ("feature", "look-back window touches a gap"),
            ("label", "look-ahead window touches a gap"),
            ("both", "both windows touch a gap"),
            ("late delivery", "data arrived late"),
        ]
    ):
        counts = np.histogram(hours[reasons == reason], bins)[0]
        ax.bar(dates, counts, width=1 / 26, bottom=bottom, color=f"C{k}", label=label)
        bottom += counts
    ax.set_xlabel("Hour (UTC)")
    ax.set_ylabel("Seconds dropped in the hour (s)")
    ax.set_title("Where data was lost: dropped seconds per hour")
    ax.xaxis.set_major_formatter(DateFormatter("%d %b %H:%M"))
    ax.tick_params(axis="x", labelrotation=30)
    ax.legend(fontsize="small")
    ax.grid(True, axis="y", alpha=0.3)
    return fig


def feature_delay(delays_s: list[int], r2: dict[str, list[float]]) -> Figure:
    """Plot out-of-sample R²_zero against how many seconds late the features are."""
    fig = Figure(figsize=(10, 3.8), layout="constrained")
    axes = np.atleast_1d(fig.subplots(1, len(r2)))
    for ax, (target, values) in zip(axes, r2.items(), strict=True):
        ax.plot(delays_s, 100 * np.array(values), marker="o", color="C1")
        ax.axhline(0, color="black", lw=0.6)
        ax.set_xticks(delays_s)
        ax.set_xlabel("Feature delay (s)")
        ax.set_ylabel("Share explained, R²_zero (%)")
        ax.set_title(f"{target}: ridge, all test folds pooled", fontsize="medium")
        ax.grid(True, alpha=0.3)
    fig.suptitle("How fast the signal fades: the same model fed older features")
    return fig


def calibration(panels: dict[str, dict], theta_bp: dict[str, float]) -> Figure:
    """Plot mean actual move against mean forecast per forecast decile."""
    fig = Figure(figsize=(11, 4), layout="constrained")
    axes = np.atleast_1d(fig.subplots(1, len(panels)))
    for ax, (title, d) in zip(axes, panels.items(), strict=True):
        mean, lo, hi = d["actual"]
        ax.errorbar(
            d["forecast"],
            mean,
            yerr=[mean - lo, hi - mean],
            fmt="o",
            color="C0",
            capsize=3,
            label="mean actual move, 95% band",
        )
        edge = np.abs(np.concatenate([d["forecast"], lo, hi])).max() * 1.1
        ax.plot(
            [-edge, edge],
            [-edge, edge],
            color="grey",
            ls="--",
            lw=0.8,
            label="actual = forecast",
        )
        # Same scale on both axes, so the diagonal is at 45 degrees. θ is
        # named in the title: it lies beyond every decile's mean forecast.
        ax.set_xlim(-edge, edge)
        ax.set_ylim(-edge, edge)
        ax.set_aspect("equal")
        ax.axhline(0, color="black", lw=0.5)
        ax.axvline(0, color="black", lw=0.5)
        ax.set_xlabel("Mean forecast in the decile (bp)")
        ax.set_ylabel("Mean actual move (bp)")
        ax.set_title(
            f"{title} (trading threshold θ = {theta_bp[title]:g} bp)", fontsize="medium"
        )
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize="small")
    fig.suptitle(
        "Ridge forecast by decile vs the move that followed "
        "(out of sample, 95% bands resampling whole hours)"
    )
    return fig


def clock_by_second(
    gains: dict[str, dict[int, tuple[float, float, float]]], bin_s: int, window_s: int
) -> Figure:
    """Plot the clock's gain per bin of seconds since the boundary, per horizon.

    Gains come in as fractions and are shown in percentage points; the shaded
    span is where the clock flag is on.
    """
    fig = Figure(figsize=(11, 3.4 * len(gains)), layout="constrained")
    axes = np.atleast_1d(fig.subplots(len(gains), 1, sharex=True))
    for ax, (target, by_bin) in zip(axes, gains.items(), strict=True):
        starts = np.array(list(by_bin))
        value, lo, hi = (
            100 * np.array([g[k] for g in by_bin.values()]) for k in range(3)
        )
        ax.axvspan(0, window_s, color="C1", alpha=0.15, label="flag on")
        ax.errorbar(
            starts + bin_s / 2,
            value,
            yerr=[value - lo, hi - value],
            fmt="o",
            color="C0",
            ms=4,
            capsize=2,
            label="gain, 95% band",
        )
        ax.axhline(0, color="black", lw=0.6)
        ax.set_ylabel("Gain (percentage points)")
        ax.set_title(f"{target}: above 0, the clock helps", fontsize="medium")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize="small", loc="upper right")
    axes[-1].set_xlabel("Seconds since the last 5-minute boundary (s)")
    fig.suptitle(
        f"Clock gain in R²_zero by time since the boundary ({bin_s} s bins, "
        "out of sample, 95% bands resampling whole hours)"
    )
    return fig


def market_overview(
    minute_us: np.ndarray,
    minute_mid: np.ndarray,
    vol_hour_us: np.ndarray,
    vol_bp: np.ndarray,
    folds: list,
    gap_spans: list[tuple[int, int]],
    late_spans: list[tuple[int, int]],
    cutoff_us: int,
) -> Figure:
    """Plot the spot mid and its hourly volatility with folds, gaps and the cutoff.

    One figure a reader can place every other result on: which market the
    data covers, where the test folds fall, where data was lost, and where
    the holdout starts (not shown: it was read once, at the end).
    """
    fig = Figure(figsize=(11, 6), layout="constrained")
    top, bottom = fig.subplots(2, 1, sharex=True)
    top.plot(us_to_dates(minute_us), minute_mid, color="C0", lw=0.8)
    top.set_ylabel("Spot mid price (USD, median per minute)")
    bottom.step(us_to_dates(vol_hour_us), vol_bp, where="post", color="C1")
    bottom.set_ylabel("Hourly realised volatility\nof 1 s mid returns (bp per hour)")
    bottom.set_xlabel("Time (UTC)")
    for ax in (top, bottom):
        # The first fold's test starts after the only stretch never tested.
        ax.axvspan(
            *us_to_dates([int(minute_us[0]), folds[0].test_start_us]),
            color="grey",
            alpha=0.12,
            label="training only",
        )
        for fold in folds:
            ax.axvline(
                us_to_dates([fold.test_start_us])[0], color="grey", ls=":", lw=0.8
            )
        for spans, color, label in [
            (gap_spans, "red", "gap"),
            (late_spans, "C1", "late delivery, dropped"),
        ]:
            for k, (start, end) in enumerate(spans):
                ax.axvspan(
                    *us_to_dates([start, end]),
                    color=color,
                    alpha=0.35,
                    lw=1.5,  # a 2 s gap is otherwise thinner than a pixel
                    label=label if k == 0 else None,
                )
        ax.axvline(us_to_dates([cutoff_us])[0], color="black", lw=1.2)
        ax.grid(True, alpha=0.3)
    top.annotate(
        "holdout cutoff: last 20%,\nevaluated once, not shown",
        (us_to_dates([cutoff_us])[0], np.nanmax(minute_mid)),
        xytext=(-6, 0),
        textcoords="offset points",
        ha="right",
        va="top",
        fontsize="small",
    )
    for fold in folds:
        top.annotate(
            str(fold.index),
            (us_to_dates([fold.test_start_us])[0], np.nanmin(minute_mid)),
            xytext=(2, 2),
            textcoords="offset points",
            fontsize="x-small",
            color="grey",
        )
    # The bottom panel starts calm, so its upper left is the one empty corner.
    bottom.legend(fontsize="small", loc="upper left")
    bottom.xaxis.set_major_formatter(DateFormatter("%d %b %H:%M"))
    bottom.tick_params(axis="x", labelrotation=30)
    fig.suptitle(
        "Spot BTCUSDT over the collection period: price, volatility, test folds "
        "(dotted, numbered) and lost data"
    )
    return fig
