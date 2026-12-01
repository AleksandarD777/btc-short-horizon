"""Machine-readable event log: one JSON object per line in DATA_DIR/events.jsonl.

The data-quality report and gap handling are built from this file, so every
connect, disconnect, snapshot and health sample goes here.
"""

import json
import logging
import time
from pathlib import Path

log = logging.getLogger(__name__)


class EventLog:
    """Append-only JSON-lines event log."""

    def __init__(self, path: Path, run_id: int):
        path.parent.mkdir(parents=True, exist_ok=True)
        # Line-buffered: each event reaches the OS as soon as it is written.
        # These are tiny writes without fsync, so they don't stall the loop the
        # way a Parquet flush would.
        # Held open for the life of the process, closed in close().
        self._file = open(path, "a", buffering=1, encoding="utf-8")  # noqa: SIM115
        self.run_id = run_id

    def write(self, event: str, **fields) -> None:
        """Append one event, stamped with the local time in µs."""
        record = {
            "ts_local": time.time_ns() // 1000,
            "run_id": self.run_id,
            "event": event,
            **fields,
        }
        self._file.write(json.dumps(record) + "\n")
        log.info("%s %s", event, fields)

    def close(self) -> None:
        """Close the file."""
        self._file.close()
