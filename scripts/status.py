"""Print collector status: file ages, disk, today's volume, reconnects, depth chain.

    DATA_DIR=~/data/raven uv run python scripts/status.py
    DATA_DIR=~/data/raven uv run python scripts/status.py --check --max-age-s 300

The depth chain check reads all of today's depth diffs, so it is only in the
full report, not in --check.

--check prints only problems and exits 1 if any required stream's newest
Parquet file is older than --max-age-s (or missing). Cron uses this mode.
"""

import argparse
import itertools
import json
import os
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq

# Streams that must keep writing. A file lands every flush (60 s), so a stale
# newest file means the stream or the whole collector has stopped.
REQUIRED_STREAMS = [
    "binance_spot/bookTicker",
    "binance_spot/aggTrade",
    "binance_spot/depth",
    "binance_um/bookTicker",
    "binance_um/aggTrade",
    "binance_um/depth",
    "binance_um/markPrice",
]
# Shown but never alerted on: forceOrder only arrives on a liquidation, and
# depth_snapshot only every 10 min.
OPTIONAL_STREAMS = [
    "binance_um/forceOrder",
    "binance_spot/depth_snapshot",
    "binance_um/depth_snapshot",
]
BYTES_PER_GB = 1e9


def newest_part_file(stream_dir: Path) -> Path | None:
    """Return the most recently written part file of a stream, or None."""
    # Partition names sort chronologically (date=YYYY-MM-DD/hour=HH), so only
    # the last date and hour directories need to be listed.
    dates = sorted(stream_dir.glob("date=*"))
    if not dates:
        return None
    hours = sorted(dates[-1].glob("hour=*"))
    if not hours:
        return None
    files = list(hours[-1].glob("*.parquet"))  # skips hidden .tmp files
    if not files:
        return None
    return max(files, key=lambda f: f.stat().st_mtime)


def file_ages_s(data_dir: Path, now_s: float) -> dict[str, float | None]:
    """Return seconds since each stream's newest file was written (None = none)."""
    ages = {}
    for stream in REQUIRED_STREAMS + OPTIONAL_STREAMS:
        newest = newest_part_file(data_dir / stream)
        ages[stream] = None if newest is None else now_s - newest.stat().st_mtime
    return ages


def bytes_written_on(data_dir: Path, date: str) -> int:
    """Return total Parquet bytes in all partitions for one UTC date."""
    return sum(f.stat().st_size for f in data_dir.glob(f"*/*/date={date}/*/*.parquet"))


def connection_counts_since(events_path: Path, since_us: int) -> dict:
    """Count process starts, connects and reconnects in the event log since a time."""
    counts = {"process_starts": 0, "connects": 0, "reconnects": {}}
    if not events_path.exists():
        return counts
    with open(events_path, encoding="utf-8") as f:
        for line in f:
            event = json.loads(line)
            if event["ts_local"] < since_us:
                continue
            if event["event"] == "start":
                counts["process_starts"] += 1
            elif event["event"] == "connect":
                counts["connects"] += 1
                # conn_id 1 is the first connection of a process; anything
                # higher is a reconnect within that process.
                if event["conn_id"] > 1:
                    name = event["connection"]
                    counts["reconnects"][name] = counts["reconnects"].get(name, 0) + 1
    return counts


def count_chain_breaks(diffs: list[dict], venue: str) -> int:
    """Count depth diffs that do not link to the previous diff of their connection."""
    # Binance's sync rules: on spot a diff's first ID is the previous diff's
    # last ID + 1; on the perp each diff carries the previous last ID as `pu`.
    # One break means at least one diff was lost and the book must be resynced.
    ordered = sorted(
        diffs, key=lambda d: (d["run_id"], d["conn_id"], d["final_update_id"])
    )
    breaks = 0
    for prev, cur in itertools.pairwise(ordered):
        if (prev["run_id"], prev["conn_id"]) != (cur["run_id"], cur["conn_id"]):
            # A new connection starts a new chain; its REST snapshot resyncs it.
            continue
        if venue == "binance_um":
            linked = cur["prev_final_update_id"] == prev["final_update_id"]
        else:
            linked = cur["first_update_id"] == prev["final_update_id"] + 1
        if not linked:
            breaks += 1
    return breaks


