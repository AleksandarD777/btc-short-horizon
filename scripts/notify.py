"""Push collector issues and a periodic summary to a phone via ntfy.sh.

    DATA_DIR=~/data/raven uv run python scripts/notify.py check    # cron, every minute
    DATA_DIR=~/data/raven uv run python scripts/notify.py summary  # cron, every 30 min
    DATA_DIR=~/data/raven uv run python scripts/notify.py test

The ntfy topic name is the only credential: anyone who knows it can read and
post. It lives in ~/.config/raven/ntfy_topic (chmod 600), never in the repo.
Messages carry stream names, counts and ages only.
"""

import argparse
import json
import os
import shutil
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from status import (
    BYTES_PER_GB,
    REQUIRED_STREAMS,
    bytes_written_on,
    connection_counts_since,
    depth_chain_on,
    file_ages_s,
    stale_streams,
)

NTFY_URL = "https://ntfy.sh/"
TOPIC_FILE = Path(
    os.environ.get("NTFY_TOPIC_FILE", "~/.config/raven/ntfy_topic")
).expanduser()
STATE_FILE_NAME = "notify_state.json"  # in DATA_DIR, remembers what was sent
REQUEST_TIMEOUT_S = 10.0
MAX_AGE_S = 300  # a required stream with no file newer than this is stale
MAX_ISSUE_LINES = 15  # keep one push readable; the rest is in events.jsonl
# ntfy priorities: 2 = low (listed, no sound), 3 = default, 4 = high (sound).
PRIORITY_LOW = 2
PRIORITY_DEFAULT = 3
PRIORITY_HIGH = 4
# Events that are always worth a push. stream_silent is left out on purpose:
# the collector repeats it every minute, and the stale-file check below
# reports the same thing once, with a "recovered" message when it ends.
FAILURE_EVENTS = [
    "task_crashed",
    "flush_failed",
    "snapshot_failed",
    "parse_error",
    "unknown_stream",
    "unexpected_message",
    "unknown_field",
]


