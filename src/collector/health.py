"""Health checks: per-stream counts, silent-stream warnings and event-loop lag."""

import asyncio
import logging
import math
import time

from collector.state import CollectorState

log = logging.getLogger(__name__)

# The lag probe asks to sleep this long and measures how late it wakes up.
LAG_PROBE_INTERVAL_S = 0.1


def summarize_lag(samples_ms: list[float]) -> dict:
    """Return the count, max and p99 (nearest-rank) of loop-lag samples in ms."""
    if not samples_ms:
        return {"n": 0, "max_ms": None, "p99_ms": None}
    ordered = sorted(samples_ms)
    p99_index = math.ceil(0.99 * len(ordered)) - 1
    return {
        "n": len(ordered),
        "max_ms": round(ordered[-1], 3),
        "p99_ms": round(ordered[p99_index], 3),
    }


async def measure_loop_lag(state: CollectorState) -> None:
    """Sleep repeatedly and record how late the loop wakes us, in ms.

    ts_local is stamped when the loop hands us a message. If the loop is busy
    (parsing a burst, a slow callback), messages wait in the socket and get
    stamped late. This lag is a direct measure of that delay.
    """
    loop = asyncio.get_running_loop()
    while True:
        start = loop.time()
        await asyncio.sleep(LAG_PROBE_INTERVAL_S)
        lag_ms = (loop.time() - start - LAG_PROBE_INTERVAL_S) * 1000
        state.loop_lag_ms.append(lag_ms)
        if state.flush_lag_ms is not None:
            state.flush_lag_ms.append(lag_ms)


async def report_health(state: CollectorState) -> None:
    """Every health_interval_s: log counts, warn on silent streams, log loop lag."""
    settings = state.settings
    while True:
        await asyncio.sleep(settings.health_interval_s)
        now = time.time_ns() // 1000

        counts = {key: s.this_interval for key, s in state.stats.items()}
        totals = {key: s.total for key, s in state.stats.items()}
        state.events.write(
            "counts",
            interval_s=settings.health_interval_s,
            counts=counts,
            totals=totals,
        )
        for stats in state.stats.values():
            stats.this_interval = 0

        for key, stats in state.stats.items():
            # A stream that has never delivered is silent since the process started.
            last_seen = stats.last_ts_local or state.start_ts_local
            silent_s = (now - last_seen) / 1e6
            table = key.split("/")[1]
            if silent_s > settings.silence_threshold_s(table):
                log.warning("stream %s silent for %.0f s", key, silent_s)
                state.events.write(
                    "stream_silent", stream=key, silent_s=round(silent_s, 1)
                )

        samples = state.loop_lag_ms
        state.loop_lag_ms = []
        state.events.write("loop_lag", **summarize_lag(samples))
