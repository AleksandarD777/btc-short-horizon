"""One WebSocket connection: receive, stamp, parse, buffer; reconnect forever."""

import asyncio
import json
import logging
import time

from websockets.asyncio.client import connect

from collector.parse import PARSERS, unknown_keys
from collector.settings import ConnectionConfig, table_name
from collector.snapshot import take_snapshot
from collector.state import CollectorState

log = logging.getLogger(__name__)

BACKOFF_START_S = 1.0
BACKOFF_MAX_S = 60.0
# A connection that stayed up this long counts as healthy: the next failure
# starts the backoff from the beginning again.
STABLE_CONNECTION_S = 60.0
# The client pings the server this often and drops the connection if no pong
# arrives within the timeout. This catches dead sockets that never close.
# Binance's own pings are answered automatically by the websockets library.
CLIENT_PING_INTERVAL_S = 20.0
CLIENT_PING_TIMEOUT_S = 20.0
# On shutdown, wait at most this long for Binance to confirm the close. The
# library default (10 s) made every restart a 10 s gap in the data.
CLOSE_TIMEOUT_S = 1.0
# Reasons receive_messages returns when the server ended the connection on
# purpose: Binance's 24 h limit (a clean close) or a spot serverShutdown.
PLANNED_CLOSE_REASONS = ("closed by server", "serverShutdown")


def backoff_delay_s(attempt: int) -> float:
    """Return the wait before reconnect attempt n (0-based): 1, 2, 4, ... 60 s."""
    return min(BACKOFF_START_S * 2**attempt, BACKOFF_MAX_S)


def reconnect_plan(attempt: int, stable: bool, reason: str) -> tuple[float, int]:
    """Return (seconds to wait, next attempt number) after a disconnect."""
    if stable:
        attempt = 0
    if stable and reason in PLANNED_CLOSE_REASONS:
        # A planned close of a healthy connection: the server is fine, so
        # reconnect at once. Every second spent waiting is a gap in the data.
        # If this attempt fails, the next one backs off from 1 s as usual.
        return 0.0, attempt
    return backoff_delay_s(attempt), attempt + 1


async def run_connection(conn: ConnectionConfig, state: CollectorState) -> None:
    """Keep one connection alive forever, reconnecting with backoff."""
    url = conn.url(state.settings.symbol)
    conn_id = 0
    attempt = 0
    while True:
        conn_id += 1
        connected_at = None
        try:
            async with connect(
                url,
                ping_interval=CLIENT_PING_INTERVAL_S,
                ping_timeout=CLIENT_PING_TIMEOUT_S,
                close_timeout=CLOSE_TIMEOUT_S,
            ) as ws:
                connected_at = time.monotonic()
                state.events.write(
                    "connect", connection=conn.name, conn_id=conn_id, url=url
                )
                reason = await receive_messages(ws, conn, conn_id, state)
        except asyncio.CancelledError:
            state.events.write(
                "disconnect", connection=conn.name, conn_id=conn_id, reason="shutdown"
            )
            raise
        except Exception as exc:  # noqa: BLE001
            # Deliberately broad: whatever kills a connection (network, protocol,
            # a bad message), we log it and reconnect rather than let the process die.
            reason = repr(exc)

        state.events.write(
            "disconnect",
            connection=conn.name,
            conn_id=conn_id,
            reason=reason,
            was_connected=connected_at is not None,  # False: the connect itself failed
        )
        stable = (
            connected_at is not None
            and time.monotonic() - connected_at >= STABLE_CONNECTION_S
        )
        delay_s, attempt = reconnect_plan(attempt, stable, reason)
        state.events.write("reconnect_wait", connection=conn.name, delay_s=delay_s)
        await asyncio.sleep(delay_s)


async def receive_messages(
    ws, conn: ConnectionConfig, conn_id: int, state: CollectorState
) -> str:
    """Handle messages until the server closes; return why the loop ended."""
    first_depth_seen = False
    async for raw in ws:
        # Stamp receive time first, before any parsing. This is the moment the
        # event loop hands us the message (see DECISIONS: loop lag).
        ts_local = time.time_ns() // 1000
        message = json.loads(raw)

        payload = message.get("data")
        stream = message.get("stream")
        if payload is None or stream is None:
            # Not a combined-stream data message. Spot announces a planned
            # disconnect with 'serverShutdown': reconnect now, on our terms.
            if message.get("e") == "serverShutdown":
                return "serverShutdown"
            state.report_once(
                f"unexpected:{conn.name}",
                "unexpected_message",
                connection=conn.name,
                message=str(raw)[:500],
            )
            continue
        if payload.get("e") == "serverShutdown":
            return "serverShutdown"

        # 'btcusdt@depth@100ms' -> 'depth@100ms' -> 'depth'
        table = table_name(stream.split("@", 1)[1])
        if table not in PARSERS:
            state.report_once(
                f"unknown_stream:{stream}",
                "unknown_stream",
                connection=conn.name,
                stream=stream,
            )
            continue
        parser, _ = PARSERS[table]

        extra = unknown_keys(table, payload)
        if extra:
            state.report_once(
                f"unknown_field:{conn.venue}/{table}:{sorted(extra)}",
                "unknown_field",
                venue=conn.venue,
                table=table,
                keys=sorted(extra),
                example=str(raw)[:500],
            )
        try:
            row = parser(payload, ts_local, conn.venue, state.run_id, conn_id)
        except (KeyError, TypeError, ValueError) as exc:
            # Keep going: one malformed message must not take the stream down.
            state.report_once(
                f"parse_error:{conn.venue}/{table}",
                "parse_error",
                venue=conn.venue,
                table=table,
                error=repr(exc),
                example=str(raw)[:500],
            )
            continue
        state.record(conn.venue, table, row)

        # Take a REST snapshot once diffs are flowing on this new connection,
        # so the offline book rebuild has a starting point for every conn_id.
        if table == "depth" and not first_depth_seen:
            first_depth_seen = True
            state.depth_conn_id[conn.venue] = conn_id
            task = asyncio.create_task(
                take_snapshot(conn.venue, conn_id, "connect", state)
            )
            state.background_tasks.add(task)
            task.add_done_callback(state.background_tasks.discard)
    return "closed by server"
