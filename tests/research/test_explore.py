import numpy as np
import pytest

from research.explore import (
    bin_hour_sums,
    bootstrap_bin_means,
    bootstrap_hours,
    boundary_class,
    cross_corr,
    distribution_stats,
    event_windows,
    hour_sums,
    is_funding,
    per_second,
    quantile_bins,
    window_has_funding,
    window_ratio,
)

HOUR_S = 1_796_198_400  # 2026-12-02 00:00:00 UTC, a funding hour


def test_cross_corr_peak_is_positive_when_a_leads_b():
    rng = np.random.default_rng(0)
    a = rng.standard_normal(5000)
    b = np.roll(a, 3)  # b repeats a three steps later
    ccf = cross_corr(a, b, 5)
    assert np.argmax(ccf) - 5 == 3


def test_boundary_classes_are_exclusive():
    assert boundary_class(HOUR_S) == "hourly"
    assert boundary_class(HOUR_S + 15 * 60) == "15 min"
    assert boundary_class(HOUR_S + 10 * 60) == "5 min"
    assert boundary_class(HOUR_S + 7 * 60) == "minute"


def test_funding_hours_are_00_08_16_utc():
    assert is_funding(HOUR_S) and is_funding(HOUR_S + 8 * 3600)
    assert not is_funding(HOUR_S + 3600)


def test_per_second_bins_by_whole_second():
    ts_us = np.array([0, 999_999, 1_000_000, 2_500_000]) + 10 * 1_000_000
    counts = per_second(ts_us, None, first_s=10, n_s=3)
    assert counts.tolist() == [2, 1, 1]


def test_event_window_and_ratio():
    series = np.full(100, 2.0)
    series[48:50] = 10.0  # the two seconds just before an event at 50
    windows = event_windows(series, 0, np.array([50]), before_s=20, after_s=5)
    assert windows.shape == (1, 25) and windows[0, 18] == 10.0
    assert window_ratio(windows, slice(18, 20), slice(0, 10)) == 5.0


def test_zero_share_and_kurtosis():
    rng = np.random.default_rng(1)
    y = np.concatenate([rng.standard_normal(200_000), np.zeros(50_000), [np.nan]])
    stats = distribution_stats(y)
    assert stats["n"] == 250_000
    assert stats["zero_share"] == pytest.approx(0.2, abs=1e-3)
    normal = distribution_stats(rng.standard_normal(200_000))
    assert abs(normal["excess_kurtosis"]) < 0.1


def test_funding_window_covers_minutes_just_after_funding():
    events = np.array([HOUR_S, HOUR_S + 180, HOUR_S + 181, HOUR_S - 60, HOUR_S - 59])
    assert window_has_funding(events, 180, 60).tolist() == [
        True,  # the funding boundary itself
        True,  # funding exactly 180 s back: the window's first second
        False,  # 181 s back: just outside [e - 180, e + 60)
        False,  # funding at e + 60 is outside the half-open window
        True,  # funding at e + 59 is inside
    ]


def test_hour_sums_group_events_by_utc_hour():
    events = np.array([HOUR_S + 10, HOUR_S + 20, HOUR_S + 3600])
    windows = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])
    hours = np.array([HOUR_S // 3600, HOUR_S // 3600 + 1])
    assert hour_sums(windows, events, hours).tolist() == [[4.0, 6.0], [5.0, 6.0]]


def test_paired_bootstrap_of_the_placebo_against_itself_is_exactly_zero():
    rng = np.random.default_rng(2)
    sums = rng.uniform(1, 2, size=(30, 20))
    out = bootstrap_hours(
        {"a": sums, "placebo": sums}, "placebo", slice(15, 20), slice(0, 10), 200, rng
    )
    assert out["a"]["diff"] == (0.0, 0.0, 0.0)


def test_quantile_bins_are_equal_size_and_ordered():
    x = np.array([5.0, 0.0, 0.0, 0.0, 1.0, -2.0, 0.0, 3.0, 0.0, 0.0])
    bins = quantile_bins(x, 5)
    assert np.bincount(bins).tolist() == [2, 2, 2, 2, 2]
    # A higher bin never holds a smaller value than a lower bin.
    for b in range(4):
        assert x[bins == b].max() <= x[bins == b + 1].min()
    assert bins[5] == 0 and bins[0] == 4  # -2 lowest, 5 highest


def test_bin_means_pool_hours_by_rows_not_by_hour():
    # Hour 0: bin 0 has one row (y=0); hour 1: bin 0 has three rows (y=4).
    bins = np.array([0, 1, 0, 0, 0, 1])
    y = np.array([0.0, 1.0, 4.0, 4.0, 4.0, 1.0])
    hour = np.array([0, 0, 1, 1, 1, 1])
    sums, counts = bin_hour_sums(bins, y, hour, 2, 2)
    (mean, lo, hi), (spread, s_lo, s_hi) = bootstrap_bin_means(
        sums, counts, 200, np.random.default_rng(0)
    )
    assert mean.tolist() == [3.0, 1.0]  # (0 + 12) / 4, not (0 + 4) / 2
    assert spread == -2.0
    assert s_lo < spread < s_hi
    assert lo[1] == hi[1] == 1.0  # every hour agrees on bin 1: no spread
    assert lo[0] < 3.0 < hi[0]
