"""Read collected Parquet data one hour at a time, refusing holdout rows.

Every research loader goes through this module. Rows with ts_local at or after
the holdout cutoff (config/holdout.toml) are never returned unless the caller
passes holdout=True; scripts expose that only as --holdout. Reading one hour
partition at a time keeps memory flat on the shared 12 GB VPS.

Exempt: scripts/status.py and scripts/notify.py. They are monitoring (file
ages, row counts, depth-chain breaks) and never look at prices or targets.
"""

import argparse
import os
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from collector.schemas import SCHEMAS
from research.grid import US_PER_HOUR, US_PER_S
from research.validation import refuse_holdout

REPO_DIR = Path(__file__).resolve().parents[2]
HOLDOUT_CONFIG = REPO_DIR / "config" / "holdout.toml"
# Where scripts write reports and figures. The pipeline points this elsewhere
# when it runs on the 10-minute raw sample, so the committed reports (from
# the full data) are not overwritten.
REPORTS_DIR = Path(os.environ.get("REPORTS_DIR", REPO_DIR / "reports"))
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


@dataclass(frozen=True)
class Period:
    """Collection period and holdout cutoff, all int64 µs UTC."""

    start_us: int
    stop_us: int
    cutoff_us: int


def datetime_to_us(moment: datetime) -> int:
    """Convert a tz-aware datetime to int64 µs since the epoch, exactly."""
    return (moment - EPOCH) // timedelta(microseconds=1)


def us_to_datetime(ts_us: int) -> datetime:
    """Convert int64 µs since the epoch to a UTC datetime, exactly."""
    return EPOCH + timedelta(microseconds=ts_us)


def load_period(path: Path = HOLDOUT_CONFIG) -> Period:
    """Read the collection period and holdout cutoff from the config."""
    with open(path, "rb") as f:
        config = tomllib.load(f)
    period = Period(
        start_us=datetime_to_us(config["collection_start"]),
        stop_us=datetime_to_us(config["collection_stop"]),
        cutoff_us=datetime_to_us(config["holdout_cutoff"]),
    )
    if not period.start_us < period.cutoff_us < period.stop_us:
        raise ValueError(f"holdout config out of order: {period}")
    return period


def allowed_end_us(end_us: int, period: Period, holdout: bool) -> int:
    """Return the end of a read window: clipped to the cutoff unless holdout."""
    if holdout:
        return end_us
    return min(end_us, period.cutoff_us)


def hour_starts(start_us: int, end_us: int) -> list[int]:
    """Return the start (µs) of every UTC hour overlapping [start_us, end_us)."""
    first = start_us - start_us % US_PER_HOUR
    return list(range(first, end_us, US_PER_HOUR))


def hour_dir(data_dir: Path, venue: str, table: str, hour_start_us: int) -> Path:
    """Return the partition directory for one stream and hour."""
    hour = us_to_datetime(hour_start_us)
    return data_dir / venue / table / f"date={hour:%Y-%m-%d}" / f"hour={hour:%H}"


def iter_hours(
    data_dir: Path,
    venue: str,
    table: str,
    start_us: int,
    end_us: int,
    columns: list[str] | None = None,
    *,
    holdout: bool = False,
    period: Period | None = None,
) -> Iterator[tuple[int, pa.Table]]:
    """Yield (hour_start_us, rows) per hour with start <= ts_local < end.

    Without holdout=True the window ends at the cutoff, and hour folders that
    start at or after the cutoff are never opened.
    """
    period = period or load_period()
    end_us = allowed_end_us(end_us, period, holdout)
    if columns is not None and "ts_local" not in columns:
        columns = ["ts_local", *columns]
    for hour_start in hour_starts(start_us, end_us):
        files = sorted(hour_dir(data_dir, venue, table, hour_start).glob("*.parquet"))
        if not files:
            continue
        rows = pq.read_table(
            files,
            columns=columns,
            partitioning=None,  # date=/hour= folder names are not data columns
            filters=[("ts_local", ">=", start_us), ("ts_local", "<", end_us)],
        )
        yield hour_start, rows.sort_by("ts_local")


def read_window(
    data_dir: Path,
    venue: str,
    table: str,
    start_us: int,
    end_us: int,
    columns: list[str] | None = None,
    *,
    holdout: bool = False,
    period: Period | None = None,
) -> pa.Table:
    """Return all rows of one stream in a window; for short windows only."""
    parts = [
        rows
        for _, rows in iter_hours(
            data_dir,
            venue,
            table,
            start_us,
            end_us,
            columns,
            holdout=holdout,
            period=period,
        )
    ]
    if not parts:
        schema = SCHEMAS[table]
        if columns is not None:
            schema = pa.schema(
                [schema.field(c) for c in dict.fromkeys(["ts_local", *columns])]
            )
        return schema.empty_table()
    return pa.concat_tables(parts)


def add_holdout_arg(parser: argparse.ArgumentParser) -> None:
    """Add the --holdout flag; without it no holdout row is ever loaded."""
    parser.add_argument(
        "--holdout",
        action="store_true",
        help="also load rows at or after the holdout cutoff (final evaluation only)",
    )


def load_model_rows(
    data_dir: Path,
    cutoff_us: int,
    horizons: list[int],
    columns: list[str],
    holdout: bool = False,
) -> dict:
    """Return t, the targets and a feature matrix for the usable grid rows.

    Usable: kept by the gap mask and every requested column present. Targets
    can still be NaN at the end of the data; callers handle that per horizon.
    Refuses a grid that reaches the holdout, unless holdout=True: then it reads
    the _with_holdout files (final evaluation only).
    """
    suffix = "_with_holdout" if holdout else ""
    grid = pq.read_table(data_dir / "derived" / f"grid_1s{suffix}.parquet")
    feats = pq.read_table(data_dir / "derived" / f"features_1s{suffix}.parquet")
    t = grid["t"].to_numpy()
    if not np.array_equal(t, feats["t"].to_numpy()):
        raise SystemExit("grid and features are out of step; rebuild features")
    if not holdout:
        refuse_holdout(t, cutoff_us)
    x = np.column_stack([feats[c].to_numpy() for c in columns])
    usable = grid["keep"].to_numpy() & np.isfinite(x).all(axis=1)
    rows = {"t": t[usable], "x": x[usable], "n_grid": len(t)}
    for h in horizons:
        rows[h] = grid[f"y{h}"].to_numpy()[usable]
    return rows


def add_window_args(parser: argparse.ArgumentParser) -> None:
    """Add --start / --end (ISO UTC) to limit a build to part of the period."""
    parser.add_argument("--start", help="first UTC time, e.g. 2026-12-02T07:55:00Z")
    parser.add_argument("--end", help="end UTC time (exclusive), same format")


def window_from_args(args, period: Period, now_us: int, settle_s: int):
    """Return (start_us, end_us) for a build: the whole period up to now - settle,
    narrowed by --start / --end, and never past the cutoff unless --holdout.
    """
    start_us = period.start_us
    end_us = min(now_us - settle_s * US_PER_S, period.stop_us)
    if args.start:
        start_us = max(start_us, datetime_to_us(datetime.fromisoformat(args.start)))
    if args.end:
        end_us = min(end_us, datetime_to_us(datetime.fromisoformat(args.end)))
    return start_us, allowed_end_us(end_us, period, args.holdout)
