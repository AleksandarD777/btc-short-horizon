"""Export a short window of collected data to CSV files for inspection by eye.

    DATA_DIR=~/data/raven uv run python scripts/export_sample.py
    DATA_DIR=~/data/raven uv run python scripts/export_sample.py \\
        --date 2026-12-02 --start 10:58:00 --end 11:03:00

Read-only: it only reads finished Parquet part files (the collector's
in-progress files are hidden .tmp names). Writes one CSV per stream, plus
timeline.csv and summary.csv, to sample_inspect/ in the repo (git-ignored).
The window is [start, end) on the local receive clock (ts_local), in UTC.
"""

import argparse
import csv
import itertools
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pyarrow.parquet as pq

DEFAULT_START = "10:58:00"
DEFAULT_END = "11:03:00"
DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent / "sample_inspect"
DEPTH_MAX_ROWS = 2000  # depth explodes to one row per level: keep the file small
LIST_TABLES = ["depth", "depth_snapshot"]  # tables whose levels are lists
LEVEL_SIDES = [("bid", "bid_px", "bid_qty"), ("ask", "ask_px", "ask_qty")]
# Binance prices have at most 8 decimals; rounding hides float noise like
# 0.010000000009 in derived columns without losing anything real.
PRICE_DECIMALS = 8
# Columns that differ between two receipts of the same exchange message.
# A duplicate is a row identical to an earlier one in every other column.
RECEIPT_COLUMNS = ["ts_local", "run_id", "conn_id"]
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
# Streams merged into timeline.csv: (source label, venue, table).
TIMELINE_SOURCES = [
    ("spot_bookTicker", "binance_spot", "bookTicker"),
    ("spot_aggTrade", "binance_spot", "aggTrade"),
    ("perp_bookTicker", "binance_um", "bookTicker"),
]
TIMELINE_COLUMNS = [
    "time_local",
    "ts_local",
    "source",
    "time_exchange",
    "latency_ms",
    "bid_px",
    "bid_qty",
    "ask_px",
    "ask_qty",
    "mid",
    "spread",
    "crossed",
    "price",
    "qty",
    "side",
]


def us_to_text(ts_us: int | None) -> str | None:
    """Format int64 µs since epoch as 'YYYY-MM-DD HH:MM:SS.mmm' UTC."""
    if ts_us is None:
        return None
    # timedelta keeps exact integer µs; fromtimestamp(float) could round.
    moment = EPOCH + timedelta(microseconds=ts_us)
    return moment.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def parse_window(date: str, start: str, end: str) -> tuple[int, int]:
    """Return the [start, end) window as int64 µs UTC."""
    start_dt = datetime.fromisoformat(f"{date}T{start}").replace(tzinfo=UTC)
    end_dt = datetime.fromisoformat(f"{date}T{end}").replace(tzinfo=UTC)
    if end_dt <= start_dt:
        raise SystemExit("--end must be after --start")
    return (start_dt - EPOCH) // timedelta(microseconds=1), (
        end_dt - EPOCH
    ) // timedelta(microseconds=1)


def hour_dirs(stream_dir: Path, start_us: int, end_us: int) -> list[Path]:
    """Return the existing date/hour partition dirs that overlap the window."""
    dirs = []
    hour = (EPOCH + timedelta(microseconds=start_us)).replace(
        minute=0, second=0, microsecond=0
    )
    last = EPOCH + timedelta(microseconds=end_us - 1)
    while hour <= last:
        path = stream_dir / f"date={hour:%Y-%m-%d}" / f"hour={hour:%H}"
        if path.is_dir():
            dirs.append(path)
        hour += timedelta(hours=1)
    return dirs


def read_window(stream_dir: Path, start_us: int, end_us: int) -> list[dict]:
    """Return one stream's rows with start <= ts_local < end, sorted by ts_local."""
    files = []
    for directory in hour_dirs(stream_dir, start_us, end_us):
        files += sorted(directory.glob("*.parquet"))  # skips hidden .tmp files
    if not files:
        return []
    table = pq.read_table(
        files,
        # Partition folders (date=, hour=) are not data columns.
        partitioning=None,
        filters=[("ts_local", ">=", start_us), ("ts_local", "<", end_us)],
    )
    return table.sort_by("ts_local").to_pylist()


def with_readable_times(row: dict) -> dict:
    """Return a copy of a row with time_local, time_exchange and latency_ms first."""
    ts_exchange = row.get("ts_exchange")
    readable = {
        "time_local": us_to_text(row["ts_local"]),
        "time_exchange": us_to_text(ts_exchange),
        # Positive = we received it this long after the exchange stamped it.
        "latency_ms": None
        if ts_exchange is None
        else (row["ts_local"] - ts_exchange) / 1000,
    }
    return readable | row


def book_ticker_extras(row: dict) -> dict:
    """Return mid, spread and the crossed flag (bid >= ask) for one BBO row."""
    return {
        "mid": round((row["bid_px"] + row["ask_px"]) / 2, PRICE_DECIMALS),
        "spread": round(row["ask_px"] - row["bid_px"], PRICE_DECIMALS),
        "crossed": row["bid_px"] >= row["ask_px"],
    }


