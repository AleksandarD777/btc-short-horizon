"""Features on the 1 s grid: directional baseline features (see DECISIONS), and
two size features used only as the volatility baseline for the |y5| result.

Every feature at grid point t uses only records with ts_local <= t. Records
are assigned to grid seconds by rounding ts_local *up* to a whole second, so
a record at exactly t counts at t and a record 1 µs later counts at t + 1 s.
Pure numpy; scripts/build_features.py does the hour-by-hour I/O.
"""

import numpy as np

from research.grid import US_PER_S, mid_asof

# Longest lookback per feature, in seconds. build_features.py refuses to run
# if any of these exceeds the gap mask's feature window (config/research.toml).
FEATURE_LOOKBACK_S = {
    "spot_imbalance": 0,
    "perp_imbalance": 0,
    "spot_ofi_1s": 1,
    "spot_ofi_5s": 5,
    "perp_ofi_1s": 1,
    "perp_ofi_5s": 5,
    "spot_trade_imb_1s": 1,
    "spot_trade_imb_5s": 5,
    "perp_trade_imb_1s": 1,
    "perp_trade_imb_5s": 5,
    "spot_ret_1s": 1,
    "spot_ret_1_5s": 5,
    "perp_ret_1s": 1,
    "basis_bp": 0,
}
FEATURES = list(FEATURE_LOOKBACK_S)

# Volatility baseline for the |y5| result only; never in the directional ridge.
VOL_FEATURE_LOOKBACK_S = {
    "abs_ret_60s": 60,  # mean |1 s spot mid return| over the last 60 s, bp
    "trade_rate_60s": 60,  # spot aggTrades per second over the last 60 s
}
VOL_FEATURES = list(VOL_FEATURE_LOOKBACK_S)


def top_imbalance(bid_qty: np.ndarray, ask_qty: np.ndarray) -> np.ndarray:
    """Return (bid - ask) / (bid + ask) at the best level, in [-1, 1]."""
    return (bid_qty - ask_qty) / (bid_qty + ask_qty)


def ofi_events(book: np.ndarray, prev: np.ndarray | None) -> np.ndarray:
    """Return Cont, Kukanov & Stoikov (2014) order flow per best-quote update.

    book is (n, 4): bid_px, bid_qty, ask_px, ask_qty. prev is the record just
    before the first row (None at the start of the data: first event is 0).
    A bid queue that grows or a better bid adds buy pressure; an ask queue
    that grows or a better ask adds sell pressure.
    """
    if prev is not None:
        book = np.vstack([prev, book])
    bp, bq, ap, aq = book.T
    e = (
        (bp[1:] >= bp[:-1]) * bq[1:]
        - (bp[1:] <= bp[:-1]) * bq[:-1]
        - (ap[1:] <= ap[:-1]) * aq[1:]
        + (ap[1:] >= ap[:-1]) * aq[:-1]
    )
    return e if prev is not None else np.concatenate([[0.0], e])


def per_grid_second(
    ts_us: np.ndarray, values: np.ndarray, grid0_us: int, n: int
) -> np.ndarray:
    """Sum values into grid seconds, each record at the first grid t >= ts.

    Grid point i then holds the records with ts in (t_i - 1 s, t_i].
    """
    index = -((grid0_us - ts_us) // US_PER_S)  # ceil((ts - grid0) / 1 s)
    inside = (index >= 0) & (index < n)
    return np.bincount(index[inside], weights=values[inside], minlength=n)


def trailing_sum(per_second: np.ndarray, window_s: int) -> np.ndarray:
    """Return the sum over the last window_s grid seconds, (t - w, t].

    The first window_s - 1 points have no full window and are NaN.
    """
    total = np.concatenate([[0.0], np.cumsum(per_second)])
    out = np.full(len(per_second), np.nan)
    out[window_s - 1 :] = total[window_s:] - total[:-window_s]
    return out


def trailing_mean(values: np.ndarray, window_s: int) -> np.ndarray:
    """Return the mean over the last window_s grid seconds, (t - w, t].

    NaN unless all window_s values are present, so a missing mid never
    silently shortens the window.
    """
    present = np.isfinite(values)
    total = trailing_sum(np.where(present, values, 0.0), window_s)
    count = trailing_sum(present.astype(float), window_s)
    return np.where(count == window_s, total / window_s, np.nan)


def log_return_bp(mid: np.ndarray, end_lag: int, start_lag: int) -> np.ndarray:
    """Return 1e4 * ln(m(t - end_lag) / m(t - start_lag)) on the 1 s grid."""
    out = np.full(len(mid), np.nan)
    log_mid = np.log(mid)
    n = len(mid) - start_lag
    if n > 0:
        out[start_lag:] = 1e4 * (
            log_mid[start_lag - end_lag : start_lag - end_lag + n] - log_mid[:n]
        )
    return out


def basis_bp(perp_mid: np.ndarray, spot_mid: np.ndarray) -> np.ndarray:
    """Return the spot-perp basis, (perp - spot) / spot, in bp."""
    return 1e4 * (perp_mid - spot_mid) / spot_mid


# --- composites on one block of records (used by the tests' lookahead check) ----


def ofi_on_grid(
    ts_us: np.ndarray, book: np.ndarray, grid_ts: np.ndarray, window_s: int
) -> np.ndarray:
    """Return OFI summed over (t - window_s, t] at each grid point."""
    per_s = per_grid_second(
        ts_us, ofi_events(book, None), int(grid_ts[0]), len(grid_ts)
    )
    return trailing_sum(per_s, window_s)


def trade_imbalance_on_grid(
    ts_us: np.ndarray, signed_qty: np.ndarray, grid_ts: np.ndarray, window_s: int
) -> np.ndarray:
    """Return taker buy minus sell volume over (t - window_s, t]."""
    per_s = per_grid_second(ts_us, signed_qty, int(grid_ts[0]), len(grid_ts))
    return trailing_sum(per_s, window_s)


def trade_rate_on_grid(
    ts_us: np.ndarray, grid_ts: np.ndarray, window_s: int
) -> np.ndarray:
    """Return trades per second over (t - window_s, t]."""
    per_s = per_grid_second(ts_us, np.ones(len(ts_us)), int(grid_ts[0]), len(grid_ts))
    return trailing_sum(per_s, window_s) / window_s


def imbalance_on_grid(
    ts_us: np.ndarray, book: np.ndarray, grid_ts: np.ndarray
) -> np.ndarray:
    """Return the top-of-book imbalance of the last quote with ts <= t."""
    return mid_asof(ts_us, top_imbalance(book[:, 1], book[:, 3]), grid_ts)


def delayed_rows(t_us: np.ndarray, delay_s: int) -> tuple[np.ndarray, np.ndarray]:
    """Return, for each row, the row delay_s earlier, and whether it exists.

    Used to feed a model features that are delay_s seconds old, as if they
    reached it late. t_us is sorted; rows can be missing (dropped seconds), so
    a row has a delayed source only when t - delay_s is itself a row.
    """
    want = t_us - delay_s * US_PER_S
    source = np.minimum(np.searchsorted(t_us, want), len(t_us) - 1)
    return source, t_us[source] == want
