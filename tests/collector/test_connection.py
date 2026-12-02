from collector.connection import BACKOFF_MAX_S, backoff_delay_s, reconnect_plan


def test_backoff_doubles_then_caps():
    delays = [backoff_delay_s(n) for n in range(8)]
    assert delays == [1, 2, 4, 8, 16, 32, 60, 60]
    assert max(backoff_delay_s(n) for n in range(100)) == BACKOFF_MAX_S


def test_planned_close_of_stable_connection_reconnects_at_once():
    assert reconnect_plan(5, stable=True, reason="closed by server") == (0.0, 0)
    assert reconnect_plan(5, stable=True, reason="serverShutdown") == (0.0, 0)


def test_failure_after_immediate_reconnect_backs_off_from_one_second():
    # The immediate reconnect returned attempt 0; if it fails, wait 1 s.
    assert reconnect_plan(0, stable=False, reason="OSError()") == (1, 1)


def test_unplanned_or_short_lived_close_backs_off():
    # Stable but dropped by an error: backoff restarts at 1 s, not 0.
    assert reconnect_plan(5, stable=True, reason="ConnectionClosedError()") == (1, 1)
    # A server close of a connection that just opened is not trusted as planned.
    assert reconnect_plan(3, stable=False, reason="closed by server") == (8, 4)
