import json

import notify
from notify import check, describe_issue, read_new_events


def write_events(path, events, tail=""):
    path.write_text("".join(json.dumps(e) + "\n" for e in events) + tail)


def test_first_run_skips_history(tmp_path):
    path = tmp_path / "events.jsonl"
    write_events(path, [{"event": "start"}])
    events, offset = read_new_events(path, None)
    assert events == []
    assert offset == path.stat().st_size


def test_reads_only_complete_new_lines(tmp_path):
    path = tmp_path / "events.jsonl"
    write_events(path, [{"event": "a"}])
    old_size = path.stat().st_size
    write_events(path, [{"event": "a"}, {"event": "b"}], tail='{"event": "c"')
    events, offset = read_new_events(path, old_size)
    assert [e["event"] for e in events] == ["b"]  # half-written "c" waits
    assert offset == path.stat().st_size - len('{"event": "c"')


def test_describe_issue_filters_routine_events():
    shutdown = {
        "event": "disconnect",
        "connection": "spot",
        "conn_id": 1,
        "reason": "shutdown",
    }
    dropped = dict(shutdown, reason="ConnectionClosedError()")
    assert describe_issue(shutdown) is None
    assert describe_issue({"event": "counts"}) is None
    assert describe_issue({"event": "stream_silent", "stream": "x"}) is None
    assert "spot disconnected" in describe_issue(dropped)
    assert describe_issue({"event": "flush_failed", "error": "E"}).startswith(
        "flush_failed"
    )


def test_stale_stream_pushed_once_then_recovered(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(
        notify, "send", lambda topic, title, msg, prio, tags: sent.append(msg)
    )
    write_events(tmp_path / "events.jsonl", [])
    stale = ["binance_spot/depth: newest file 9.0 min old"]
    monkeypatch.setattr(notify, "stale_streams", lambda ages, max_age_s: stale)

    check(tmp_path, "topic", now_s=0)
    check(tmp_path, "topic", now_s=60)  # still stale: no second push
    stale.clear()
    check(tmp_path, "topic", now_s=120)

    assert len(sent) == 2
    assert sent[0].startswith("STALE binance_spot/depth")
    assert sent[1] == "recovered: binance_spot/depth"
