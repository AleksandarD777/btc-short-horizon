"""Exploration statistics: target distribution, autocorrelation, spot-perp
lead-lag, and the boundary event study. Pure numpy; scripts do the I/O.
"""

import numpy as np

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


def is_funding(boundary_s: int) -> bool:
    """Return True for a funding boundary (00:00, 08:00 or 16:00 UTC)."""
    return boundary_s % FUNDING_PERIOD_S == 0


def per_second(ts_us: np.ndarray, weights, first_s: int, n_s: int) -> np.ndarray:
    """Sum weights (or count rows) into 1 s bins [first_s, first_s + n_s)."""
    index = ts_us // 1_000_000 - first_s
    inside = (index >= 0) & (index < n_s)
    w = None if weights is None else weights[inside]
    return np.bincount(index[inside], weights=w, minlength=n_s).astype(float)


def event_windows(
    series: np.ndarray, first_s: int, events_s: np.ndarray, before_s: int, after_s: int
) -> np.ndarray:
    """Return one row per event: series over [event - before, event + after)."""
    offsets = np.arange(-before_s, after_s)
    return series[(events_s - first_s)[:, None] + offsets]


def baseline_ratio_curve(windows: np.ndarray, baseline: slice) -> np.ndarray:
    """Return the mean activity per bin divided by the mean baseline activity.

    A ratio of means, not a mean of ratios, so a quiet baseline in one event
    cannot blow up the curve. Normalising by each class's own baseline
    removes time-of-day level differences between classes.
    """
    return windows.mean(axis=0) / windows[:, baseline].mean()


def bootstrap_curve(
    windows: np.ndarray, baseline: slice, n_boot: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the ratio curve and its 2.5% / 97.5% bands over resampled events."""
    curves = np.empty((n_boot, windows.shape[1]))
    for i in range(n_boot):
        pick = rng.integers(0, len(windows), len(windows))
        curves[i] = baseline_ratio_curve(windows[pick], baseline)
    lo, hi = np.percentile(curves, [2.5, 97.5], axis=0)
    return baseline_ratio_curve(windows, baseline), lo, hi


def window_ratio(windows: np.ndarray, target: slice, baseline: slice) -> float:
    """Return mean activity in the target bins over mean baseline activity."""
    return float(windows[:, target].mean() / windows[:, baseline].mean())


def bootstrap_ratio_vs_placebo(
    windows: np.ndarray,
    placebo: np.ndarray,
    target: slice,
    baseline: slice,
    n_boot: int,
    rng: np.random.Generator,
) -> tuple[float, float, float, float]:
    """Return (ratio, ratio - placebo ratio, 2.5%, 97.5% of that difference).

    Both groups are resampled independently, event by event.
    """
    diffs = np.empty(n_boot)
    for i in range(n_boot):
        a = windows[rng.integers(0, len(windows), len(windows))]
        p = placebo[rng.integers(0, len(placebo), len(placebo))]
        diffs[i] = window_ratio(a, target, baseline) - window_ratio(p, target, baseline)
    ratio = window_ratio(windows, target, baseline)
    diff = ratio - window_ratio(placebo, target, baseline)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return ratio, diff, float(lo), float(hi)
