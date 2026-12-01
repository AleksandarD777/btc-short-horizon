"""Arrow schemas: one table per stream type, shared by spot and perp.

Columns that only one venue sends are nullable. All timestamps are int64
microseconds UTC. Prices and quantities are float64: Binance sends decimal
strings with at most 8 decimals and well under 15 significant digits, which
float64 round-trips exactly.
"""

import pyarrow as pa

# Columns every table starts with.
COMMON_FIELDS = [
    pa.field("ts_local", pa.int64(), nullable=False),  # our receive time
    pa.field("ts_exchange", pa.int64()),  # exchange event time 'E'; null if absent
    pa.field("venue", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("run_id", pa.int64(), nullable=False),  # process start, µs
    pa.field("conn_id", pa.int32(), nullable=False),  # connection number in run
]

# Perp-only metadata added after the USD-M / COIN-M merge.
PERP_META_FIELDS = [
    pa.field("pair", pa.string()),  # 'ps'
    pa.field("contract_type_code", pa.int32()),  # 'st': 1 = USD-M
]

LEVEL_LIST = pa.list_(pa.float64())
LEVEL_FIELDS = [
    pa.field("bid_px", LEVEL_LIST),
    pa.field("bid_qty", LEVEL_LIST),
    pa.field("ask_px", LEVEL_LIST),
    pa.field("ask_qty", LEVEL_LIST),
]

BOOK_TICKER = pa.schema(
    COMMON_FIELDS
    + [
        pa.field("ts_transact", pa.int64()),  # 'T', perp only
        pa.field("update_id", pa.int64()),
        pa.field("bid_px", pa.float64()),
        pa.field("bid_qty", pa.float64()),
        pa.field("ask_px", pa.float64()),
        pa.field("ask_qty", pa.float64()),
    ]
    + PERP_META_FIELDS
)

AGG_TRADE = pa.schema(
    COMMON_FIELDS
    + [
        pa.field("ts_trade", pa.int64()),  # 'T'
        pa.field("agg_id", pa.int64()),
        pa.field("price", pa.float64()),
        pa.field("qty", pa.float64()),
        pa.field("qty_no_rpi", pa.float64()),  # 'nq', perp only
        pa.field("first_trade_id", pa.int64()),
        pa.field("last_trade_id", pa.int64()),
        pa.field("is_buyer_maker", pa.bool_()),
        pa.field("is_best_match", pa.bool_()),  # 'M', spot only, docs say ignore
    ]
    + PERP_META_FIELDS
)

DEPTH = pa.schema(
    COMMON_FIELDS
    + [
        pa.field("ts_transact", pa.int64()),  # 'T', perp only
        pa.field("first_update_id", pa.int64()),  # 'U'
        pa.field("final_update_id", pa.int64()),  # 'u'
        pa.field("prev_final_update_id", pa.int64()),  # 'pu', perp only
    ]
    + LEVEL_FIELDS
    + PERP_META_FIELDS
)

MARK_PRICE = pa.schema(
    COMMON_FIELDS
    + [
        pa.field("mark_px", pa.float64()),  # 'p'
        pa.field("index_px", pa.float64()),  # 'i'
        pa.field("est_settle_px", pa.float64()),  # 'P'
        pa.field("premium_index_px", pa.float64()),  # 'ap'
        pa.field("funding_rate", pa.float64()),  # 'r'
        pa.field("next_funding_ts", pa.int64()),  # 'T'
        pa.field("contract_type_code", pa.int32()),  # 'st'
    ]
)

FORCE_ORDER = pa.schema(
    COMMON_FIELDS
    + [
        pa.field("ts_trade", pa.int64()),  # o.T
        pa.field("side", pa.string()),  # o.S
        pa.field("order_type", pa.string()),  # o.o
        pa.field("time_in_force", pa.string()),  # o.f
        pa.field("qty", pa.float64()),  # o.q
        pa.field("price", pa.float64()),  # o.p
        pa.field("avg_price", pa.float64()),  # o.ap
        pa.field("status", pa.string()),  # o.X
        pa.field("last_filled_qty", pa.float64()),  # o.l
        pa.field("filled_qty", pa.float64()),  # o.z
    ]
)

DEPTH_SNAPSHOT = pa.schema(
    COMMON_FIELDS
    + [
        pa.field("ts_local_request", pa.int64(), nullable=False),  # when we asked
        pa.field("ts_transact", pa.int64()),  # 'T', perp only
        pa.field("last_update_id", pa.int64(), nullable=False),
        pa.field("reason", pa.string(), nullable=False),  # 'connect' or 'periodic'
    ]
    + LEVEL_FIELDS
)

SCHEMAS = {
    "bookTicker": BOOK_TICKER,
    "aggTrade": AGG_TRADE,
    "depth": DEPTH,
    "markPrice": MARK_PRICE,
    "forceOrder": FORCE_ORDER,
    "depth_snapshot": DEPTH_SNAPSHOT,
}
