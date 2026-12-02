"""Data-quality rules. Pure functions on arrays; the script does the I/O.

The report is built one hour at a time, so every rule either works on one
hour's rows or keeps a small running total across hours.
"""

import numpy as np

# Latency histogram: 0.1 ms bins up to 5 s, plus one bin for negative values
# and one for anything above 5 s. Hours add up by summing histograms.
LATENCY_BIN_MS = 0.1
LATENCY_MAX_MS = 5000.0
N_LATENCY_BINS = int(LATENCY_MAX_MS / LATENCY_BIN_MS)


def new_latency_hist() -> np.ndarray:
    """Return an empty histogram: [negative, bin 0 .. bin n-1, overflow]."""
    return np.zeros(N_LATENCY_BINS + 2, dtype=np.int64)


def add_latency(hist: np.ndarray, latency_ms: np.ndarray) -> np.ndarray:
    """Return a new histogram with these latencies added."""
    index = np.floor(latency_ms / LATENCY_BIN_MS).astype(np.int64) + 1
    index = np.clip(index, 0, N_LATENCY_BINS + 1)  # <0 -> 0, >= max -> overflow
    return hist + np.bincount(index, minlength=len(hist))


def latency_percentile(hist: np.ndarray, q: float) -> float:
    """Return the q-th percentile (0-100) in ms, to bin resolution (upper edge)."""
    cumulative = np.cumsum(hist)
    rank = q / 100 * cumulative[-1]
    index = int(np.searchsorted(cumulative, rank))
    if index == 0:
        return float("-inf")  # negative latency: clock or stamp problem
    if index == len(hist) - 1:
        return float("inf")  # above LATENCY_MAX_MS
    return round(index * LATENCY_BIN_MS, 1)  # bin edge, at bin resolution


def spread_counts(bid: np.ndarray, ask: np.ndarray) -> tuple[int, int]:
    """Return (crossed, zero_spread) counts for best bid/ask rows.

    crossed means bid >= ask, so it includes the zero-spread rows;
    zero_spread means bid == ask exactly.
    """
    crossed = int(np.count_nonzero(bid >= ask))
    zero = int(np.count_nonzero(bid == ask))
    return crossed, zero


