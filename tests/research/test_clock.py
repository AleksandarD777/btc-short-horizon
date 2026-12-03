import numpy as np
import pytest

from research.clock import add_clock, after_boundary, boundary_kind
from research.stats import block_bootstrap_ratio, newey_west_test

S = 1_000_000
HOUR = 1_796_198_400 * S  # 2026-12-02 00:00:00 UTC


def test_flag_covers_the_60_seconds_from_each_5_min_boundary():
    t = HOUR + np.array([-1, 0, 59, 60, 299, 300, 359, 360, 900, 959]) * S
    assert after_boundary(t).tolist() == [
        False, True, True, False, False, True, True, False, True, True
    ]  # fmt: skip


def test_boundary_kind_names_the_last_boundary():
    t = HOUR + np.array([30, 330, 930, 3599]) * S  # 3599: last boundary is :55
    assert boundary_kind(t).tolist() == ["hourly", "5 min", "15 min", "5 min"]


def test_add_clock_appends_flag_and_products():
    x = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
    out = add_clock(x, np.array([True, False]), [0, 2])
    assert out.tolist() == [[1, 2, 3, 1, 1, 3], [4, 5, 6, 0, 0, 0]]


def test_newey_west_widens_the_error_for_overlapping_rows():
    rng = np.random.default_rng(0)
    iid = rng.normal(size=5000)
    # Each value repeated 5 times: like overlapping 5 s labels.
    overlapping = np.repeat(rng.normal(size=1000), 5)
    assert newey_west_test(iid, 0)["se"] == pytest.approx(iid.std() / np.sqrt(len(iid)))
    ratio = (
        newey_west_test(overlapping, 5)["se"] / newey_west_test(overlapping, 0)["se"]
    )
    assert 1.8 < ratio < 2.4  # about sqrt(5) for perfectly repeated blocks
    assert newey_west_test(np.array([1.0, 3.0, 1.0, 3.0]), 0)["p"] < 0.05


def test_block_bootstrap_resamples_whole_blocks():
    # Every block has the same mean: no band at all.
    num = np.array([1.0, 3.0, 2.0, 2.0, 0.0, 4.0])
    block = np.array([0, 0, 1, 1, 2, 2])
    value, lo, hi = block_bootstrap_ratio(
        num, np.ones(6), block, 200, np.random.default_rng(0)
    )
    assert value == lo == hi == 2.0
    # Different block means: the band opens and contains the value.
    num = np.array([1.0, 1.0, 2.0, 2.0, 6.0, 6.0])
    value, lo, hi = block_bootstrap_ratio(
        num, np.ones(6), block, 200, np.random.default_rng(0)
    )
    assert lo < value == 3.0 < hi
