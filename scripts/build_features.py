"""Build the baseline features on the 1 s grid, hour by hour.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/build_features.py

Needs $DATA_DIR/derived/grid_1s.parquet (build_grid.py). Writes
$DATA_DIR/derived/features_1s.parquet, one row per grid point, same order.
With --holdout (final evaluation only) it uses grid_1s_with_holdout.parquet
and writes features_1s_with_holdout.parquet.
"""

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from research.data import US_PER_HOUR, add_holdout_arg, iter_hours, load_period
from research.features import (
    FEATURE_LOOKBACK_S,
    FEATURES,
    VOL_FEATURE_LOOKBACK_S,
    VOL_FEATURES,
    basis_bp,
    log_return_bp,
    ofi_events,
    per_grid_second,
    top_imbalance,
    trailing_mean,
    trailing_sum,
)
from research.grid import mid_asof
from research.settings import check_lookbacks, feature_window_s, load_research_config

BOOK_COLUMNS = ["bid_px", "bid_qty", "ask_px", "ask_qty"]


def book_features(data_dir: Path, venue: str, grid_ts: np.ndarray, holdout: bool):
    """Return as-of mid and imbalance, and OFI per grid second, for one venue."""
    n = len(grid_ts)
    grid0 = int(grid_ts[0])
    mid = np.full(n, np.nan)
    imbalance = np.full(n, np.nan)
    ofi = np.zeros(n)
    carry_ts, carry_book = np.empty(0, dtype=np.int64), np.empty((0, 4))
    for hour, rows in iter_hours(
        data_dir,
        venue,
        "bookTicker",
        grid0 - US_PER_HOUR,
        int(grid_ts[-1]) + 1,
        BOOK_COLUMNS,
        holdout=holdout,
    ):
        if rows.num_rows == 0:
            continue
        book = np.column_stack([rows[c].to_numpy() for c in BOOK_COLUMNS])
        ts = rows["ts_local"].to_numpy()
        # The previous hour's last quote is the "before" of this hour's first
        # OFI event, and answers the as-of for grid points before it.
        prev = carry_book[-1] if len(carry_book) else None
        ofi += per_grid_second(ts, ofi_events(book, prev), grid0, n)
        all_ts = np.concatenate([carry_ts, ts])
        all_book = np.vstack([carry_book, book])
        lo, hi = np.searchsorted(grid_ts, [hour, hour + US_PER_HOUR])
        part = grid_ts[lo:hi]
        mid[lo:hi] = mid_asof(all_ts, (all_book[:, 0] + all_book[:, 2]) / 2, part)
        imbalance[lo:hi] = mid_asof(
            all_ts, top_imbalance(all_book[:, 1], all_book[:, 3]), part
        )
        carry_ts, carry_book = ts[-1:], book[-1:]
    print(f"  {venue} bookTicker done", flush=True)
    return mid, imbalance, ofi


def trade_flow(data_dir: Path, venue: str, grid_ts: np.ndarray, holdout: bool):
    """Return taker buy minus sell volume, and trade count, per grid second."""
    n = len(grid_ts)
    flow = np.zeros(n)
    count = np.zeros(n)
    for _, rows in iter_hours(
        data_dir,
        venue,
        "aggTrade",
        int(grid_ts[0]) - US_PER_HOUR,
        int(grid_ts[-1]) + 1,
        ["qty", "is_buyer_maker"],
        holdout=holdout,
    ):
        # The buyer is the taker when the buyer is not the maker.
        sign = np.where(rows["is_buyer_maker"].to_numpy(), -1.0, 1.0)
        signed = rows["qty"].to_numpy() * sign
        ts = rows["ts_local"].to_numpy()
        flow += per_grid_second(ts, signed, int(grid_ts[0]), n)
        count += per_grid_second(ts, np.ones(len(ts)), int(grid_ts[0]), n)
    print(f"  {venue} aggTrade done", flush=True)
    return flow, count


def main() -> int:
    """Build the features; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_holdout_arg(parser)
    args = parser.parse_args()
    suffix = "_with_holdout" if args.holdout else ""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    # A feature looking back further than the mask window would read across
    # gaps the mask did not drop: refuse to build.
    check_lookbacks(
        FEATURE_LOOKBACK_S | VOL_FEATURE_LOOKBACK_S, feature_window_s(config)
    )

    grid = pq.read_table(
        data_dir / "derived" / f"grid_1s{suffix}.parquet", columns=["t", "mid"]
    )
    grid_ts = grid["t"].to_numpy()
    if not args.holdout and grid_ts.max() >= load_period().cutoff_us:
        raise SystemExit("grid_1s.parquet reaches the holdout cutoff; rebuild it")
    spot_mid = grid["mid"].to_numpy()

    h = args.holdout
    _, spot_imb, spot_ofi = book_features(data_dir, "binance_spot", grid_ts, h)
    perp_mid, perp_imb, perp_ofi = book_features(data_dir, "binance_um", grid_ts, h)
    spot_flow, spot_trades = trade_flow(data_dir, "binance_spot", grid_ts, h)
    perp_flow, _ = trade_flow(data_dir, "binance_um", grid_ts, h)

    columns = {
        "t": grid_ts,
        "spot_imbalance": spot_imb,
        "perp_imbalance": perp_imb,
        "spot_ofi_1s": trailing_sum(spot_ofi, 1),
        "spot_ofi_5s": trailing_sum(spot_ofi, 5),
        "perp_ofi_1s": trailing_sum(perp_ofi, 1),
        "perp_ofi_5s": trailing_sum(perp_ofi, 5),
        "spot_trade_imb_1s": trailing_sum(spot_flow, 1),
        "spot_trade_imb_5s": trailing_sum(spot_flow, 5),
        "perp_trade_imb_1s": trailing_sum(perp_flow, 1),
        "perp_trade_imb_5s": trailing_sum(perp_flow, 5),
        "spot_ret_1s": log_return_bp(spot_mid, 0, 1),
        "spot_ret_1_5s": log_return_bp(spot_mid, 1, 5),
        "perp_ret_1s": log_return_bp(perp_mid, 0, 1),
        "basis_bp": basis_bp(perp_mid, spot_mid),
        "abs_ret_60s": trailing_mean(np.abs(log_return_bp(spot_mid, 0, 1)), 60),
        "trade_rate_60s": trailing_sum(spot_trades, 60) / 60,
    }
    assert list(columns)[1:] == FEATURES + VOL_FEATURES, (
        "feature list and columns differ"
    )
    out = data_dir / "derived" / f"features_1s{suffix}.parquet"
    pq.write_table(pa.table(columns), out, compression="zstd")
    for name in FEATURES + VOL_FEATURES:
        values = columns[name]
        print(
            f"  {name:18s} NaN {np.isnan(values).mean():.3%}  "
            f"mean {np.nanmean(values):+.4f}  std {np.nanstd(values):.4f}"
        )
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