def same_values(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Compare rows of two 2D float arrays; NaN equals NaN (missing fields)."""
    equal = (a == b) | (np.isnan(a) & np.isnan(b))
    return np.all(equal, axis=1)


def duplicate_counts(
    ids: np.ndarray, content: np.ndarray, n_carry: int
) -> tuple[int, int]:
    """Count rows whose ID was already seen: (same content, changed content).

    ids is (n, k) int64 (k columns form the ID, e.g. depth (U, u)); content is
    (n, m) float64 with the fields that should match for a true repeat. The
    first n_carry rows are the previous hour's, kept so a repeat across the
    hour edge is caught; only repeats among the later rows are counted.
    """
    if len(ids) < 2:
        return 0, 0
    # lexsort sorts by the last key first and is stable: equal IDs keep their
    # arrival order, so in each pair the earlier row comes first.
    order = np.lexsort(ids.T[::-1])
    sorted_ids = ids[order]
    repeat = np.all(sorted_ids[1:] == sorted_ids[:-1], axis=1)
    later = order[1:][repeat]
    earlier = order[:-1][repeat]
    counted = later >= n_carry
    same = same_values(content[later[counted]], content[earlier[counted]])
    return int(np.count_nonzero(same)), int(np.count_nonzero(~same))


def late_episodes(
    ts_us: np.ndarray, latency_ms: np.ndarray, threshold_ms: float, merge_s: float
) -> list[tuple[int, int, int, float]]:
    """Group rows later than threshold_ms into episodes.

    Late rows closer than merge_s to each other form one episode. Returns
    (first_ts_us, last_ts_us, n_rows, max_latency_ms) per episode.
    """
    late = latency_ms > threshold_ms
    if not late.any():
        return []
    ts, lat = ts_us[late], latency_ms[late]
    breaks = np.flatnonzero(np.diff(ts) > merge_s * 1e6) + 1
    episodes = []
    for chunk_ts, chunk_lat in zip(
        np.split(ts, breaks), np.split(lat, breaks), strict=True
    ):
        episodes.append(
            (int(chunk_ts[0]), int(chunk_ts[-1]), len(chunk_ts), float(chunk_lat.max()))
        )
    return episodes


def merge_episodes(
    episodes: list[tuple[int, int, int, float]], merge_s: float
) -> list[tuple[int, int, int, float]]:
    """Join episodes from neighbouring hours that are closer than merge_s."""
    merged = []
    for ep in sorted(episodes):
        if merged and ep[0] - merged[-1][1] <= merge_s * 1e6:
            first, last, n, top = merged[-1]
            merged[-1] = (first, max(last, ep[1]), n + ep[2], max(top, ep[3]))
        else:
            merged.append(ep)
    return merged


def lag_summary(values_ms: list[float]) -> dict:
    """Return median, p99 and max of a list of lag values in ms."""
    if not values_ms:
        return {"n": 0, "p50_ms": None, "p99_ms": None, "max_ms": None}
    values = np.asarray(values_ms, dtype=float)
    return {
        "n": len(values),
        "p50_ms": float(np.percentile(values, 50)),
        "p99_ms": float(np.percentile(values, 99)),
        "max_ms": float(values.max()),
    }


class BookSync:
    """Track whether an offline book rebuild would be in sync (book_valid).

    Feed depth diffs and REST snapshots in ts_local order. The book becomes
    valid when a snapshot is bridged by a buffered diff (Binance's rules:
    spot U <= L+1 <= u; perp U <= L <= u) and stays valid while every diff
    links to the previous one (spot U == prev u + 1; perp pu == prev u).
    A new connection or a broken link makes it invalid until the next
    snapshot bridges again. No price levels are kept: this is sync state only.
    """

    def __init__(self, perp: bool):
        self.perp = perp
        self.connection = None
        self.last_u = None
        self.valid = False
        self.valid_since = None
        self.last_ts = None  # ts_local of the last diff seen
        self.intervals: list[tuple[int, int]] = []  # closed valid spans, µs
        self.buffer: list[tuple[int, int]] = []  # (U, u) since sync was lost
        # (connection, lastUpdateId) of a snapshot waiting for a bridging diff.
        # It can arrive before that connection's first diff in our data, so it
        # is kept per connection rather than dropped.
        self.pending_snapshot = None
        self.connections = 0
        self.syncs = 0
        self.chain_breaks = 0

    @property
    def valid_us(self) -> int:
        """Return the total time the book was valid, in µs."""
        return sum(end - start for start, end in self.intervals)

    def _lose_sync(self, ts_us: int) -> None:
        if self.valid:
            self.intervals.append((self.valid_since, ts_us))
        self.valid = False
        self.buffer = []

    def _bridges(self, first_id: int, last_id: int, snapshot_id: int) -> bool:
        target = snapshot_id if self.perp else snapshot_id + 1
        return first_id <= target <= last_id

    def _try_sync(self, ts_us: int) -> None:
        connection, snapshot_id = self.pending_snapshot
        if connection != self.connection:
            return  # waiting for that connection's diffs
        for first_id, last_id in self.buffer:
            if self._bridges(first_id, last_id, snapshot_id):
                self.valid = True
                self.valid_since = ts_us
                self.syncs += 1
                self.buffer = []
                self.pending_snapshot = None
                return
        # The snapshot is older than every buffered diff: it can never bridge.
        target = snapshot_id if self.perp else snapshot_id + 1
        if self.buffer and self.buffer[0][0] > target:
            self.pending_snapshot = None

    def diff(
        self,
        ts_us: int,
        connection: tuple[int, int],
        first_id: int,
        last_id: int,
        prev_last_id: int | None,
    ) -> None:
        """Process one depth diff (U, u, and pu on the perp)."""
        if connection != self.connection:
            # The old connection's book was last known good at its last diff,
            # not at this one: the time in between is a gap.
            self._lose_sync(self.last_ts if self.last_ts is not None else ts_us)
            self.connection = connection
            self.connections += 1
            if self.pending_snapshot and self.pending_snapshot[0] != connection:
                self.pending_snapshot = None  # meant for an older connection
        elif self.last_u is not None:
            if self.perp:
                linked = prev_last_id == self.last_u
            else:
                linked = first_id == self.last_u + 1
            if not linked:
                self.chain_breaks += 1
                self._lose_sync(ts_us)
        self.last_u = last_id
        self.last_ts = ts_us
        if not self.valid:
            self.buffer.append((first_id, last_id))
            if self.pending_snapshot is not None:
                self._try_sync(ts_us)

    def snapshot(self, ts_us: int, connection: tuple[int, int], snapshot_id: int):
        """Process one REST snapshot taken on a connection."""
        if self.valid and connection == self.connection:
            return  # already in sync: a periodic snapshot needs no action
        self.pending_snapshot = (connection, snapshot_id)
        self._try_sync(ts_us)

    def finish(self, end_us: int) -> None:
        """Close the open valid interval at the end of the data."""
        if self.valid:
            self.intervals.append((self.valid_since, end_us))
            self.valid = False
