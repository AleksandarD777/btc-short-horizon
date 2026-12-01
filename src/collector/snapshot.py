"""REST order-book snapshots, so books can be rebuilt offline from the diffs."""

import asyncio
import json
import time
import urllib.parse
import urllib.request

from collector.parse import parse_snapshot
from collector.state import CollectorState

REQUEST_TIMEOUT_S = 10.0


def fetch_depth_snapshot(url: str, symbol: str, limit: int) -> tuple[dict, int, int]:
    """GET a depth snapshot; return (body, ts_local at request, ts_local at receipt).

    Blocking network call: run it via asyncio.to_thread.
    """
    query = urllib.parse.urlencode({"symbol": symbol, "limit": limit})
    ts_local_request = time.time_ns() // 1000
    with urllib.request.urlopen(
        f"{url}?{query}", timeout=REQUEST_TIMEOUT_S
    ) as response:
        raw = response.read()
    ts_local = time.time_ns() // 1000
    return json.loads(raw), ts_local_request, ts_local


async def take_snapshot(
    venue: str, conn_id: int, reason: str, state: CollectorState
) -> None:
    """Fetch one snapshot for a venue and buffer it as a depth_snapshot row."""
    settings = state.settings
    try:
        body, ts_local_request, ts_local = await asyncio.to_thread(
            fetch_depth_snapshot,
            settings.snapshot_urls[venue],
            settings.symbol,
            settings.snapshot_limit,
        )
        row = parse_snapshot(
            body,
            ts_local,
            ts_local_request,
            venue,
            settings.symbol,
            state.run_id,
            conn_id,
            reason,
        )
    except (OSError, ValueError, KeyError) as exc:
        # OSError covers network errors, timeouts and HTTP errors (URLError);
        # ValueError/KeyError a malformed body. The next periodic snapshot retries.
        state.events.write(
            "snapshot_failed",
            venue=venue,
            conn_id=conn_id,
            reason=reason,
            error=repr(exc),
        )
        return
    state.record(venue, "depth_snapshot", row)
    state.events.write(
        "snapshot",
        venue=venue,
        conn_id=conn_id,
        reason=reason,
        last_update_id=row["last_update_id"],
        round_trip_ms=(ts_local - ts_local_request) / 1000,
    )


async def periodic_snapshots(state: CollectorState) -> None:
    """Take a snapshot of every venue's book every snapshot_interval_s."""
    while True:
        await asyncio.sleep(state.settings.snapshot_interval_s)
        for venue in state.settings.snapshot_urls:
            # Only once that venue's depth connection is up; the connect-time
            # snapshot covers the start.
            if venue in state.depth_conn_id:
                await take_snapshot(
                    venue, state.depth_conn_id[venue], "periodic", state
                )
