import json

from collector.events import EventLog


def test_events_are_json_lines(tmp_path):
    path = tmp_path / "events.jsonl"
    events = EventLog(path, run_id=42)
    events.write("connect", connection="spot", conn_id=1)
    events.write("disconnect", connection="spot", conn_id=1, reason="closed")
    events.close()

    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert [r["event"] for r in records] == ["connect", "disconnect"]
    assert records[1]["reason"] == "closed"
    assert all(r["run_id"] == 42 and r["ts_local"] > 0 for r in records)
