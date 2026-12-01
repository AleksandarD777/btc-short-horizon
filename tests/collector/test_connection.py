from collector.connection import BACKOFF_MAX_S, backoff_delay_s


def test_backoff_doubles_then_caps():
    delays = [backoff_delay_s(n) for n in range(8)]
    assert delays == [1, 2, 4, 8, 16, 32, 60, 60]
    assert max(backoff_delay_s(n) for n in range(100)) == BACKOFF_MAX_S
