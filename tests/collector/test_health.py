import pytest

from collector.health import summarize_lag


def test_summarize_lag_uses_nearest_rank_p99():
    samples = [float(i) for i in range(1, 201)]  # 1..200 ms
    summary = summarize_lag(samples)
    assert summary == {"n": 200, "max_ms": 200.0, "p99_ms": 198.0}


def test_summarize_lag_empty():
    assert summarize_lag([])["max_ms"] is None


@pytest.mark.parametrize("n", [1, 5, 99, 100, 101])
def test_p99_never_exceeds_max(n):
    summary = summarize_lag([float(i) for i in range(n)])
    assert summary["p99_ms"] <= summary["max_ms"]
