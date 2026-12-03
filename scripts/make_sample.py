"""Make the committed sample in sample_data/ from the full collected data.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/make_sample.py

Writes two folders, each usable as a DATA_DIR:
- sample_data/pre_holdout/derived/: the derived 1 s tables for the whole
  pre-holdout period (grid, features, activity, 100 ms mids). The research
  steps of run_pipeline.py reproduce every report in reports/ from these.
- sample_data/raw_10min/: ten minutes of raw collector output, all streams,
  with the matching lines of events.jsonl. Chosen to hold the 08:00 hourly
  and funding boundary and one depth snapshot per venue, with no gap.
Never includes holdout rows: the derived tables refuse them when built, and
the raw window is read through the holdout-refusing loader.
"""

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from research.data import (
    REPO_DIR,
    US_PER_HOUR,
    datetime_to_us,
    hour_dir,
    load_period,
    read_window,
)
from research.grid import US_PER_S
from research.validation import refuse_holdout

OUT_DIR = REPO_DIR / "sample_data"
DERIVED_FILES = [
    "grid_1s.parquet",
    "features_1s.parquet",
    "activity_1s.parquet",
    "mids_100ms.parquet",
]
RAW_START = "2026-12-02T07:55:00Z"
RAW_END = "2026-12-02T08:05:00Z"
RAW_STREAMS = [
    ("binance_spot", "bookTicker"),
    ("binance_spot", "aggTrade"),
    ("binance_spot", "depth"),
    ("binance_spot", "depth_snapshot"),
    ("binance_um", "bookTicker"),
    ("binance_um", "aggTrade"),
    ("binance_um", "depth"),
    ("binance_um", "depth_snapshot"),
    ("binance_um", "markPrice"),
    ("binance_um", "forceOrder"),
]


def copy_derived(data_dir: Path, out: Path) -> None:
    """Copy the derived tables, refusing any that reach the holdout."""
    cutoff = load_period().cutoff_us
    (out / "derived").mkdir(parents=True, exist_ok=True)
    for name in DERIVED_FILES:
        source = data_dir / "derived" / name
        t = pq.read_table(source, columns=["t_s" if "activity" in name else "t"])
        last_us = t.column(0)[-1].as_py() * (US_PER_S if "activity" in name else 1)
        refuse_holdout(np.array([last_us]), cutoff)
        shutil.copyfile(source, out / "derived" / name)


def copy_raw(data_dir: Path, out: Path, start_us: int, end_us: int) -> None:
    """Copy one window of every raw stream, one part file per hour partition."""
    for venue, table in RAW_STREAMS:
        rows = read_window(data_dir, venue, table, start_us, end_us)
        hours = rows["ts_local"].to_numpy() // US_PER_HOUR * US_PER_HOUR
        for hour in sorted(set(hours.tolist())):
            part = rows.filter(hours == hour)
            folder = hour_dir(out, venue, table, hour)
            folder.mkdir(parents=True, exist_ok=True)
            pq.write_table(part, folder / "part-sample.parquet", compression="zstd")
    with open(data_dir / "events.jsonl", encoding="utf-8") as source:
        lines = [
            line for line in source if start_us <= json.loads(line)["ts_local"] < end_us
        ]
    (out / "events.jsonl").write_text("".join(lines), encoding="utf-8")


def size_mb(folder: Path) -> float:
    """Return the total size of a folder in MB."""
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e6


def main() -> int:
    """Make both sample folders; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    for name in ["pre_holdout", "raw_10min"]:
        shutil.rmtree(OUT_DIR / name, ignore_errors=True)
    copy_derived(data_dir, OUT_DIR / "pre_holdout")
    start = datetime_to_us(datetime.fromisoformat(RAW_START))
    end = datetime_to_us(datetime.fromisoformat(RAW_END))
    copy_raw(data_dir, OUT_DIR / "raw_10min", start, end)
    for name in ["pre_holdout", "raw_10min"]:
        print(f"  sample_data/{name}: {size_mb(OUT_DIR / name):.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