def send(topic: str, title: str, message: str, priority: int, tags: str) -> None:
    """POST one notification to the ntfy topic; raise OSError if it fails."""
    request = urllib.request.Request(
        NTFY_URL + topic,
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": str(priority), "Tags": tags},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_S):
        pass


def load_state(path: Path) -> dict:
    """Return the saved state, or a fresh one on the first run."""
    if not path.exists():
        return {"events_offset": None, "stale": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict) -> None:
    """Write the state atomically, so a crash never leaves half a file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    os.replace(tmp, path)


def read_new_events(events_path: Path, offset: int | None) -> tuple[list[dict], int]:
    """Return events appended since a byte offset, and the new offset."""
    size = events_path.stat().st_size
    if offset is None:
        # First run: start at the end, so old history is not pushed.
        return [], size
    if offset > size:
        offset = 0  # the log was replaced by a new file: read it from the start
    with open(events_path, "rb") as f:
        f.seek(offset)
        data = f.read()
    # The collector may be mid-line; only take complete lines this time.
    complete = data[: data.rfind(b"\n") + 1]
    events = [json.loads(line) for line in complete.splitlines() if line.strip()]
    return events, offset + len(complete)


def describe_issue(event: dict) -> str | None:
    """Return a one-line description if an event is worth a push, else None."""
    kind = event["event"]
    if kind == "disconnect" and event["reason"] != "shutdown":
        return (
            f"{event['connection']} disconnected (conn {event['conn_id']}): "
            f"{event['reason']}"[:200]
        )
    if kind == "start":
        return "collector started (new process)"
    if kind == "stop":
        return f"collector stopped (exit code {event['exit_code']})"
    if kind in FAILURE_EVENTS:
        details = {
            k: v
            for k, v in event.items()
            if k not in ("ts_local", "run_id", "event", "example")
        }
        return f"{kind}: {json.dumps(details)}"[:200]
    return None


def stream_of(problem: str) -> str:
    """Return the stream name at the start of a status.py problem line."""
    return problem.split(":", 1)[0]


def check(data_dir: Path, topic: str, now_s: float) -> None:
    """Push new issue events and stale/recovered streams since the last run."""
    state_path = data_dir / STATE_FILE_NAME
    state = load_state(state_path)

    events, offset = read_new_events(data_dir / "events.jsonl", state["events_offset"])
    issues = [line for line in map(describe_issue, events) if line is not None]

    # Stale streams are pushed once when they go stale and once when they
    # recover, not every minute in between.
    problems = stale_streams(file_ages_s(data_dir, now_s), MAX_AGE_S)
    stale_now = [stream_of(p) for p in problems]
    issues += [f"STALE {p}" for p in problems if stream_of(p) not in state["stale"]]
    recovered = [f"recovered: {s}" for s in state["stale"] if s not in stale_now]

    if issues:
        shown = issues[:MAX_ISSUE_LINES]
        if len(issues) > MAX_ISSUE_LINES:
            shown.append(f"... and {len(issues) - MAX_ISSUE_LINES} more")
        send(
            topic,
            f"raven: {len(issues)} issue(s)",
            "\n".join(shown + recovered),
            PRIORITY_HIGH,
            "warning",
        )
    elif recovered:
        send(
            topic,
            "raven: recovered",
            "\n".join(recovered),
            PRIORITY_DEFAULT,
            "white_check_mark",
        )

    # Saved only after a successful send: if ntfy is down, the next run retries.
    save_state(state_path, {"events_offset": offset, "stale": stale_now})


def last_start_us(events_path: Path) -> int | None:
    """Return ts_local of the newest collector start event, or None."""
    started = None
    with open(events_path, encoding="utf-8") as f:
        for line in f:
            event = json.loads(line)
            if event["event"] == "start":
                started = event["ts_local"]
    return started


def summary_lines(data_dir: Path, now_s: float) -> tuple[list[str], bool]:
    """Return the summary text lines and whether anything needs attention."""
    now = datetime.fromtimestamp(now_s, tz=UTC)
    today = f"{now:%Y-%m-%d}"
    midnight_us = int(
        now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1e6
    )
    events_path = data_dir / "events.jsonl"
    lines = []

    started_us = last_start_us(events_path)
    if started_us is not None:
        up_min = int(now_s - started_us / 1e6) // 60
        started = datetime.fromtimestamp(started_us / 1e6, tz=UTC)
        lines.append(
            f"Up {up_min // 60}h{up_min % 60:02d}m (since {started:%d %b %H:%M} UTC)"
        )

    counts = connection_counts_since(events_path, midnight_us)
    reconnects = sum(counts["reconnects"].values())
    lines.append(f"Today: {counts['process_starts']} starts, {reconnects} reconnects")

    ages = file_ages_s(data_dir, now_s)
    problems = stale_streams(ages, MAX_AGE_S)
    if problems:
        lines += [f"STALE {p}" for p in problems]
    else:
        oldest = max(ages[s] for s in REQUIRED_STREAMS)
        lines.append(
            f"All {len(REQUIRED_STREAMS)} required streams fresh (<= {oldest:.0f} s)"
        )

    breaks = 0
    for venue in ["binance_spot", "binance_um"]:
        chain = depth_chain_on(data_dir, venue, today)
        if chain is not None:
            breaks += chain["breaks"]
    lines.append(f"Depth chain breaks today: {breaks}")

    free_gb = shutil.disk_usage(data_dir).free / BYTES_PER_GB
    written_gb = bytes_written_on(data_dir, today) / BYTES_PER_GB
    lines.append(f"Disk free {free_gb:.0f} GB, written today {written_gb:.2f} GB")

    return lines, bool(problems) or breaks > 0


def main() -> int:
    """Run one notify mode; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=["check", "summary", "test"])
    args = parser.parse_args()

    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    topic = TOPIC_FILE.read_text(encoding="utf-8").strip()
    now_s = time.time()

    if args.mode == "check":
        check(data_dir, topic, now_s)
    elif args.mode == "summary":
        lines, attention = summary_lines(data_dir, now_s)
        if attention:
            send(
                topic,
                "raven: needs attention",
                "\n".join(lines),
                PRIORITY_HIGH,
                "warning",
            )
        else:
            send(
                topic,
                "raven: OK",
                "\n".join(lines),
                PRIORITY_LOW,
                "chart_with_upwards_trend",
            )
    else:
        send(topic, "raven: test", "ntfy delivery works.", PRIORITY_DEFAULT, "bell")
    return 0


if __name__ == "__main__":
    sys.exit(main())