def depth_chain_on(data_dir: Path, venue: str, date: str) -> dict | None:
    """Return diff, connection and break counts for one venue's depth on a date."""
    hours = sorted(data_dir.glob(f"{venue}/depth/date={date}/hour=*"))
    if not hours:
        return None
    columns = ["run_id", "conn_id", "first_update_id", "final_update_id"]
    if venue == "binance_um":
        columns.append("prev_final_update_id")
    totals = {"diffs": 0, "connections": set(), "breaks": 0}
    previous_last = []  # last diff of the previous hour, so hour edges are checked
    # One hour at a time keeps memory flat as the day grows (CLAUDE.md: chunks).
    for hour_dir in hours:
        files = sorted(hour_dir.glob("*.parquet"))
        if not files:
            continue
        diffs = pq.read_table(files, columns=columns, partitioning=None).to_pylist()
        totals["diffs"] += len(diffs)
        totals["connections"] |= {(d["run_id"], d["conn_id"]) for d in diffs}
        totals["breaks"] += count_chain_breaks(previous_last + diffs, venue)
        newest = max(
            diffs, key=lambda d: (d["run_id"], d["conn_id"], d["final_update_id"])
        )
        previous_last = [newest]
    totals["connections"] = len(totals["connections"])
    return totals


def stale_streams(ages: dict[str, float | None], max_age_s: float) -> list[str]:
    """Return problems for required streams that are missing or too old."""
    problems = []
    for stream in REQUIRED_STREAMS:
        age = ages[stream]
        if age is None:
            problems.append(f"{stream}: no files")
        elif age > max_age_s:
            problems.append(f"{stream}: newest file {age / 60:.1f} min old")
    return problems


def main() -> int:
    """Print the status report, or with --check only problems; return exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="alert mode for cron")
    parser.add_argument("--max-age-s", type=float, default=300)
    args = parser.parse_args()

    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    now_s = time.time()
    ages = file_ages_s(data_dir, now_s)
    problems = stale_streams(ages, args.max_age_s)

    if args.check:
        for problem in problems:
            print(problem)
        return 1 if problems else 0

    today = datetime.fromtimestamp(now_s, tz=UTC)
    midnight_us = int(
        today.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1e6
    )
    print(
        f"Collector status at {today:%Y-%m-%d %H:%M:%S} UTC   (DATA_DIR={data_dir})\n"
    )

    print(f"{'stream':32} newest file age")
    for stream, age in ages.items():
        if age is None:
            shown = "no files"
        else:
            shown = f"{age:6.0f} s"
        flag = "  STALE" if any(p.startswith(stream + ":") for p in problems) else ""
        print(f"{stream:32} {shown}{flag}")

    disk = shutil.disk_usage(data_dir)
    written_gb = bytes_written_on(data_dir, f"{today:%Y-%m-%d}") / BYTES_PER_GB
    print(
        f"\nDisk free:            {disk.free / BYTES_PER_GB:.1f} GB of {disk.total / BYTES_PER_GB:.1f} GB"
    )
    print(f"Written today (UTC):  {written_gb:.2f} GB of Parquet")

    counts = connection_counts_since(data_dir / "events.jsonl", midnight_us)
    print(
        f"Today (UTC):          {counts['process_starts']} process starts, "
        f"{counts['connects']} connects, reconnects by connection: {counts['reconnects'] or 'none'}"
    )

    print("\nDepth update-ID chain today (UTC), breaks within a connection:")
    for venue in ["binance_spot", "binance_um"]:
        chain = depth_chain_on(data_dir, venue, f"{today:%Y-%m-%d}")
        if chain is None:
            print(f"  {venue:14} no depth files")
            continue
        flag = "  LOST DIFFS" if chain["breaks"] else ""
        print(
            f"  {venue:14} {chain['diffs']} diffs, {chain['connections']} connections, "
            f"{chain['breaks']} breaks{flag}"
        )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
