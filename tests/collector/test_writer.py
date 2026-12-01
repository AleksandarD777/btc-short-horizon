import asyncio

import pyarrow as pa
import pyarrow.parquet as pq

from collector import flush
from collector.schemas import SCHEMAS
from collector.writer import US_PER_HOUR, TableBuffer, write_parts


def make_row(ts_local):
    return {
        "ts_local": ts_local,
        "ts_exchange": None,
        "venue": "binance_spot",
        "symbol": "BTCUSDT",
        "run_id": 1,
        "conn_id": 1,
        "ts_transact": None,
        "update_id": 7,
        "bid_px": 100.0,
        "bid_qty": 1.0,
        "ask_px": 100.5,
        "ask_qty": 2.0,
        "pair": None,
        "contract_type_code": None,
    }


def to_table(rows):
    return pa.Table.from_pylist(rows, schema=SCHEMAS["bookTicker"])


# 2026-12-01 19:59:59.9 and 20:00:00.1 UTC: two different hour partitions.
HOUR_20 = 1_796_155_200_000_000
assert HOUR_20 % US_PER_HOUR == 0


def test_rows_straddling_an_hour_go_to_two_partitions(tmp_path):
    rows = [make_row(HOUR_20 - 100_000), make_row(HOUR_20 + 100_000)]
    paths = write_parts(tmp_path, "binance_spot", "bookTicker", to_table(rows))

    dirs = sorted(p.parent.relative_to(tmp_path).as_posix() for p in paths)
    assert dirs == [
        "binance_spot/bookTicker/date=2026-12-01/hour=19",
        "binance_spot/bookTicker/date=2026-12-01/hour=20",
    ]


def test_no_temp_files_left_and_data_round_trips(tmp_path):
    rows = [make_row(HOUR_20 + i) for i in range(3)]
    (path,) = write_parts(tmp_path, "binance_spot", "bookTicker", to_table(rows))

    assert list(tmp_path.rglob("*.tmp")) == []
    table = pq.read_table(path)
    assert table.column("ts_local").to_pylist() == [r["ts_local"] for r in rows]
    assert table.column("ts_exchange").null_count == 3


def test_swap_hands_over_rows_and_starts_empty():
    buffer = TableBuffer("binance_spot", "bookTicker")
    buffer.append(make_row(1))
    taken = buffer.swap()
    buffer.append(make_row(2))
    assert [r["ts_local"] for r in taken] == [1]
    assert [r["ts_local"] for r in buffer.rows] == [2]


def test_rows_to_table_keeps_order_across_slices(monkeypatch):
    monkeypatch.setattr(flush, "CONVERT_CHUNK_ROWS", 2)  # force three slices
    rows = [make_row(HOUR_20 + i) for i in range(5)]
    table = asyncio.run(flush.rows_to_table(rows, SCHEMAS["bookTicker"]))
    assert table.column("ts_local").to_pylist() == [r["ts_local"] for r in rows]


def test_flush_event_reports_loop_lag_and_stops_collecting(tmp_path):
    from types import SimpleNamespace

    class FakeEvents:
        def __init__(self):
            self.records = []

        def write(self, event, **fields):
            self.records.append((event, fields))

    buffer = TableBuffer("binance_spot", "bookTicker")
    buffer.append(make_row(HOUR_20))
    state = SimpleNamespace(
        settings=SimpleNamespace(data_dir=tmp_path),
        buffers={"binance_spot/bookTicker": buffer},
        events=FakeEvents(),
        flush_lag_ms=None,
    )
    asyncio.run(flush.flush_all(state))

    event, fields = state.events.records[-1]
    assert event == "flush"
    assert fields["rows"] == {"binance_spot/bookTicker": 1}
    assert set(fields["loop_lag"]) == {"n", "max_ms", "p99_ms"}
    assert state.flush_lag_ms is None  # probe stops attributing lag to flushes
