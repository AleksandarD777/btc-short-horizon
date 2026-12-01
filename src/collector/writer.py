"""Buffer rows in memory and write them out as new Parquet part files.

Parquet files can't be appended to, so every flush writes new files. Layout:
    DATA_DIR/<venue>/<table>/date=YYYY-MM-DD/hour=HH/part-<first ts_local>-<id>.parquet
Partitions use the UTC hour of ts_local, our receive clock.
"""

import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from collector.schemas import SCHEMAS

US_PER_HOUR = 3_600_000_000


class TableBuffer:
    """In-memory rows for one (venue, table) pair."""

    def __init__(self, venue: str, table: str):
        self.venue = venue
        self.table = table
        self.rows: list[dict] = []

    def append(self, row: dict) -> None:
        """Add one parsed row."""
        self.rows.append(row)

    def swap(self) -> list[dict]:
        """Hand over the buffered rows and start a fresh, empty list.

        This runs on the event loop and is instant, so connections can keep
        appending while the old rows are written in a worker thread.
        """
        rows = self.rows
        self.rows = []
        return rows


def partition_dir(data_dir: Path, venue: str, table: str, hour_index: int) -> Path:
    """Return the directory for one UTC hour (hour_index = ts_local // 1 h)."""
    start = datetime.fromtimestamp(hour_index * 3600, tz=UTC)
    return data_dir / venue / table / f"date={start:%Y-%m-%d}" / f"hour={start:%H}"


def group_by_hour(rows: list[dict]) -> dict[int, list[dict]]:
    """Split rows by the UTC hour of their ts_local, keeping arrival order."""
    groups: dict[int, list[dict]] = {}
    for row in rows:
        hour_index = row["ts_local"] // US_PER_HOUR
        groups.setdefault(hour_index, []).append(row)
    return groups


def write_part(rows: list[dict], schema: pa.Schema, directory: Path) -> Path:
    """Write rows to a new part file atomically: temp name, fsync, rename.

    A crash mid-write leaves only a hidden .tmp file, never a half-written
    .parquet that readers would pick up.
    """
    directory.mkdir(parents=True, exist_ok=True)
    name = f"part-{rows[0]['ts_local']}-{uuid.uuid4().hex[:8]}.parquet"
    final_path = directory / name
    tmp_path = directory / f".{name}.tmp"

    table = pa.Table.from_pylist(rows, schema=schema)
    with open(tmp_path, "wb") as f:
        pq.write_table(table, f, compression="zstd")
        f.flush()
        os.fsync(f.fileno())  # data is on disk before the rename makes it visible
    os.replace(tmp_path, final_path)
    return final_path


def write_parts(data_dir: Path, venue: str, table: str, rows: list[dict]) -> list[Path]:
    """Write one part file per UTC hour touched by these rows.

    Blocking (disk I/O): call it via asyncio.to_thread, never on the loop.
    """
    schema = SCHEMAS[table]
    paths = []
    for hour_index, hour_rows in group_by_hour(rows).items():
        directory = partition_dir(data_dir, venue, table, hour_index)
        paths.append(write_part(hour_rows, schema, directory))
    return paths
