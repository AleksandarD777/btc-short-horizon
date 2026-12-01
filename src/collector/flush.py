"""Move buffered rows to disk without blocking the event loop."""

import asyncio
import time

import pyarrow as pa

from collector.health import summarize_lag
from collector.schemas import SCHEMAS
from collector.state import CollectorState
from collector.writer import write_parts

# Rows converted to Arrow per slice. Converting Python dicts needs the GIL, so
# it can't usefully run in a thread: a worker doing it starves the loop (we saw
# 228 ms stalls). 2000 rows take ~4 ms, which bounds the stall per slice.
CONVERT_CHUNK_ROWS = 2000


async def rows_to_table(rows: list[dict], schema: pa.Schema) -> pa.Table:
    """Convert rows to an Arrow table in small slices, yielding to the loop."""
    batches = []
    for start in range(0, len(rows), CONVERT_CHUNK_ROWS):
        chunk = rows[start : start + CONVERT_CHUNK_ROWS]
        batches.append(pa.RecordBatch.from_pylist(chunk, schema=schema))
        await asyncio.sleep(0)  # let waiting messages be received and stamped
    return pa.Table.from_batches(batches, schema=schema)


async def flush_all(state: CollectorState) -> None:
    """Write every non-empty buffer to new Parquet part files.

    The swap is instant and the Arrow conversion runs on the loop in small
    slices. Splitting by hour, compression, fsync and rename release the GIL
    and run in a worker thread. Neither delays ts_local stamps by much; the
    flush event records the loop lag seen while it ran, to keep checking that.
    """
    started = time.monotonic()
    state.flush_lag_ms = []  # the lag probe now also records into this list
    try:
        written = await write_all_buffers(state)
    finally:
        flush_lag_ms = state.flush_lag_ms
        state.flush_lag_ms = None
    state.events.write(
        "flush",
        rows=written,
        duration_ms=round((time.monotonic() - started) * 1000, 1),
        # A flush lasts a few probe intervals, so n is small and p99 ~ max.
        loop_lag=summarize_lag(flush_lag_ms),
    )


async def write_all_buffers(state: CollectorState) -> dict[str, int]:
    """Write each non-empty buffer; return rows written per stream."""
    written = {}
    for key, buffer in state.buffers.items():
        rows = buffer.swap()
        if not rows:
            continue
        table = await rows_to_table(rows, SCHEMAS[buffer.table])
        try:
            await asyncio.to_thread(
                write_parts, state.settings.data_dir, buffer.venue, buffer.table, table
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
    return written


async def periodic_flush(state: CollectorState) -> None:
    """Flush all buffers every flush_interval_s."""
    while True:
        await asyncio.sleep(state.settings.flush_interval_s)
        await flush_all(state)
