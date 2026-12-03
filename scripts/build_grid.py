"""Build the 1 s grid with m(t), the targets, the gap mask and the late flag.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/build_grid.py

Reads one hour partition at a time. Writes $DATA_DIR/derived/grid_1s.parquet
(outside the repo) and reports/grid_mask.md with the drop counts.
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from research.data import (
    REPO_DIR,
    add_holdout_arg,
    datetime_to_us,
    iter_hours,
    load_period,
)
from research.gaps import (
    CONNECTION_STREAMS,
    DROP_REASONS,
    drop_late,
    gap_hits,
    hour_segments,
    load_known_gaps,
    mask_grid,
    merge_segments,
    seams,
    us_label,
)
from research.grid import grid_times, late_flag, mid_asof, targets
from research.settings import (
    check_lookbacks,
    feature_window_s,
    label_window_s,
    load_research_config,
)

# Leave the newest data alone: the collector may still be writing that hour.
SETTLE_S = 120
# Streams whose latency (ts_local - ts_exchange) sets the late flag; spot
# bookTicker has no exchange time, so spot lateness is seen on aggTrade.
# Perp aggTrade is checked too: the trade-imbalance features use it.
LATE_STREAMS = [
    ("binance_spot", "aggTrade"),
    ("binance_um", "bookTicker"),
    ("binance_um", "aggTrade"),
]


def build_mid(data_dir: Path, start_us: int, end_us: int, holdout: bool):
    """Return (grid_ts, m(t)) and the spot connection segments, hour by hour."""
    grid_parts, mid_parts, segments = [], [], []
    carry_ts = np.empty(0, dtype=np.int64)
    carry_mid = np.empty(0)
    for hour, rows in iter_hours(
        data_dir,
        "binance_spot",
        "bookTicker",
        start_us,
        end_us,
        ["bid_px", "ask_px", "run_id", "conn_id"],
        holdout=holdout,
    ):
        hour_end = min(hour + 3_600_000_000, end_us)
        grid = grid_times(max(hour, start_us), hour_end)
        if rows.num_rows:
            segments += hour_segments(rows)
            mid = (rows["bid_px"].to_numpy() + rows["ask_px"].to_numpy()) / 2
            # The previous hour's last record answers the as-of for the first
            # grid points of this hour, before this hour's first record.
            ts = np.concatenate([carry_ts, rows["ts_local"].to_numpy()])
            mid = np.concatenate([carry_mid, mid])
        else:
            ts, mid = carry_ts, carry_mid
        grid_parts.append(grid)
        mid_parts.append(mid_asof(ts, mid, grid))
        carry_ts, carry_mid = ts[-1:], mid[-1:]
    # Hours with no folder at all yield nothing above; fill them so the grid
    # stays contiguous (those points get NaN or a stale mid, and the mask
    # drops them because a gap covers them).
    grid_ts = grid_times(start_us, end_us)
    m = np.full(len(grid_ts), np.nan)
    if grid_parts:
        got = np.concatenate(grid_parts)
        m[np.searchsorted(grid_ts, got)] = np.concatenate(mid_parts)
    return grid_ts, m, segments


def scan_other(data_dir: Path, start_us: int, end_us: int, holdout: bool, late_ms):
    """Return segments per connection (perp ones) and late-row timestamps."""
    segments = {"um_public": [], "um_market": []}
    late = []
    reads = {
        ("binance_um", "bookTicker"): (
            ["ts_exchange", "run_id", "conn_id"],
            "um_public",
        ),
        ("binance_um", "markPrice"): (["run_id", "conn_id"], "um_market"),
        ("binance_spot", "aggTrade"): (["ts_exchange"], None),
    }
    for (venue, table), (columns, connection) in reads.items():
        for _, rows in iter_hours(
            data_dir, venue, table, start_us, end_us, columns, holdout=holdout
        ):
            if rows.num_rows == 0:
                continue
            if connection:
                segments[connection] += hour_segments(rows)
            if (venue, table) in LATE_STREAMS:
                has_e = rows.filter(pc.is_valid(rows["ts_exchange"]))
                ts = has_e["ts_local"].to_numpy()
                latency_ms = (ts - has_e["ts_exchange"].to_numpy()) / 1000
                late.append(ts[latency_ms > late_ms])
        print(f"  scanned {venue}/{table}", flush=True)
    late_ts = np.sort(np.concatenate(late)) if late else np.empty(0, dtype=np.int64)
    return segments, late_ts


def summary_markdown(grid_ts, drop, late, y, gaps, window_f, window_l) -> str:
    """Return the drop counts as a markdown block."""
    total = len(grid_ts)
    kept = drop == 0
    out = ["## Grid and gap mask\n"]
    out.append(
        f"1 s grid on `ts_local`, {us_label(grid_ts[0])} to {us_label(grid_ts[-1])}: "
        f"**{total:,}** points. A point is dropped if its feature window "
        f"[t − {window_f} s, t] or label window [t, t + {window_l} s] touches a "
        "gap (known gaps plus connection seams on spot, perp-public and "
        "perp-market).\n"
    )
    out.append("| | points | share |")
    out.append("|---|---|---|")
    out.append(f"| kept | {kept.sum():,} | {kept.mean():.3%} |")
    for code, reason in DROP_REASONS.items():
        if code:
            n = int((drop == code).sum())
            what = {
                "both": "both windows",
                "late delivery": "a row > 1 s late in the windows",
            }.get(reason, f"{reason} window only")
            out.append(f"| dropped: {what} | {n:,} | {n / total:.3%} |")
    out.append("")
    out.append(
        "Late delivery: a row of spot aggTrade, perp bookTicker or perp aggTrade "
        "arrived > 1 s after its exchange time inside [t − feature window, "
        "t + label window]. Those features were stale when we had them; "
        "shifting them back to exchange time would be lookahead, so the point "
        "is dropped. Of the kept points:\n"
    )
    for h, values in y.items():
        n_nan = int(np.isnan(values[kept]).sum())
        out.append(f"- y{h} NaN (no mid at t+{h} s: end of data or cutoff): {n_nan}")
    out.append("\nPoints touched, per gap (a point can touch several):\n")
    out.append("| gap start (UTC) | length | type | feature | label |")
    out.append("|---|---|---|---|---|")
    for gap in sorted(gaps, key=lambda g: g.start_us):
        f, lab = gap_hits(grid_ts, gap, window_f, window_l)
        if f.any() or lab.any():
            length = (gap.end_us - gap.start_us) / 1e6
            out.append(
                f"| {us_label(gap.start_us)} | {length:.1f} s | {gap.kind} "
                f"| {f.sum():,} | {lab.sum():,} |"
            )
    return "\n".join(out) + "\n"


def main() -> int:
    """Build the grid; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_holdout_arg(parser)
    parser.add_argument(
        "--end",
        help="build up to this UTC time (ISO, e.g. 2026-12-02T22:21:23Z) "
        "instead of now, to rebuild an earlier grid exactly",
    )
    args = parser.parse_args()
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()

    config = load_research_config()
    window_f = feature_window_s(config)
    window_l = label_window_s(config)
    check_lookbacks(config.get("feature_lookback_s", {}), window_f)

    period = load_period()
    start_us = period.start_us
    end_us = min(int((time.time() - SETTLE_S) * 1e6), period.stop_us)
    if args.end:
        end_us = min(end_us, datetime_to_us(datetime.fromisoformat(args.end)))
    if not args.holdout:
        end_us = min(end_us, period.cutoff_us)

    grid_ts, mid, spot_segments = build_mid(data_dir, start_us, end_us, args.holdout)
    print(f"  built m(t) for {len(grid_ts):,} grid points", flush=True)
    segments, late_ts = scan_other(
        data_dir, start_us, end_us, args.holdout, config["late_ms"]
    )
    segments["spot"] = spot_segments

    gaps = load_known_gaps()
    for connection in CONNECTION_STREAMS:
        gaps += seams(merge_segments(segments[connection]), connection)
    late = late_flag(grid_ts, late_ts, window_f, window_l)
    drop = drop_late(mask_grid(grid_ts, gaps, window_f, window_l), late)
    y = targets(grid_ts, mid, config["horizons_s"])

    columns = {"t": grid_ts, "mid": mid}
    columns |= {f"y{h}": values for h, values in y.items()}
    columns |= {
        "keep": drop == 0,
        "drop_reason": [DROP_REASONS[int(c)] for c in drop],
        "late": late,
    }
    out_dir = data_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    name = "grid_1s_with_holdout.parquet" if args.holdout else "grid_1s.parquet"
    pq.write_table(pa.table(columns), out_dir / name, compression="zstd")

    markdown = summary_markdown(grid_ts, drop, late, y, gaps, window_f, window_l)
    if not args.holdout:
        (REPO_DIR / "reports" / "grid_mask.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    print(f"Wrote {out_dir / name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
