"""The 1 s grid on the local receive clock, the mid m(t) and the targets.

All times are int64 µs UTC. A grid point t sees only records with
ts_local <= t (the information boundary). Pure numpy; scripts do the I/O.
"""

import numpy as np

US_PER_S = 1_000_000  # timestamps are int64 microseconds UTC everywhere
US_PER_HOUR = 3600 * US_PER_S


def grid_times(start_us: int, end_us: int) -> np.ndarray:
    """Return every whole UTC second t with start_us <= t < end_us."""
    first = -(-start_us // US_PER_S) * US_PER_S  # round up to a whole second
    return np.arange(first, end_us, US_PER_S, dtype=np.int64)


def asof_index(record_ts: np.ndarray, grid_ts: np.ndarray) -> np.ndarray:
    """Return, per grid point, the index of the last record with ts <= t.

    record_ts must be sorted. side="right" counts a record stamped exactly at
    t as seen at t; -1 means no record yet.
    """
    return np.searchsorted(record_ts, grid_ts, side="right") - 1


def mid_asof(record_ts: np.ndarray, mid: np.ndarray, grid_ts: np.ndarray) -> np.ndarray:
    """Return m(t): the mid of the last record with ts_local <= t (NaN if none)."""
    index = asof_index(record_ts, grid_ts)
    out = np.full(len(grid_ts), np.nan)
    seen = index >= 0
    out[seen] = mid[index[seen]]
    return out


def targets(
    grid_ts: np.ndarray, mid: np.ndarray, horizons_s: list[int]
) -> dict[int, np.ndarray]:
    """Return y_h(t) = 1e4 * ln(m(t+h) / m(t)) in bp for each horizon h.

    The grid must be contiguous (every second present, masked points too), so
    t+h is exactly h rows ahead. Rows without a value h seconds ahead are NaN:
    the end of the data, or the holdout cutoff, since the grid stops there.
    """
    if len(grid_ts) > 1 and not np.all(np.diff(grid_ts) == US_PER_S):
        raise ValueError("grid is not a contiguous 1 s grid")
    log_mid = np.log(mid)
    out = {}
    for h in horizons_s:
        y = np.full(len(mid), np.nan)
        if h < len(mid):
            y[:-h] = 1e4 * (log_mid[h:] - log_mid[:-h])
        out[h] = y
    return out


def late_flag(
    grid_ts: np.ndarray,
    late_ts: np.ndarray,
    feature_window_s: int,
    label_window_s: int,
) -> np.ndarray:
    """Return True where a late-delivered row lies in [t - feature, t + label].

    Not a feature (it looks ahead over the label window, like the gap mask):
    a sample flag so results can be rerun without stale-data points.
    """
    late_ts = np.sort(late_ts)
    lo = np.searchsorted(late_ts, grid_ts - feature_window_s * US_PER_S, side="left")
    hi = np.searchsorted(late_ts, grid_ts + label_window_s * US_PER_S, side="right")
    return hi > lo
