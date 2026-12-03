"""Build the two derived series the exploration needs besides the 1 s grid.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/build_series.py

Needs $DATA_DIR/derived/grid_1s.parquet (build_grid.py); covers the same
period. Reads raw data one hour at a time and writes:
- derived/activity_1s.parquet: spot trades, volume (BTC) and signed volume
  per second of exchange trade time T, for the boundary event study;
- derived/mids_100ms.parquet: spot and perp as-of mids every 100 ms on the
  receive clock, for the spot-perp lead-lag.
After this step every research script reads derived data only, so the
committed sample reproduces the reports without the raw files.
"""

import os
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from research.data import US_PER_HOUR, iter_hours, load_period
from research.explore import per_second
from research.grid import US_PER_S, mid_asof

STEP_US = 100_000  # 100 ms steps for the lead-lag


def mid_on_steps(data_dir, venue, steps_us, start_us, end_us) -> np.ndarray:
    """Return the as-of mid of one venue's bookTicker on a fine time grid."""
    out = np.full(len(steps_us), np.nan)
    carry_ts, carry_mid = np.empty(0, dtype=np.int64), np.empty(0)
    for hour, rows in iter_hours(
        data_dir, venue, "bookTicker", start_us, end_us, ["bid_px", "ask_px"]
    ):
        ts = np.concatenate([carry_ts, rows["ts_local"].to_numpy()])
        mid = (rows["bid_px"].to_numpy() + rows["ask_px"].to_numpy()) / 2
        mid = np.concatenate([carry_mid, mid])
        lo, hi = np.searchsorted(steps_us, [hour, hour + US_PER_HOUR])
        out[lo:hi] = mid_asof(ts, mid, steps_us[lo:hi])
        carry_ts, carry_mid = ts[-1:], mid[-1:]
    return out


def activity(data_dir: Path, first_s: int, n_s: int) -> dict[str, np.ndarray]:
    """Return spot trades/s, volume and signed flow per second of trade time T."""
    # Running totals, like build_features: one full-length array per measure,
    # not one per hour, so memory stays flat however long the period is.
    sums = {name: np.zeros(n_s) for name in ["trades", "volume", "signed"]}
    start_us, end_us = first_s * US_PER_S, (first_s + n_s) * US_PER_S
    # T is ~0.1 s before ts_local, so read one hour more on each side.
    for _, rows in iter_hours(
        data_dir,
        "binance_spot",
        "aggTrade",
        start_us - US_PER_HOUR,
        end_us + US_PER_HOUR,
        ["ts_trade", "qty", "is_buyer_maker"],
    ):
        t = rows["ts_trade"].to_numpy()
        qty = rows["qty"].to_numpy()
        # The buyer is the taker when the buyer is not the maker.
        sign = np.where(rows["is_buyer_maker"].to_numpy(), -1.0, 1.0)
        sums["trades"] += per_second(t, None, first_s, n_s)
        sums["volume"] += per_second(t, qty, first_s, n_s)
        sums["signed"] += per_second(t, qty * sign, first_s, n_s)
    return sums


def main() -> int:
    """Build both series; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    grid_ts = pq.read_table(data_dir / "derived" / "grid_1s.parquet", columns=["t"])
    grid_ts = grid_ts["t"].to_numpy()
    if grid_ts.max() >= load_period().cutoff_us:
        raise SystemExit("grid_1s.parquet reaches the holdout cutoff; rebuild it")
    first, last = int(grid_ts[0]), int(grid_ts[-1])

    first_s = first // US_PER_S
    series = activity(data_dir, first_s, len(grid_ts))
    columns = {"t_s": np.arange(first_s, first_s + len(grid_ts), dtype=np.int64)}
    pq.write_table(
        pa.table(columns | series),
        data_dir / "derived" / "activity_1s.parquet",
        compression="zstd",
    )
    print("  activity_1s done", flush=True)

    steps = np.arange(first, last + 1, STEP_US, dtype=np.int64)
    mids = {"t": steps}
    for venue, name in [("binance_spot", "spot_mid"), ("binance_um", "perp_mid")]:
        mids[name] = mid_on_steps(data_dir, venue, steps, first, last + 1)
        print(f"  100 ms mids for {venue} done", flush=True)
    pq.write_table(
        pa.table(mids), data_dir / "derived" / "mids_100ms.parquet", compression="zstd"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
