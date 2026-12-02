import numpy as np

from research.quality import (
    BookSync,
    add_latency,
    duplicate_counts,
    late_episodes,
    latency_percentile,
    new_latency_hist,
    spread_counts,
)


def ids_of(*values):
    return np.array([[v] for v in values], dtype=np.int64)


def quotes(*rows):
    return np.array(rows, dtype=float)


# --- duplicates by ID ---------------------------------------------------------


def test_no_duplicates_when_ids_are_unique():
    ids = ids_of(1, 2, 3)
    assert duplicate_counts(ids, quotes([1], [2], [3]), n_carry=0) == (0, 0)


def test_repeated_id_with_same_content_is_identical_resend():
    ids = ids_of(1, 2, 2)
    assert duplicate_counts(ids, quotes([1], [5], [5]), n_carry=0) == (1, 0)


def test_repeated_id_with_other_content_is_changed():
    ids = ids_of(1, 2, 2)
    assert duplicate_counts(ids, quotes([1], [5], [6]), n_carry=0) == (0, 1)


def test_missing_fields_compare_equal():
    ids = ids_of(7, 7)
    content = quotes([1.0, np.nan], [1.0, np.nan])  # e.g. spot has no qty_no_rpi
    assert duplicate_counts(ids, content, n_carry=0) == (1, 0)


def test_repeat_across_hour_edge_counts_once():
    # First two rows are the previous hour's carry; the repeat of 2 is new.
    ids = ids_of(1, 2, 2, 3)
    assert duplicate_counts(ids, quotes([1], [2], [2], [3]), n_carry=2) == (1, 0)


def test_repeats_inside_the_carry_are_not_counted_again():
    ids = ids_of(2, 2, 3)  # the 2/2 pair was already counted last hour
    assert duplicate_counts(ids, quotes([2], [2], [3]), n_carry=2) == (0, 0)


def test_depth_id_is_the_pair_u_and_U():
    ids = np.array([[10, 12], [10, 13], [10, 12]], dtype=np.int64)
    assert duplicate_counts(ids, quotes([0], [0], [0]), n_carry=0) == (1, 0)


# --- crossed and zero spread ---------------------------------------------------


def test_crossed_includes_zero_spread():
    bid = np.array([100.0, 100.0, 101.0])
    ask = np.array([100.1, 100.0, 100.5])  # normal, locked, crossed
    assert spread_counts(bid, ask) == (2, 1)


def test_normal_book_is_neither():
    assert spread_counts(np.array([99.99]), np.array([100.0])) == (0, 0)


# --- latency histogram -----------------------------------------------------------


def test_latency_percentiles_from_histogram():
    hist = add_latency(new_latency_hist(), np.array([100.04, 120.0, 130.0, 9000.0]))
    assert latency_percentile(hist, 50) == 120.1  # upper edge of the 0.1 ms bin
    assert latency_percentile(hist, 100) == float("inf")  # above 5 s


# --- book sync -----------------------------------------------------------------


def test_spot_book_syncs_when_snapshot_is_bridged():
    sync = BookSync(perp=False)
    sync.diff(1, (1, 1), 101, 105, None)
    sync.snapshot(2, (1, 1), 102)  # L + 1 = 103 lies in [101, 105]
    assert sync.valid
    sync.diff(3, (1, 1), 106, 110, None)
    sync.finish(10)
    assert sync.syncs == 1 and sync.valid_us == 8


def test_snapshot_before_first_diff_still_syncs():
    sync = BookSync(perp=False)
    sync.snapshot(1, (1, 1), 100)
    sync.diff(2, (1, 1), 101, 104, None)
    assert sync.valid


def test_chain_break_invalidates_until_next_snapshot():
    sync = BookSync(perp=False)
    sync.diff(1, (1, 1), 101, 105, None)
    sync.snapshot(2, (1, 1), 102)
    sync.diff(3, (1, 1), 108, 110, None)  # 106..107 missing
    assert not sync.valid and sync.chain_breaks == 1
    sync.snapshot(4, (1, 1), 108)
    sync.diff(5, (1, 1), 111, 112, None)
    assert sync.valid and sync.syncs == 2


def test_perp_chain_uses_pu():
    sync = BookSync(perp=True)
    sync.diff(1, (1, 1), 90, 100, 80)
    sync.snapshot(2, (1, 1), 95)  # U <= L <= u
    sync.diff(3, (1, 1), 103, 110, 100)
    sync.diff(4, (1, 1), 111, 120, 109)  # pu != previous u
    assert sync.chain_breaks == 1 and not sync.valid


def test_new_connection_needs_its_own_snapshot():
    sync = BookSync(perp=False)
    sync.diff(1, (1, 1), 101, 105, None)
    sync.snapshot(2, (1, 1), 102)
    sync.diff(3, (1, 2), 500, 510, None)
    assert not sync.valid and sync.connections == 2


# --- late episodes ---------------------------------------------------------------


def test_late_rows_close_together_form_one_episode():
    ts = np.array([0, 1, 2, 3, 20, 21]) * 1_000_000
    lat = np.array([100, 1500, 2000, 100, 3000, 1200], dtype=float)
    assert late_episodes(ts, lat, 1000, 5) == [
        (1_000_000, 2_000_000, 2, 2000.0),
        (20_000_000, 21_000_000, 2, 3000.0),
    ]


def test_valid_time_ends_at_last_diff_of_a_connection():
    sync = BookSync(perp=False)
    sync.diff(0, (1, 1), 101, 105, None)
    sync.snapshot(0, (1, 1), 102)
    sync.diff(10, (1, 1), 106, 110, None)
    sync.diff(50, (1, 2), 500, 510, None)  # 40 µs gap before the new connection
    sync.finish(60)
    assert sync.intervals == [(0, 10)]
