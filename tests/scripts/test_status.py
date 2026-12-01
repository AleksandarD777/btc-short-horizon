from status import count_chain_breaks


def spot_diff(first, last, conn_id=1):
    return {
        "run_id": 1,
        "conn_id": conn_id,
        "first_update_id": first,
        "final_update_id": last,
    }


def perp_diff(prev_last, last, conn_id=1):
    return {
        "run_id": 1,
        "conn_id": conn_id,
        "first_update_id": prev_last + 5,  # perp U is not part of the chain rule
        "final_update_id": last,
        "prev_final_update_id": prev_last,
    }


def test_spot_chain_unbroken_even_if_rows_arrive_out_of_order():
    diffs = [spot_diff(11, 20), spot_diff(1, 10), spot_diff(21, 30)]
    assert count_chain_breaks(diffs, "binance_spot") == 0


def test_spot_missing_diff_is_one_break():
    diffs = [spot_diff(1, 10), spot_diff(21, 30)]  # 11..20 lost
    assert count_chain_breaks(diffs, "binance_spot") == 1


def test_perp_chain_uses_pu():
    assert count_chain_breaks([perp_diff(0, 10), perp_diff(10, 25)], "binance_um") == 0
    assert count_chain_breaks([perp_diff(0, 10), perp_diff(17, 25)], "binance_um") == 1


def test_new_connection_starts_a_new_chain():
    diffs = [spot_diff(1, 10, conn_id=1), spot_diff(500, 510, conn_id=2)]
    assert count_chain_breaks(diffs, "binance_spot") == 0
