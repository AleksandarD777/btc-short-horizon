"""Exploration statistics: target distribution, autocorrelation, spot-perp
lead-lag, and the boundary event study. Pure numpy; scripts do the I/O.
"""

import numpy as np

from research.grid import US_PER_S

QUANTILES = [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]


def distribution_stats(y: np.ndarray) -> dict:
    """Return n, share of exact zeros, std, quantiles and excess kurtosis."""
    y = y[~np.isnan(y)]
    centred = y - y.mean()
    std = float(y.std())
    return {
        "n": len(y),
        "zero_share": float(np.mean(y == 0)),
        "std": std,
        "quantiles": dict(zip(QUANTILES, np.quantile(y, QUANTILES), strict=True)),
        # Excess kurtosis: 0 for a normal distribution.
        "excess_kurtosis": float(np.mean(centred**4) / std**4 - 3),
    }


def share_above(y: np.ndarray, thetas_bp: list[float]) -> dict[float, float]:
    """Return the share of rows with |y| > theta, per theta (in bp)."""
    y = y[~np.isnan(y)]
    return {theta: float(np.mean(np.abs(y) > theta)) for theta in thetas_bp}


def lagged_corr(a: np.ndarray, b: np.ndarray, lag: int) -> float:
    """Return corr(a[t], b[t + lag]) over pairs where both are present."""
    if lag >= 0:
        x, z = a[: len(a) - lag], b[lag:]
    else:
        x, z = a[-lag:], b[: len(b) + lag]
    both = ~np.isnan(x) & ~np.isnan(z)
    if both.sum() < 3:
        return float("nan")
    return float(np.corrcoef(x[both], z[both])[0, 1])


def autocorr(x: np.ndarray, max_lag: int) -> np.ndarray:
    """Return the autocorrelation of x at lags 1..max_lag (NaN rows skipped)."""
    return np.array([lagged_corr(x, x, k) for k in range(1, max_lag + 1)])


def cross_corr(a: np.ndarray, b: np.ndarray, max_lag: int) -> np.ndarray:
    """Return corr(a[t], b[t + k]) for k = -max_lag..max_lag.

    A peak at k > 0 means a moves first and b follows k steps later.
    """
    return np.array([lagged_corr(a, b, k) for k in range(-max_lag, max_lag + 1)])


def log_returns_bp(mid: np.ndarray) -> np.ndarray:
    """Return 1e4 * ln(mid[i] / mid[i-1]); the first entry is NaN."""
    out = np.full(len(mid), np.nan)
    out[1:] = 1e4 * np.diff(np.log(mid))
    return out


# --- boundary event study -------------------------------------------------------

CLASSES = ["hourly", "15 min", "5 min", "minute", "placebo :30"]
FUNDING_PERIOD_S = 8 * 3600  # perp funding at 00, 08 and 16 UTC


def boundary_class(boundary_s: int) -> str:
    """Return the exclusive class of a whole-minute boundary (epoch seconds)."""
    if boundary_s % 3600 == 0:
        return "hourly"
    if boundary_s % 900 == 0:
        return "15 min"
    if boundary_s % 300 == 0:
        return "5 min"
    return "minute"


def per_second(ts_us: np.ndarray, weights, first_s: int, n_s: int) -> np.ndarray:
    """Sum weights (or count rows) into 1 s bins [first_s, first_s + n_s)."""
    index = ts_us // US_PER_S - first_s
    inside = (index >= 0) & (index < n_s)
    w = None if weights is None else weights[inside]
    return np.bincount(index[inside], weights=w, minlength=n_s).astype(float)


def event_windows(
    series: np.ndarray, first_s: int, events_s: np.ndarray, before_s: int, after_s: int
) -> np.ndarray:
    """Return one row per event: series over [event - before, event + after)."""
    offsets = np.arange(-before_s, after_s)
    return series[(events_s - first_s)[:, None] + offsets]


