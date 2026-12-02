"""Build the data-quality report over all collected, pre-cutoff data.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/quality_report.py

Reads one hour partition at a time. Writes reports/data_quality.md (a block
to paste into the README) and three plots to reports/figures/.
"""

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow.compute as pc

from research import plots
from research.data import (
    REPO_DIR,
    US_PER_HOUR,
    add_holdout_arg,
    iter_hours,
    load_period,
    read_window,
)
from research.gaps import (
    CONNECTION_STREAMS,
    Segment,
    cross_check,
    in_gaps,
    load_known_gaps,
    merge_segments,
    seams,
    union_us,
)
from research.quality import (
    BookSync,
    add_latency,
    duplicate_counts,
    lag_summary,
    late_episodes,
    latency_percentile,
    merge_episodes,
    new_latency_hist,
    spread_counts,
)

REPORT_DIR = REPO_DIR / "reports"
FIGURE_DIR = REPORT_DIR / "figures"
# Stop a little before "now" so the collector's newest flush is complete.
SETTLE_S = 120
STREAMS = [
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
# The exchange ID that should never repeat, per table.
ID_COLUMNS = {
    "bookTicker": ["update_id"],
    "aggTrade": ["agg_id"],
    "depth": ["first_update_id", "final_update_id"],
}
# Fields that must match for a repeated ID to count as an identical resend.
CONTENT_COLUMNS = {
    "bookTicker": ["bid_px", "bid_qty", "ask_px", "ask_qty"],
    "aggTrade": ["price", "qty", "first_trade_id", "last_trade_id"],
    "depth": ["prev_final_update_id", "n_bid_levels", "n_ask_levels"],
}
# Latency is ts_local - ts_exchange, where ts_exchange is Binance's event time E.
# Spot bookTicker carries no E, so spot latency comes from aggTrade.
LATENCY_STREAMS = {
    ("binance_spot", "aggTrade"): "spot (aggTrade, E)",
    ("binance_um", "bookTicker"): "perp (bookTicker, E)",
}
PERCENTILES = [50, 90, 99, 99.9]
# A repeat of an ID across an hour edge is checked against the last 5 min of
# the previous hour only: repeats far apart in time would be a different bug,
# and carrying a whole busy hour (up to 4 M perp quotes) doubles memory.
CARRY_US = 5 * 60 * 1_000_000
# Late delivery: rows more than 1 s behind the exchange; late rows less than
# 5 s apart form one episode.
LATE_MS = 1000
LATE_MERGE_S = 5


def us_text(ts_us: int, fmt: str = "%d %b %H:%M:%S") -> str:
    """Format µs UTC as text."""
    return datetime.fromtimestamp(ts_us / 1e6, tz=UTC).strftime(fmt)


def columns_for(venue: str, table: str) -> list[str]:
    """Return the columns the report needs from one stream."""
    columns = ["run_id", "conn_id"]
    columns += ID_COLUMNS.get(table, []) + [
        c for c in CONTENT_COLUMNS.get(table, []) if not c.startswith("n_")
    ]
    if table == "depth":
        columns += ["bid_px", "ask_px"]  # only their lengths are used
        if venue == "binance_spot":
            columns.remove("prev_final_update_id")
    if (venue, table) in LATENCY_STREAMS:
        columns.append("ts_exchange")
    return list(dict.fromkeys(columns))


def content_array(rows, venue: str, table: str) -> np.ndarray:
    """Return the (n, m) float array of a table's content fields."""
    fields = []
    for name in CONTENT_COLUMNS[table]:
        if name == "n_bid_levels":
            values = pc.list_value_length(rows["bid_px"])
        elif name == "n_ask_levels":
            values = pc.list_value_length(rows["ask_px"])
        elif name not in rows.column_names:
            values = None  # spot depth has no pu
        else:
            values = rows[name]
        if values is None:
            fields.append(np.full(rows.num_rows, np.nan))
        else:
            fields.append(values.to_numpy(zero_copy_only=False).astype(float))
    return np.column_stack(fields)


def feed_book(sync: BookSync, rows, snapshots: list[tuple], pos: int, perp: bool):
    """Feed one hour of diffs, interleaved with snapshots, to a BookSync.

    Returns the index of the next unused snapshot.
    """
    ts = rows["ts_local"].to_pylist()
    runs = rows["run_id"].to_pylist()
    conns = rows["conn_id"].to_pylist()
    first_ids = rows["first_update_id"].to_pylist()
    last_ids = rows["final_update_id"].to_pylist()
    prev_ids = rows["prev_final_update_id"].to_pylist() if perp else [None] * len(ts)
    for i, t in enumerate(ts):
        while pos < len(snapshots) and snapshots[pos][0] <= t:
            snap_ts, snap_conn, snap_id = snapshots[pos]
            sync.snapshot(snap_ts, snap_conn, snap_id)
            pos += 1
        sync.diff(t, (runs[i], conns[i]), first_ids[i], last_ids[i], prev_ids[i])
    return pos


def scan_streams(data_dir: Path, start_us: int, end_us: int, known_gaps, holdout):
    """Read every stream hour by hour and accumulate all per-stream results."""
    results = {}
    for venue, table in STREAMS:
        stream = f"{venue}/{table}"
        res = {
            "rows": 0,
            "rates": [],
            "segments": [],
            "dup_same": 0,
            "dup_changed": 0,
            "crossed": 0,
            "zero_spread": 0,
            "hist": new_latency_hist(),
            "latency_excluded": 0,
            "late": [],
        }
        perp = venue == "binance_um"
        if table == "depth":
            snaps = read_window(
                data_dir,
                venue,
                "depth_snapshot",
                start_us,
                end_us,
                ["run_id", "conn_id", "last_update_id"],
                holdout=holdout,
            ).to_pylist()
            snapshots = [
                (s["ts_local"], (s["run_id"], s["conn_id"]), s["last_update_id"])
                for s in snaps
            ]
            sync, snap_pos = BookSync(perp), 0
        carry_ids = carry_content = None
        for hour, rows in iter_hours(
            data_dir,
            venue,
            table,
            start_us,
            end_us,
            columns_for(venue, table),
            holdout=holdout,
        ):
            n = rows.num_rows
            covered_s = (min(hour + US_PER_HOUR, end_us) - max(hour, start_us)) / 1e6
            res["rows"] += n
            res["rates"].append((hour, n / covered_s))
            if n == 0:
                continue
            grouped = rows.group_by(["run_id", "conn_id"]).aggregate(
                [("ts_local", "min"), ("ts_local", "max")]
            )
            for g in grouped.to_pylist():
                res["segments"].append(
                    Segment(
                        g["run_id"], g["conn_id"], g["ts_local_min"], g["ts_local_max"]
                    )
                )
            if table in ID_COLUMNS:
                ids = np.column_stack(
                    [rows[c].to_numpy().astype(np.int64) for c in ID_COLUMNS[table]]
                )
                content = content_array(rows, venue, table)
                n_carry = 0
                if carry_ids is not None:
                    n_carry = len(carry_ids)
                    ids = np.concatenate([carry_ids, ids])
                    content = np.concatenate([carry_content, content])
                same, changed = duplicate_counts(ids, content, n_carry)
                res["dup_same"] += same
                res["dup_changed"] += changed
                hour_ts = rows["ts_local"].to_numpy()
                keep = hour_ts >= hour_ts[-1] - CARRY_US
                carry_ids, carry_content = ids[n_carry:][keep], content[n_carry:][keep]
            if table == "bookTicker":
                crossed, zero = spread_counts(
                    rows["bid_px"].to_numpy(), rows["ask_px"].to_numpy()
                )
                res["crossed"] += crossed
                res["zero_spread"] += zero
            if (venue, table) in LATENCY_STREAMS:
                has_e = rows.filter(pc.is_valid(rows["ts_exchange"]))
                ts_local = has_e["ts_local"].to_numpy()
                latency_ms = (ts_local - has_e["ts_exchange"].to_numpy()) / 1000
                excluded = in_gaps(ts_local, known_gaps)
                res["latency_excluded"] += int(excluded.sum())
                res["hist"] = add_latency(res["hist"], latency_ms[~excluded])
                res["late"] += late_episodes(
                    ts_local[~excluded], latency_ms[~excluded], LATE_MS, LATE_MERGE_S
                )
            if table == "depth":
                snap_pos = feed_book(sync, rows, snapshots, snap_pos, perp)
            print(f"  {stream} {us_text(hour, '%d %b %H:00')}: {n} rows", flush=True)
        if table == "depth":
            sync.finish(end_us)
            res["book"] = sync
        res["segments"] = merge_segments(res["segments"])
        res["late"] = merge_episodes(res["late"], LATE_MERGE_S)
        results[stream] = res
    return results


def read_events(events_path: Path, start_us: int, end_us: int) -> list[dict]:
    """Return events.jsonl entries with start <= ts_local < end."""
    events = []
    with open(events_path, encoding="utf-8") as f:
        for line in f:
            event = json.loads(line)
            if start_us <= event["ts_local"] < end_us:
                events.append(event)
    return events


def fmt_ms(value) -> str:
    """Format a millisecond value for a table."""
    if value is None:
        return "-"
    if value == float("inf"):
        return "> 5000"
    if value >= 1000:
        return f"{value:,.0f}"
    return f"{value:.1f}"


def build_markdown(period, start_us, end_us, results, gaps, checks, events) -> str:
    """Return the report as markdown."""
    span_us = end_us - start_us
    gap_us = union_us(gaps, start_us, end_us)
    out = []
    out.append("## Data quality\n")
    out.append(
        f"Continuous capture from **{us_text(start_us)} UTC** to "
        f"**{us_text(end_us)} UTC** (holdout cutoff "
        f"{us_text(period.cutoff_us, '%d %b %H:%M:%S')} UTC; nothing after it "
        f"is read). **{span_us / 3.6e9:.1f} h** elapsed, "
        f"**{(span_us - gap_us) / 3.6e9:.1f} h** captured, uptime "
        f"**{100 * (1 - gap_us / span_us):.3f}%** "
        f"({gap_us / 1e6:.1f} s in gaps).\n"
    )

    out.append("### Gaps\n")
    out.append("| start (UTC) | length | type | what |")
    out.append("|---|---|---|---|")
    for g in sorted(gaps, key=lambda g: g.start_us):
        if g.start_us < start_us:
            continue  # the restart that ends where continuous capture begins
        out.append(
            f"| {us_text(g.start_us)}.{g.start_us % 1_000_000 // 1000:03d} | "
            f"{(g.end_us - g.start_us) / 1e6:.1f} s | {g.kind} | {g.detail[:90]} |"
        )
    out.append(
        "\nType *known* comes from `config/known_gaps.toml`; *seam* and "
        "*run_change* are found in the data (last row of one connection to the "
        "first row of the next). Cross-check of the known gaps against the data:\n"
    )
    out += [f"- {line}" for line in checks]

    out.append("\n### Messages per second\n")
    out.append("| stream | rows | mean msg/s | lowest hour | highest hour |")
    out.append("|---|---|---|---|---|")
    for stream, res in results.items():
        rates = [r for _, r in res["rates"]] or [0.0]
        mean = res["rows"] / (span_us / 1e6)
        out.append(
            f"| {stream} | {res['rows']:,} | {mean:.2f} | {min(rates):.2f} | "
            f"{max(rates):.2f} |"
        )
    out.append("\n![Message rates](reports/figures/message_rates.png)\n")

    out.append("### Latency (ts_local − ts_exchange)\n")
    out.append(
        "`ts_exchange` is Binance's event time `E` (when it pushed the message). "
        "Spot bookTicker has no `E`, so spot latency is measured on aggTrade; "
        "perp on bookTicker. Rows inside known gaps are left out (the 2 Dec "
        "freeze stamped a backlog up to 365 s late).\n"
    )
    out.append("| | messages | p50 | p90 | p99 | p99.9 | max bin | left out |")
    out.append("|---|---|---|---|---|---|---|---|")
    for (venue, table), label in LATENCY_STREAMS.items():
        res = results[f"{venue}/{table}"]
        hist = res["hist"]
        pcts = [fmt_ms(latency_percentile(hist, q)) for q in PERCENTILES]
        top = fmt_ms(latency_percentile(hist, 100))
        out.append(
            f"| {label} | {hist.sum():,} | "
            + " | ".join(f"{p} ms" for p in pcts)
            + f" | {top} ms | {res['latency_excluded']:,} |"
        )
    out.append("\n![Latency](reports/figures/latency_cdf.png)\n")
    out.append(
        f"**Late-delivery episodes** (latency > {LATE_MS} ms outside known gaps, "
        f"late rows < {LATE_MERGE_S} s apart grouped). The collector's loop lag "
        "stayed normal in these, so the delay was upstream (network or Binance). "
        "Late `ts_local` cannot leak future data, but features built then are stale.\n"
    )
    out.append("| stream | start (UTC) | length | late rows | max latency |")
    out.append("|---|---|---|---|---|")
    for (venue, table), label in LATENCY_STREAMS.items():
        episodes = results[f"{venue}/{table}"]["late"]
        big = [e for e in episodes if e[2] >= 100]  # skip single stragglers
        for first, last, n, top in big:
            out.append(
                f"| {label} | {us_text(first)} | {(last - first) / 1e6:.0f} s | "
                f"{n:,} | {top:,.0f} ms |"
            )
        small = len(episodes) - len(big)
        if small:
            out.append(f"| {label} | {small} more short episode(s), < 100 rows | | | |")
    out.append("")

    lag = [e for e in events if e["event"] == "loop_lag"]
    flushes = [e for e in events if e["event"] == "flush"]
    flush_lag = [
        e["loop_lag"]["max_ms"]
        for e in flushes
        if e.get("loop_lag") and e["loop_lag"].get("max_ms") is not None
    ]
    rows = [
        ("event-loop lag, max per minute", lag_summary([e["max_ms"] for e in lag])),
        ("event-loop lag, p99 per minute", lag_summary([e["p99_ms"] for e in lag])),
        ("loop lag during a flush (max)", lag_summary(flush_lag)),
        ("flush duration", lag_summary([e["duration_ms"] for e in flushes])),
    ]
    out.append("### Collector lag\n")
    out.append(
        "From `events.jsonl`. Loop lag is how late a 100 ms sleep wakes up; "
        "it bounds how late `ts_local` can be stamped. Per-flush lag is logged "
        "since the 2 Dec 14:02 restart.\n"
    )
    out.append("| | samples | median | p99 | max |")
    out.append("|---|---|---|---|---|")
    for name, s in rows:
        out.append(
            f"| {name} | {s['n']:,} | {fmt_ms(s['p50_ms'])} ms | "
            f"{fmt_ms(s['p99_ms'])} ms | {fmt_ms(s['max_ms'])} ms |"
        )
    out.append(
        "\nThe 365 s maximum is the 2 Dec freeze (see Incident). "
        "![Loop lag](reports/figures/loop_lag.png)\n"
    )

    out.append("### Duplicates and anomalies\n")
    out.append(
        "A duplicate is an ID seen again (bookTicker `update_id`, aggTrade "
        "`agg_id`, depth `(U, u)`), split into identical resends and repeats "
        "with changed content. Crossed means bid ≥ ask (includes zero spread). "
        "Nothing is dropped at collection.\n"
    )
    out.append(
        "| stream | duplicate, identical | duplicate, changed | crossed | zero spread |"
    )
    out.append("|---|---|---|---|---|")
    for stream, res in results.items():
        table = stream.split("/")[1]
        if table not in ID_COLUMNS:
            continue
        spread = (
            (f"{res['crossed']:,}", f"{res['zero_spread']:,}")
            if table == "bookTicker"
            else ("-", "-")
        )
        out.append(
            f"| {stream} | {res['dup_same']:,} | {res['dup_changed']:,} | "
            f"{spread[0]} | {spread[1]} |"
        )

    out.append("\n### Depth: resyncs and book_valid\n")
    out.append(
        "Offline sync check, no level book: a book is valid once a REST snapshot "
        "is bridged by a diff and stays valid while every diff links to the "
        "previous one (spot `U = prev u + 1`, perp `pu = prev u`).\n"
    )
    out.append("| venue | connections | syncs | chain breaks | book_valid coverage |")
    out.append("|---|---|---|---|---|")
    for stream, res in results.items():
        if "book" not in res:
            continue
        b = res["book"]
        # Valid time inside a known gap (e.g. the freeze) does not count.
        in_gap = sum(union_us(gaps, a, z) for a, z in b.intervals)
        coverage = (b.valid_us - in_gap) / span_us
        out.append(
            f"| {stream.split('/')[0]} | {b.connections} | {b.syncs} | "
            f"{b.chain_breaks} | {100 * coverage:.3f}% |"
        )

    out.append("\n### Incident: 2 Dec, machine froze for 6 minutes\n")
    out.append(
        "Shared VPS, another user's job ran out of memory, machine froze for 6 "
        "minutes (15:09:19–15:15:26 UTC). The collector survived but recorded "
        "nothing in that window; messages queued meanwhile were read in a burst "
        "with `ts_local` up to 365 s late. Those rows lie inside the known gap and "
        "are excluded from latency statistics and masked out of the grid. Delivery "
        "was already over 1 s late from 15:09:04 as the machine slowed, so the "
        "known gap starts there (15:09:04–15:15:26, 382 s). Spot "
        "and perp-public reconnected; depth resynced from fresh snapshots. "
        "Details: `notes/incidents.md`.\n"
    )
    return "\n".join(out) + "\n"


def main() -> int:
    """Build the report; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_holdout_arg(parser)
    args = parser.parse_args()
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()

    period = load_period()
    start_us = period.start_us
    end_us = int((time.time() - SETTLE_S) * 1e6)
    if not args.holdout:
        end_us = min(end_us, period.cutoff_us)
    known = load_known_gaps()

    results = scan_streams(data_dir, start_us, end_us, known, args.holdout)
    found = []
    for connection, (venue, table) in CONNECTION_STREAMS.items():
        found += seams(results[f"{venue}/{table}"]["segments"], connection)
    gaps = known + found
    checks = cross_check(known, found, start_us)
    events = read_events(data_dir / "events.jsonl", start_us, end_us)

    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    rates = {s: r["rates"] for s, r in results.items() if "snapshot" not in s}
    plots.message_rates(rates).savefig(FIGURE_DIR / "message_rates.png", dpi=110)
    hists = {
        label: results[f"{v}/{t}"]["hist"] for (v, t), label in LATENCY_STREAMS.items()
    }
    plots.latency_cdf(hists).savefig(FIGURE_DIR / "latency_cdf.png", dpi=110)
    lag = [e for e in events if e["event"] == "loop_lag"]
    plots.loop_lag(
        [e["ts_local"] for e in lag],
        [e["max_ms"] for e in lag],
        [e["p99_ms"] for e in lag],
    ).savefig(FIGURE_DIR / "loop_lag.png", dpi=110)

    markdown = build_markdown(period, start_us, end_us, results, gaps, checks, events)
    (REPORT_DIR / "data_quality.md").write_text(markdown, encoding="utf-8")
    print(f"Wrote {REPORT_DIR / 'data_quality.md'} and 3 figures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
