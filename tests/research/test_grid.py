import numpy as np
import pytest

from research.gaps import Gap, mask_grid
from research.grid import asof_index, grid_times, late_flag, mid_asof, targets
from research.lookahead import assert_no_lookahead
from research.settings import (
    check_lookbacks,
    feature_window_s,
    label_window_s,
    load_research_config,
)

S = 1_000_000  # µs per second
T0 = 1_796_200_000 * S  # a whole second


# --- as-of join -------------------------------------------------------------------


def test_asof_never_picks_a_record_after_t():
    records = np.array([T0 - 1, T0, T0 + 1])  # just before, exactly at, just after
    assert asof_index(records, np.array([T0])).tolist() == [1]  # the one at t
    assert asof_index(records, np.array([T0 - 1])).tolist() == [0]
    assert asof_index(records[2:], np.array([T0])).tolist() == [-1]  # only later


def test_mid_is_nan_before_the_first_record():
    m = mid_asof(np.array([T0 + S]), np.array([100.0]), np.array([T0, T0 + S]))
    assert np.isnan(m[0]) and m[1] == 100.0


def test_grid_is_whole_seconds_from_start_up_to_end():
    grid = grid_times(T0 - S // 2, T0 + 2 * S)
    assert grid.tolist() == [T0, T0 + S]


# --- targets ----------------------------------------------------------------------


def test_y5_uses_the_mid_at_exactly_t_plus_5s():
    # The mid jumps to 101 exactly at t+5 s and to 999 one µs later: y5(t)
    # must see the first jump and not the second.
    records = np.array([T0, T0 + 5 * S, T0 + 5 * S + 1])
    mids = np.array([100.0, 101.0, 999.0])
    grid = grid_times(T0, T0 + 10 * S)
    y = targets(grid, mid_asof(records, mids, grid), [5])[5]
    assert y[0] == pytest.approx(1e4 * np.log(101.0 / 100.0))


def test_trailing_rows_without_a_future_value_are_nan():
    grid = grid_times(T0, T0 + 40 * S)
    mid = np.linspace(100.0, 101.0, len(grid))
    y = targets(grid, mid, [5, 30])
    assert np.isnan(y[5][-5:]).all() and not np.isnan(y[5][:-5]).any()
    assert np.isnan(y[30][-30:]).all() and not np.isnan(y[30][:-30]).any()


def test_targets_refuse_a_grid_with_holes():
    grid = np.array([T0, T0 + S, T0 + 3 * S])
    with pytest.raises(ValueError):
        targets(grid, np.ones(3), [1])


# --- information boundary -------------------------------------------------------


def test_changing_data_after_t_changes_no_feature_at_t():
    rng = np.random.default_rng(1)
    records = np.sort(T0 + rng.integers(0, 120 * S, size=500))
    mids = 100 + rng.standard_normal(500).cumsum()
    grid = grid_times(T0, T0 + 120 * S)

    def mid_feature(ts, values):
        return mid_asof(ts, values, grid)

    for t in [T0 + 30 * S, records[250], records[250] - 1]:  # on and off a record
        assert_no_lookahead(mid_feature, records, mids, grid, int(t))


# --- gap mask and late flag -------------------------------------------------------


def test_mask_drops_points_whose_windows_touch_a_gap():
    gap = Gap(T0 + 100 * S, T0 + 110 * S, "known", "test")
    grid = grid_times(T0, T0 + 200 * S)
    drop = mask_grid(grid, [gap], feature_window_s=60, label_window_s=30)
    at = {int((t - T0) // S): int(d) for t, d in zip(grid, drop, strict=True)}
    assert at[69] == 0  # t+30 s = 99 s: just before the gap
    assert at[70] == 2  # label window reaches the gap start
    assert at[105] == 3  # inside the gap: both windows
    assert at[170] == 1  # t-60 s = 110 s: feature window reaches the gap end
    assert at[171] == 0  # just after


def test_late_flag_covers_feature_and_label_window():
    grid = grid_times(T0, T0 + 200 * S)
    late = late_flag(grid, np.array([T0 + 100 * S]), 60, 30)
    flagged = np.flatnonzero(late)
    assert flagged[0] == 70 and flagged[-1] == 160


# --- lookback vs mask window ------------------------------------------------------


def test_feature_window_widens_with_the_longest_lookback():
    config = {"min_feature_window_s": 60, "feature_lookback_s": {"rv_5m": 300}}
    assert feature_window_s(config) == 300
    assert feature_window_s({"min_feature_window_s": 60}) == 60


def test_lookback_longer_than_the_mask_window_is_refused():
    check_lookbacks({"ofi_10s": 10, "rv_5m": 300}, 300)
    with pytest.raises(ValueError):
        check_lookbacks({"rv_5m": 301}, 300)


def test_real_config_lookbacks_fit_the_mask_window():
    config = load_research_config()
    check_lookbacks(config.get("feature_lookback_s", {}), feature_window_s(config))
    assert label_window_s(config) == 30


def test_late_points_are_dropped_but_gap_reasons_are_kept():
    from research.gaps import DROP_REASONS, drop_late

    drop = np.array([0, 0, 1, 3, 0], dtype=np.int8)
    late = np.array([True, False, True, True, False])
    out = drop_late(drop, late)
    assert [DROP_REASONS[int(c)] for c in out] == [
        "late delivery", "", "feature", "both", ""
    ]  # fmt: skip
