"""Turn decoded Binance payloads into typed rows matching schemas.py.

Pure functions, no I/O. Each parser also lists the payload keys it knows, so
the caller can report any new field Binance adds instead of losing it silently.
"""

US_PER_MS = 1000


def ms_to_us(value: int | None) -> int | None:
    """Convert a Binance millisecond timestamp to microseconds (None stays None)."""
    if value is None:
        return None
    return int(value) * US_PER_MS


def to_float(value: str | None) -> float | None:
    """Convert a Binance decimal string to float (None stays None)."""
    if value is None:
        return None
    return float(value)


def split_levels(levels: list[list[str]]) -> tuple[list[float], list[float]]:
    """Split [[price, qty], ...] into a price list and a qty list, order kept."""
    prices = [float(level[0]) for level in levels]
    qtys = [float(level[1]) for level in levels]
    return prices, qtys


def common_columns(
    payload: dict, ts_local: int, venue: str, run_id: int, conn_id: int
) -> dict:
    """Return the columns every table starts with."""
    return {
        "ts_local": ts_local,
        # .get: spot bookTicker has no 'E', so ts_exchange is null there.
        "ts_exchange": ms_to_us(payload.get("E")),
        "venue": venue,
        "symbol": payload["s"],
        "run_id": run_id,
        "conn_id": conn_id,
    }


BOOK_TICKER_KEYS = {"e", "E", "T", "s", "u", "b", "B", "a", "A", "ps", "st"}


def parse_book_ticker(payload, ts_local, venue, run_id, conn_id) -> dict:
    """Parse a <symbol>@bookTicker payload."""
    row = common_columns(payload, ts_local, venue, run_id, conn_id)
    row["ts_transact"] = ms_to_us(payload.get("T"))
    row["update_id"] = payload["u"]
    row["bid_px"] = float(payload["b"])
    row["bid_qty"] = float(payload["B"])
    row["ask_px"] = float(payload["a"])
    row["ask_qty"] = float(payload["A"])
    row["pair"] = payload.get("ps")
    row["contract_type_code"] = payload.get("st")
    return row


AGG_TRADE_KEYS = {
    "e", "E", "s", "a", "p", "q", "nq", "f", "l", "T", "m", "M", "ps", "st"
}  # fmt: skip


def parse_agg_trade(payload, ts_local, venue, run_id, conn_id) -> dict:
    """Parse a <symbol>@aggTrade payload."""
    row = common_columns(payload, ts_local, venue, run_id, conn_id)
    row["ts_trade"] = ms_to_us(payload["T"])
    row["agg_id"] = payload["a"]
    row["price"] = float(payload["p"])
    row["qty"] = float(payload["q"])
    row["qty_no_rpi"] = to_float(payload.get("nq"))
    row["first_trade_id"] = payload["f"]
    row["last_trade_id"] = payload["l"]
    row["is_buyer_maker"] = payload["m"]
    row["is_best_match"] = payload.get("M")
    row["pair"] = payload.get("ps")
    row["contract_type_code"] = payload.get("st")
    return row


DEPTH_KEYS = {"e", "E", "T", "s", "U", "u", "pu", "b", "a", "ps", "st"}


def parse_depth(payload, ts_local, venue, run_id, conn_id) -> dict:
    """Parse a <symbol>@depth@100ms diff, keeping levels exactly as received."""
    row = common_columns(payload, ts_local, venue, run_id, conn_id)
    row["ts_transact"] = ms_to_us(payload.get("T"))
    row["first_update_id"] = payload["U"]
    row["final_update_id"] = payload["u"]
    row["prev_final_update_id"] = payload.get("pu")  # perp only
    row["bid_px"], row["bid_qty"] = split_levels(payload["b"])
    row["ask_px"], row["ask_qty"] = split_levels(payload["a"])
    row["pair"] = payload.get("ps")
    row["contract_type_code"] = payload.get("st")
    return row


MARK_PRICE_KEYS = {"e", "E", "s", "p", "i", "P", "ap", "r", "T", "st"}


def parse_mark_price(payload, ts_local, venue, run_id, conn_id) -> dict:
    """Parse a <symbol>@markPrice@1s payload."""
    row = common_columns(payload, ts_local, venue, run_id, conn_id)
    row["mark_px"] = float(payload["p"])
    row["index_px"] = to_float(payload.get("i"))
    row["est_settle_px"] = to_float(payload.get("P"))
    row["premium_index_px"] = to_float(payload.get("ap"))
    row["funding_rate"] = to_float(payload.get("r"))
    row["next_funding_ts"] = ms_to_us(payload.get("T"))
    row["contract_type_code"] = payload.get("st")
    return row


FORCE_ORDER_KEYS = {"e", "E", "o"}
FORCE_ORDER_INNER_KEYS = {"s", "S", "o", "f", "q", "p", "ap", "X", "l", "z", "T"}


def parse_force_order(payload, ts_local, venue, run_id, conn_id) -> dict:
    """Parse a <symbol>@forceOrder payload; the order details sit under 'o'."""
    order = payload["o"]
    # The symbol is inside 'o', so build the common columns by hand.
    row = {
        "ts_local": ts_local,
        "ts_exchange": ms_to_us(payload.get("E")),
        "venue": venue,
        "symbol": order["s"],
        "run_id": run_id,
        "conn_id": conn_id,
    }
    row["ts_trade"] = ms_to_us(order.get("T"))
    row["side"] = order.get("S")
    row["order_type"] = order.get("o")
    row["time_in_force"] = order.get("f")
    row["qty"] = to_float(order.get("q"))
    row["price"] = to_float(order.get("p"))
    row["avg_price"] = to_float(order.get("ap"))
    row["status"] = order.get("X")
    row["last_filled_qty"] = to_float(order.get("l"))
    row["filled_qty"] = to_float(order.get("z"))
    return row


# table name -> (parser, known top-level keys)
PARSERS = {
    "bookTicker": (parse_book_ticker, BOOK_TICKER_KEYS),
    "aggTrade": (parse_agg_trade, AGG_TRADE_KEYS),
    "depth": (parse_depth, DEPTH_KEYS),
    "markPrice": (parse_mark_price, MARK_PRICE_KEYS),
    "forceOrder": (parse_force_order, FORCE_ORDER_KEYS),
}


def unknown_keys(table: str, payload: dict) -> set[str]:
    """Return payload keys the parser for this table does not store."""
    _, known = PARSERS[table]
    extra = set(payload) - known
    if table == "forceOrder" and isinstance(payload.get("o"), dict):
        extra |= {f"o.{k}" for k in set(payload["o"]) - FORCE_ORDER_INNER_KEYS}
    return extra


def parse_snapshot(
    body: dict,
    ts_local: int,
    ts_local_request: int,
    venue: str,
    symbol: str,
    run_id: int,
    conn_id: int,
    reason: str,
) -> dict:
    """Parse a REST depth snapshot response (spot has no 'E'/'T')."""
    row = {
        "ts_local": ts_local,
        "ts_exchange": ms_to_us(body.get("E")),
        "venue": venue,
        "symbol": symbol,
        "run_id": run_id,
        "conn_id": conn_id,
        "ts_local_request": ts_local_request,
        "ts_transact": ms_to_us(body.get("T")),
        "last_update_id": body["lastUpdateId"],
        "reason": reason,
    }
    row["bid_px"], row["bid_qty"] = split_levels(body["bids"])
    row["ask_px"], row["ask_qty"] = split_levels(body["asks"])
    return row