def window_has_funding(events_s: np.ndarray, before_s: int, after_s: int):
    """Return True where [event - before, event + after) contains a funding time."""
    first_funding = -(-(events_s - before_s) // FUNDING_PERIOD_S) * FUNDING_PERIOD_S
    return first_funding < events_s + after_s


def hour_sums(windows: np.ndarray, events_s: np.ndarray, hours: np.ndarray):
    """Sum event windows per UTC hour: one row per entry of the sorted hours."""
    out = np.zeros((len(hours), windows.shape[1]))
    np.add.at(out, np.searchsorted(hours, events_s // 3600), windows)
    return out


def ratio_curve(sums: np.ndarray, baseline: slice) -> np.ndarray:
    """Return mean activity per bin over mean baseline activity, from hour sums.

    A ratio of means, not a mean of ratios, so one quiet baseline cannot blow
    it up; the event count cancels, so summed windows are enough. Each class
    is divided by its own baseline, which removes time-of-day level.
    """
    total = sums.sum(axis=0)
    return total / total[baseline].mean()


def window_ratio(sums: np.ndarray, target: slice, baseline: slice) -> float:
    """Return mean activity in the target bins over the baseline, from hour sums."""
    return float(ratio_curve(sums, baseline)[target].mean())


def bootstrap_hours(
    sums: dict[str, np.ndarray],
    placebo: str,
    target: slice,
    baseline: slice,
    n_boot: int,
    rng: np.random.Generator,
) -> dict[str, dict]:
    """Bootstrap every class by resampling whole UTC hours.

    Neighbouring minute windows overlap, so events are not independent;
    hours are (nearly) independent blocks. Every class and the placebo use
    the same drawn hours in a replicate, so the difference is paired.
    Returns per class: curve (mid, lo, hi), ratio, and diff vs the placebo
    (value, lo, hi).
    """
    n_hours = len(next(iter(sums.values())))
    curves = {c: [] for c in sums}
    diffs = {c: [] for c in sums}
    for _ in range(n_boot):
        weight = np.bincount(rng.integers(0, n_hours, n_hours), minlength=n_hours)
        drawn = {c: weight[:, None] * s for c, s in sums.items()}
        ref = window_ratio(drawn[placebo], target, baseline)
        for c, s in drawn.items():
            curves[c].append(ratio_curve(s, baseline))
            diffs[c].append(window_ratio(s, target, baseline) - ref)
    ref = window_ratio(sums[placebo], target, baseline)
    out = {}
    for c, s in sums.items():
        lo, hi = np.nanpercentile(np.array(curves[c]), [2.5, 97.5], axis=0)
        d_lo, d_hi = np.nanpercentile(diffs[c], [2.5, 97.5])
        ratio = window_ratio(s, target, baseline)
        out[c] = {
            "curve": (ratio_curve(s, baseline), lo, hi),
            "ratio": ratio,
            "diff": (ratio - ref, float(d_lo), float(d_hi)),
        }
    return out


# --- feature deciles -------------------------------------------------------------


def quantile_bins(x: np.ndarray, n_bins: int) -> np.ndarray:
    """Return the equal-count bin (0..n_bins-1) of each value, by rank.

    Ties are split by position (time order), so every bin has the same size
    even when a feature is often exactly 0; tied rows can then land in
    neighbouring bins with the same feature value.
    """
    order = np.argsort(x, kind="stable")
    bins = np.empty(len(x), dtype=np.int64)
    bins[order] = np.arange(len(x)) * n_bins // len(x)
    return bins


def bin_hour_sums(bins, y, hour_index, n_bins: int, n_hours: int):
    """Return (sum of y, row count) per (hour, bin), each (n_hours, n_bins)."""
    cell = hour_index * n_bins + bins
    size = n_hours * n_bins
    sums = np.bincount(cell, weights=y, minlength=size).reshape(n_hours, n_bins)
    counts = np.bincount(cell, minlength=size).reshape(n_hours, n_bins)
    return sums, counts


def bootstrap_bin_means(sums, counts, n_boot: int, rng: np.random.Generator):
    """Return mean y per bin, its 95% band, and the top-minus-bottom spread.

    Resamples whole hours: neighbouring seconds share most of their label
    window, so seconds are not independent but hours nearly are.
    Returns (mean, lo, hi) per bin and (spread, lo, hi) for last - first bin.
    """
    n_hours = len(sums)
    weights = np.stack(
        [
            np.bincount(rng.integers(0, n_hours, n_hours), minlength=n_hours)
            for _ in range(n_boot)
        ]
    )
    draws = (weights @ sums) / (weights @ counts)
    mean = sums.sum(axis=0) / counts.sum(axis=0)
    lo, hi = np.nanpercentile(draws, [2.5, 97.5], axis=0)
    spread_draws = draws[:, -1] - draws[:, 0]
    s_lo, s_hi = np.nanpercentile(spread_draws, [2.5, 97.5])
    return (mean, lo, hi), (float(mean[-1] - mean[0]), float(s_lo), float(s_hi))


# --- market overview ---------------------------------------------------------------


def hourly_realised_vol(
    t_us: np.ndarray, r1_bp: np.ndarray, keep: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return (hour_start_us, vol_bp): realised volatility of kept 1 s returns.

    vol = sqrt(sum r² · 3600 / n_kept), so an hour with a gap is scaled up
    to a full hour and stays comparable. NaN when under half the hour's
    seconds are kept (or a return is missing): too little to describe it.
    """
    hours = t_us // (3600 * US_PER_S)
    starts, index = np.unique(hours, return_inverse=True)
    good = keep & np.isfinite(r1_bp)
    sum_sq = np.bincount(index, weights=np.where(good, r1_bp, 0.0) ** 2)
    n_kept = np.bincount(index, weights=good.astype(float))
    with np.errstate(divide="ignore", invalid="ignore"):
        vol = np.sqrt(sum_sq * 3600 / n_kept)
    vol[n_kept < 1800] = np.nan
    return starts * (3600 * US_PER_S), vol


def dropped_spans(
    t_us: np.ndarray, reasons: np.ndarray, reason: str
) -> list[tuple[int, int]]:
    """Return (first_us, last_us) of each run of grid seconds with this drop reason.

    The grid is contiguous, so a run is a stretch of consecutive rows.
    """
    hit = np.concatenate([[False], reasons == reason, [False]])
    edges = np.flatnonzero(hit[1:] != hit[:-1])
    starts, ends = edges[::2], edges[1::2]  # ends are exclusive
    return [(int(t_us[s]), int(t_us[e - 1])) for s, e in zip(starts, ends, strict=True)]
