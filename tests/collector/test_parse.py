"""Parser tests on payloads captured live from Binance on 2026-12-01."""

import pyarrow as pa
import pytest

from collector import parse
from collector.schemas import SCHEMAS

TS_LOCAL = 1_796_153_911_800_123
RUN_ID = 1_796_153_900_000_000

SPOT_BOOK_TICKER = {
    "u": 104080265260,
    "s": "BTCUSDT",
    "b": "60816.71000000",
    "B": "4.53705000",
    "a": "60816.72000000",
    "A": "4.42158000",
}
PERP_BOOK_TICKER = {
    "e": "bookTicker",
    "u": 12299928838702,
    "s": "BTCUSDT",
    "ps": "BTCUSDT",
    "b": "60782.40",
    "B": "1.830",
    "a": "60782.50",
    "A": "5.825",
    "T": 1796153911711,
    "E": 1796153911711,
    "st": 1,
}
SPOT_AGG_TRADE = {
    "e": "aggTrade",
    "E": 1796153912018,
    "s": "BTCUSDT",
    "a": 4138819258,
    "p": "60816.72000000",
    "q": "0.16452000",
    "f": 6938912999,
    "l": 6938912999,
    "T": 1796153912017,
    "m": False,
    "M": True,
}
PERP_DEPTH = {
    "e": "depthUpdate",
    "E": 1796153911775,
    "T": 1796153911773,
    "s": "BTCUSDT",
    "ps": "BTCUSDT",
    "U": 12299928835827,
    "u": 12299928842507,
    "pu": 12299928835769,
    "b": [["1000.00", "14.711"], ["10282.40", "1.900"]],
    "a": [["60782.50", "4.180"], ["60783.90", "0.000"]],
    "st": 1,
}
MARK_PRICE = {
    "e": "markPriceUpdate",
    "E": 1796153912000,
    "s": "BTCUSDT",
    "p": "60783.37733133",
    "ap": "60783.37733133",
    "P": "60793.30349843",
    "i": "60802.07152174",
    "r": "0.00004503",
    "T": 1796169600000,
    "st": 1,
}
# Shape from the docs; no liquidation arrived during the live probe.
FORCE_ORDER = {
    "e": "forceOrder",
    "E": 1568014460893,
    "o": {
        "s": "BTCUSDT",
        "S": "SELL",
        "o": "LIMIT",
        "f": "IOC",
        "q": "0.014",
        "p": "9910",
        "ap": "9910",
        "X": "FILLED",
        "l": "0.014",
        "z": "0.014",
        "T": 1568014460893,
    },
}


def check_matches_schema(table, row):
    """Every row must have exactly the schema's columns and convert cleanly."""
    assert set(row) == set(SCHEMAS[table].names)
    pa.Table.from_pylist([row], schema=SCHEMAS[table])


def test_spot_book_ticker_has_null_exchange_time():
    row = parse.parse_book_ticker(SPOT_BOOK_TICKER, TS_LOCAL, "binance_spot", RUN_ID, 3)
    assert row["ts_exchange"] is None
    assert row["ts_local"] == TS_LOCAL
    assert row["update_id"] == 104080265260
    assert row["bid_px"] == 60816.71 and row["ask_qty"] == 4.42158
    assert row["conn_id"] == 3
    check_matches_schema("bookTicker", row)


def test_perp_book_ticker_converts_ms_to_us():
    row = parse.parse_book_ticker(PERP_BOOK_TICKER, TS_LOCAL, "binance_um", RUN_ID, 1)
    assert row["ts_exchange"] == 1796153911711 * 1000
    assert row["ts_transact"] == 1796153911711 * 1000
    assert row["contract_type_code"] == 1
    check_matches_schema("bookTicker", row)


def test_agg_trade():
    row = parse.parse_agg_trade(SPOT_AGG_TRADE, TS_LOCAL, "binance_spot", RUN_ID, 1)
    assert row["ts_trade"] == 1796153912017 * 1000
    assert row["is_buyer_maker"] is False
    assert row["qty_no_rpi"] is None
    check_matches_schema("aggTrade", row)


def test_depth_keeps_levels_in_order_including_zero_qty():
    row = parse.parse_depth(PERP_DEPTH, TS_LOCAL, "binance_um", RUN_ID, 1)
    assert row["first_update_id"] == 12299928835827
    assert row["prev_final_update_id"] == 12299928835769
    assert row["bid_px"] == [1000.0, 10282.4]
    assert row["ask_qty"] == [4.18, 0.0]  # zero qty = level removal, kept as sent
    check_matches_schema("depth", row)


def test_mark_price():
    row = parse.parse_mark_price(MARK_PRICE, TS_LOCAL, "binance_um", RUN_ID, 1)
    assert row["funding_rate"] == pytest.approx(0.00004503)
    assert row["next_funding_ts"] == 1796169600000 * 1000
    check_matches_schema("markPrice", row)


def test_force_order_reads_nested_object():
    row = parse.parse_force_order(FORCE_ORDER, TS_LOCAL, "binance_um", RUN_ID, 1)
    assert row["symbol"] == "BTCUSDT"
    assert row["side"] == "SELL"
    assert row["filled_qty"] == 0.014
    check_matches_schema("forceOrder", row)


def test_snapshot():
    body = {
        "lastUpdateId": 104080282248,
        "bids": [["60792.92000000", "6.15133000"]],
        "asks": [["60792.93000000", "0.72825000"]],
    }
    row = parse.parse_snapshot(
        body,
        TS_LOCAL,
        TS_LOCAL - 50_000,
        "binance_spot",
        "BTCUSDT",
        RUN_ID,
        1,
        "connect",
    )
    assert row["ts_exchange"] is None
    assert row["last_update_id"] == 104080282248
    check_matches_schema("depth_snapshot", row)


def test_unknown_keys_are_reported():
    payload = dict(PERP_BOOK_TICKER, zz="new")
    assert parse.unknown_keys("bookTicker", payload) == {"zz"}
    assert parse.unknown_keys("bookTicker", PERP_BOOK_TICKER) == set()
    nested = {**FORCE_ORDER, "o": {**FORCE_ORDER["o"], "new": 1}}
    assert parse.unknown_keys("forceOrder", nested) == {"o.new"}
