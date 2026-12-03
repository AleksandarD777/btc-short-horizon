import numpy as np
import pytest

from research.features import (
    FEATURE_LOOKBACK_S,
    VOL_FEATURE_LOOKBACK_S,
    delayed_rows,
    imbalance_on_grid,
    log_return_bp,
    ofi_events,
    ofi_on_grid,
    per_grid_second,
    trade_imbalance_on_grid,
    trade_rate_on_grid,
    trailing_mean,
    trailing_sum,
)
from research.grid import grid_times
from research.lookahead import assert_no_lookahead
from research.settings import check_lookbacks, feature_window_s, load_research_config

S = 1_000_000
T0 = 1_796_200_000 * S


def test_ofi_follows_cont_rules():
    book = np.array(
        [
            [100.0, 5.0, 101.0, 4.0],
            [100.0, 7.0, 101.0, 4.0],  # bid queue +2 at the same price: +2
            [100.5, 1.0, 101.0, 4.0],  # better bid: +1 (new queue)
            [100.5, 1.0, 101.0, 6.0],  # ask queue +2: -2
            [100.5, 1.0, 100.8, 3.0],  # better ask: -3 (new queue)
            [100.0, 9.0, 100.8, 3.0],  # bid drops a level: -1 (old queue gone)
        ]
    )
    assert ofi_events(book, None).tolist() == [0.0, 2.0, 1.0, -2.0, -3.0, -1.0]


def test_ofi_uses_the_carried_record_as_the_first_before():
    prev = np.array([100.0, 5.0, 101.0, 4.0])
    book = np.array([[100.0, 7.0, 101.0, 4.0]])
    assert ofi_events(book, prev).tolist() == [2.0]


def test_record_at_t_counts_at_t_and_one_microsecond_later_at_t_plus_1():
    ts = np.array([T0, T0 + 1])
    per_s = per_grid_second(ts, np.array([1.0, 10.0]), T0, 3)
    assert per_s.tolist() == [1.0, 10.0, 0.0]


def test_trailing_sum_covers_the_last_w_seconds():
    out = trailing_sum(np.array([1.0, 2.0, 3.0, 4.0]), 2)
    assert np.isnan(out[0]) and out[1:].tolist() == [3.0, 5.0, 7.0]


def test_spot_return_1_5s_uses_mids_at_t_minus_1_and_t_minus_5():
    mid = 100.0 * np.exp(np.arange(10) / 1e4)  # log mid rises 1 bp per second
    out = log_return_bp(mid, 1, 5)
    assert np.isnan(out[:5]).all()
    assert out[5:] == pytest.approx(np.full(5, 4.0))


def test_no_feature_at_t_changes_when_data_after_t_changes():
    rng = np.random.default_rng(3)
    ts = np.sort(T0 + rng.integers(0, 60 * S, size=400))
    bid = 100 + rng.integers(0, 3, 400) * 0.01
    book = np.column_stack(
        [bid, rng.uniform(1, 5, 400), bid + 0.01, rng.uniform(1, 5, 400)]
    )
    signed = rng.normal(size=400)
    grid = grid_times(T0, T0 + 60 * S)
    checks = [
        (lambda t, b: ofi_on_grid(t, b, grid, 5), book),
        (lambda t, b: imbalance_on_grid(t, b, grid), book),
        (lambda t, v: trade_imbalance_on_grid(t, v, grid, 5), signed),
        (lambda t, v: trade_rate_on_grid(t, grid, 5), signed),
    ]
    for fn, values in checks:
        for t in [T0 + 20 * S, int(ts[200]), int(ts[200]) - 1]:
            assert_no_lookahead(fn, ts, values, grid, t)


def test_every_feature_lookback_fits_the_mask_window():
    check_lookbacks(
        FEATURE_LOOKBACK_S | VOL_FEATURE_LOOKBACK_S,
        feature_window_s(load_research_config()),
    )


def test_trailing_mean_needs_every_value_in_the_window():
    values = np.array([1.0, 2.0, 3.0, np.nan, 5.0, 6.0, 7.0])
    out = trailing_mean(values, 3)
    assert out[2] == 2.0  # (1 + 2 + 3) / 3
    assert np.isnan(out[:2]).all()  # no full window yet
    assert np.isnan(out[3:6]).all()  # window holds the missing value
    assert out[6] == 6.0


def test_delayed_rows_point_exactly_delay_earlier():
    # Seconds 0, 1, 2, 4, 5: second 3 was dropped.
    t = T0 + np.array([0, 1, 2, 4, 5]) * S
    source, ok = delayed_rows(t, 1)
    assert ok.tolist() == [False, True, True, False, True]
    assert (t[source[ok]] == t[ok] - S).all()
    source, ok = delayed_rows(t, 0)
    assert ok.all() and (source == np.arange(5)).all()
