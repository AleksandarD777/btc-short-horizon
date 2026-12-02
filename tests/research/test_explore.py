import numpy as np
import pytest

from research.explore import (
    boundary_class,
    cross_corr,
    distribution_stats,
    event_windows,
    is_funding,
    per_second,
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