def agg_trade_extras(row: dict) -> dict:
    """Return the aggressor side: buyer is maker means a seller hit the bid."""
    return {"side": "sell" if row["is_buyer_maker"] else "buy"}


def readable_rows(table: str, rows: list[dict]) -> list[dict]:
    """Return rows with readable times and the table's derived columns."""
    out = []
    for row in rows:
        new = with_readable_times(row)
        if table == "bookTicker":
            new = {**new, **book_ticker_extras(row)}
        elif table == "aggTrade":
            new = {**new, **agg_trade_extras(row)}
        out.append(new)
    return out


def explode_levels(rows: list[dict], max_rows: int) -> list[dict]:
    """Return one row per price level per message, stopping after max_rows."""
    out = []
    for message_no, row in enumerate(rows):
        base = {
            k: v
            for k, v in with_readable_times(row).items()
            if k not in ("bid_px", "bid_qty", "ask_px", "ask_qty")
        }
        base["message_no"] = message_no
        for side, px_col, qty_col in LEVEL_SIDES:
            for level, (px, qty) in enumerate(zip(row[px_col], row[qty_col])):
                # level = position in the message, not book depth; qty 0
                # means "remove this price level".
                out.append(
                    base | {"side": side, "level": level, "price": px, "qty": qty}
                )
                if len(out) >= max_rows:
                    return out
    return out


def count_duplicates(rows: list[dict]) -> int:
    """Count rows identical to an earlier row apart from the receipt columns."""
    seen = set()
    duplicates = 0
    for row in rows:
        key = tuple(
            tuple(v) if isinstance(v, list) else v
            for k, v in sorted(row.items())
            if k not in RECEIPT_COLUMNS
        )
        if key in seen:
            duplicates += 1
        seen.add(key)
    return duplicates


def summarize(stream: str, table: str, rows: list[dict], window_s: float) -> dict:
    """Return one summary.csv row for a stream's raw (not exploded) messages."""
    summary = {
        "stream": stream,
        "rows": len(rows),
        "msgs_per_s": round(len(rows) / window_s, 2),
        "duplicates": count_duplicates(rows),
        "crossed": None,
        "zero_spread": None,
        "max_gap_s": None,
        "max_gap_after": None,
    }
    if table == "bookTicker":
        # crossed counts bid >= ask, so it includes the zero-spread rows.
        summary["crossed"] = sum(r["bid_px"] >= r["ask_px"] for r in rows)
        summary["zero_spread"] = sum(r["bid_px"] == r["ask_px"] for r in rows)
    if len(rows) >= 2:
        gaps = [(b["ts_local"] - a["ts_local"], a) for a, b in itertools.pairwise(rows)]
        gap_us, before = max(gaps, key=lambda g: g[0])
        summary["max_gap_s"] = gap_us / 1e6
        summary["max_gap_after"] = us_to_text(before["ts_local"])
    return summary


def timeline_rows(streams: dict[tuple[str, str], list[dict]]) -> list[dict]:
    """Merge the timeline sources into one list sorted by ts_local."""
    merged = []
    for source, venue, table in TIMELINE_SOURCES:
        for row in readable_rows(table, streams.get((venue, table), [])):
            merged.append(
                {c: row.get(c) for c in TIMELINE_COLUMNS} | {"source": source}
            )
    # sorted() is stable: equal ts_local keep the TIMELINE_SOURCES order.
    return sorted(merged, key=lambda r: r["ts_local"])


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write rows to a CSV file, with columns from the first row."""
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    """Export the window; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", default=f"{datetime.now(UTC):%Y-%m-%d}", help="UTC")
    parser.add_argument("--start", default=DEFAULT_START, help="HH:MM:SS UTC")
    parser.add_argument("--end", default=DEFAULT_END, help="HH:MM:SS UTC, exclusive")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    start_us, end_us = parse_window(args.date, args.start, args.end)
    window_s = (end_us - start_us) / 1e6
    args.out.mkdir(parents=True, exist_ok=True)

    streams = {}
    summaries = []
    for stream_dir in sorted(data_dir.glob("binance_*/*")):
        venue, table = stream_dir.parent.name, stream_dir.name
        rows = read_window(stream_dir, start_us, end_us)
        streams[(venue, table)] = rows
        if table in LIST_TABLES:
            out_rows = explode_levels(rows, DEPTH_MAX_ROWS)
        else:
            out_rows = readable_rows(table, rows)
        write_csv(args.out / f"{venue}_{table}.csv", out_rows)
        summaries.append(summarize(f"{venue}/{table}", table, rows, window_s))
        print(f"{venue}/{table}: {len(rows)} messages, {len(out_rows)} CSV rows")

    write_csv(args.out / "timeline.csv", timeline_rows(streams))
    write_csv(args.out / "summary.csv", summaries)
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
