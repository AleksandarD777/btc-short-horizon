"""State shared by all collector tasks: buffers, per-stream stats, the event log."""

import time
from dataclasses import dataclass

from collector.events import EventLog
from collector.settings import Settings, table_name
from collector.writer import TableBuffer


@dataclass
class StreamStats:
    """Message counts for one venue/table stream."""

    total: int = 0
    this_interval: int = 0
    last_ts_local: int | None = None  # receive time of the latest message


class CollectorState:
    """Everything the tasks share. Only touched from the event loop thread."""

    def __init__(self, settings: Settings, run_id: int, events: EventLog):
        self.settings = settings
        self.run_id = run_id
        self.events = events
        self.start_ts_local = time.time_ns() // 1000
        self.buffers: dict[str, TableBuffer] = {}
        self.stats: dict[str, StreamStats] = {}
        # Current conn_id of the connection carrying each venue's depth stream,
        # so periodic snapshots can be tied to the connection they belong to.
        self.depth_conn_id: dict[str, int] = {}
        # Problems already reported once, so a broken field doesn't flood the log.
        self.reported: set[str] = set()
        # Loop-lag samples in ms since the last health report.
        self.loop_lag_ms: list[float] = []
        # While a flush runs, lag samples are also collected here, so each
        # flush event can report the stall it caused. None = no flush running.
        self.flush_lag_ms: list[float] | None = None
        # Fire-and-forget tasks (snapshots) need a reference or they can be
        # garbage-collected before they finish.
        self.background_tasks: set = set()

        # Pre-register every configured stream, so one that never delivers a
        # single message still shows up as silent in the health check.
        for conn in settings.connections:
            for stream in conn.streams:
                self.stats[stream_key(conn.venue, table_name(stream))] = StreamStats()
        for venue in settings.snapshot_urls:
            self.stats[stream_key(venue, "depth_snapshot")] = StreamStats()

    def record(self, venue: str, table: str, row: dict) -> None:
        """Buffer one row and update its stream's stats."""
        key = stream_key(venue, table)
        if key not in self.buffers:
            self.buffers[key] = TableBuffer(venue, table)
        self.buffers[key].append(row)

        stats = self.stats.setdefault(key, StreamStats())
        stats.total += 1
        stats.this_interval += 1
        stats.last_ts_local = row["ts_local"]

    def report_once(self, problem: str, event: str, **fields) -> None:
        """Write an event the first time a given problem is seen in this run."""
        if problem in self.reported:
            return
        self.reported.add(problem)
        self.events.write(event, **fields)


def stream_key(venue: str, table: str) -> str:
    """Return the key for one stream, e.g. 'binance_um/bookTicker'."""
    return f"{venue}/{table}"
