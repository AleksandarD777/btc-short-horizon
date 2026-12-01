"""Move buffered rows to disk without blocking the event loop."""

import asyncio
import time

from collector.state import CollectorState
from collector.writer import write_parts


async def flush_all(state: CollectorState) -> None:
    """Write every non-empty buffer to new Parquet part files.

    The swap happens on the loop and is instant; the write, fsync and rename
    run in a worker thread, so ts_local stamps aren't delayed by disk I/O.
    """
    started = time.monotonic()
    written = {}
    for key, buffer in state.buffers.items():
        rows = buffer.swap()
        if not rows:
            continue
        try:
            await asyncio.to_thread(
                write_parts, state.settings.data_dir, buffer.venue, buffer.table, rows
            )
        except OSError as exc:
            # Disk full or similar: put the rows back in front of anything that
            # arrived meanwhile, so the next flush retries them in order.
            buffer.rows = rows + buffer.rows
            state.events.write(
                "flush_failed", stream=key, rows=len(rows), error=repr(exc)
            )
            continue
        written[key] = len(rows)
    state.events.write(
        "flush", rows=written, duration_ms=round((time.monotonic() - started) * 1000, 1)
    )


async def periodic_flush(state: CollectorState) -> None:
    """Flush all buffers every flush_interval_s."""
    while True:
        await asyncio.sleep(state.settings.flush_interval_s)
        await flush_all(state)
