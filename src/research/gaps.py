"""Data gaps: the hand-kept known-gaps list, plus seams found in the data.

A seam is where one connection ends and the next begins: the last row of
(run_id, conn_id) k and the first row of k+1 for a stream on that connection.
A run change (new run_id) is a process restart. The data-quality report and
the grid's gap mask both use the union of known gaps and seams.
"""

import itertools
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa

from research.data import REPO_DIR
from research.grid import US_PER_S

KNOWN_GAPS = REPO_DIR / "config" / "known_gaps.toml"
# One stream per connection whose rows mark when that connection was live.
# markPrice@1s ticks every second, so it marks the /market connection well.
CONNECTION_STREAMS = {
    "spot": ("binance_spot", "bookTicker"),
    "um_public": ("binance_um", "bookTicker"),
    "um_market": ("binance_um", "markPrice"),
}
# Why a grid point was dropped: its feature window, label window, or both
# touch a gap; or (4) a row delivered late sits in its windows. 0 means kept.
DROP_REASONS = {0: "", 1: "feature", 2: "label", 3: "both", 4: "late delivery"}
LATE_CODE = 4


@dataclass(frozen=True)
class Gap:
    """A time span with missing or unusable data, in int64 µs UTC."""

    start_us: int
    end_us: int
    kind: str  # "known", "seam" or "run_change"
    detail: str


@dataclass(frozen=True)
class Segment:
    """First and last ts_local of one (run_id, conn_id) in one stream."""

    run_id: int
    conn_id: int
    first_us: int
    last_us: int


def load_known_gaps(path: Path = KNOWN_GAPS) -> list[Gap]:
    """Read config/known_gaps.toml."""
    with open(path, "rb") as f:
        entries = tomllib.load(f)["gaps"]
    return [
        Gap(e["start_us"], e["end_us"], "known", " ".join(e["reason"].split()))
        for e in entries
    ]


def hour_segments(rows: pa.Table) -> list[Segment]:
    """Return one Segment per (run_id, conn_id) in one hour of one stream."""
    grouped = rows.group_by(["run_id", "conn_id"]).aggregate(
        [("ts_local", "min"), ("ts_local", "max")]
    )
    return [
        Segment(g["run_id"], g["conn_id"], g["ts_local_min"], g["ts_local_max"])
        for g in grouped.to_pylist()
    ]


def merge_segments(segments: list[Segment]) -> list[Segment]:
    """Combine per-hour segments of the same (run_id, conn_id), sorted by time."""
    merged: dict[tuple[int, int], Segment] = {}
    for seg in segments:
        key = (seg.run_id, seg.conn_id)
        if key in merged:
            old = merged[key]
            seg = Segment(
                seg.run_id,
                seg.conn_id,
                min(old.first_us, seg.first_us),
                max(old.last_us, seg.last_us),
            )
        merged[key] = seg
    return sorted(merged.values(), key=lambda s: s.first_us)


def seams(segments: list[Segment], connection: str) -> list[Gap]:
    """Return the gap between each pair of consecutive connections."""
    gaps = []
    for prev, cur in itertools.pairwise(segments):
        kind = "run_change" if cur.run_id != prev.run_id else "seam"
        detail = f"{connection}: run {prev.run_id} conn {prev.conn_id} -> "
        detail += f"run {cur.run_id} conn {cur.conn_id}"
        gaps.append(Gap(prev.last_us, cur.first_us, kind, detail))
    return gaps


def overlaps(a: Gap, b: Gap) -> bool:
    """Return True if two closed intervals share any instant."""
    return a.start_us <= b.end_us and b.start_us <= a.end_us


def union_us(gaps: list[Gap], start_us: int, end_us: int) -> int:
    """Return how many µs of [start_us, end_us) are inside any gap."""
    spans = sorted(
        (max(g.start_us, start_us), min(g.end_us, end_us))
        for g in gaps
        if g.end_us > start_us and g.start_us < end_us
    )
    total = 0
    cur_start, cur_end = None, None
    for s, e in spans:
        if cur_end is None or s > cur_end:
            if cur_end is not None:
                total += cur_end - cur_start
            cur_start, cur_end = s, e
        else:
            cur_end = max(cur_end, e)
    if cur_end is not None:
        total += cur_end - cur_start
    return total


def in_gaps(ts_us: np.ndarray, gaps: list[Gap]) -> np.ndarray:
    """Return a bool array: True where a timestamp lies inside any gap."""
    inside = np.zeros(len(ts_us), dtype=bool)
    for gap in gaps:
        inside |= (ts_us >= gap.start_us) & (ts_us <= gap.end_us)
    return inside


def gap_hits(
    grid_ts: np.ndarray, gap: Gap, feature_window_s: int, label_window_s: int
) -> tuple[np.ndarray, np.ndarray]:
    """Return (feature, label): where [t-W, t] or [t, t+H] touches the gap.

    Both are closed intervals, as is the gap [last row before, first row
    after]: touching the edge counts, so a point is never kept on a tie.
    """
    feature = (grid_ts >= gap.start_us) & (
        grid_ts - feature_window_s * US_PER_S <= gap.end_us
    )
    label = (grid_ts <= gap.end_us) & (
        grid_ts + label_window_s * US_PER_S >= gap.start_us
    )
    return feature, label


def mask_grid(
    grid_ts: np.ndarray, gaps: list[Gap], feature_window_s: int, label_window_s: int
) -> np.ndarray:
    """Return a drop code per grid point (see DROP_REASONS; 0 = keep)."""
    feature = np.zeros(len(grid_ts), dtype=bool)
    label = np.zeros(len(grid_ts), dtype=bool)
    for gap in gaps:
        f, lab = gap_hits(grid_ts, gap, feature_window_s, label_window_s)
        feature |= f
        label |= lab
    return feature.astype(np.int8) + 2 * label.astype(np.int8)


def drop_late(drop: np.ndarray, late: np.ndarray) -> np.ndarray:
    """Return drop codes with late-flagged kept points dropped as late delivery.

    A late row was stamped when it reached us, so its features are stale.
    Shifting it back to exchange time would use data before we had it, so
    the point is dropped instead. Points already dropped for a gap keep
    their gap reason.
    """
    return np.where((drop == 0) & late, LATE_CODE, drop).astype(np.int8)


def cross_check(known: list[Gap], found: list[Gap], start_us: int) -> list[str]:
    """Match known gaps against run changes and seams found in the data.

    Returns one line per known gap (what it matches) and one per run change
    that no known gap covers. Mismatches are reported, never fixed silently.
    """
    lines = []
    for gap in known:
        when = us_label(gap.start_us)
        if gap.start_us < start_us:
            # The restart that ends where continuous capture begins.
            lines.append(f"known gap at {when}: ends at the continuous-capture start")
            continue
        matches = sorted({f.kind for f in found if overlaps(gap, f)})
        what = " + ".join(matches) if matches else "nothing in the data (in-run)"
        lines.append(f"known gap at {when}: matches {what}")
    for f in found:
        if f.kind == "run_change" and not any(overlaps(f, g) for g in known):
            lines.append(f"UNLISTED restart at {us_label(f.start_us)}: {f.detail}")
    return lines


def us_label(ts_us: int) -> str:
    """Format µs UTC as 'DD Mon HH:MM:SS UTC'."""
    return datetime.fromtimestamp(ts_us / 1e6, tz=UTC).strftime("%d %b %H:%M:%S UTC")
