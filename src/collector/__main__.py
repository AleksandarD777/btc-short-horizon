"""Run the live collector: python -m collector [--config PATH]."""

import argparse
import asyncio
import logging
import signal
import sys
import time
from pathlib import Path

from collector.connection import run_connection
from collector.events import EventLog
from collector.flush import flush_all, periodic_flush
from collector.health import measure_loop_lag, report_health
from collector.settings import DEFAULT_CONFIG_PATH, Settings, load_settings
from collector.snapshot import periodic_snapshots
from collector.state import CollectorState

log = logging.getLogger("collector")


async def run(settings: Settings) -> int:
    """Run all tasks until SIGTERM/SIGINT or a task crashes; return an exit code."""
    run_id = time.time_ns() // 1000  # process start, µs: tells restarts apart
    events = EventLog(settings.data_dir / "events.jsonl", run_id)
    state = CollectorState(settings, run_id, events)
    events.write(
        "start",
        symbol=settings.symbol,
        connections=[c.url(settings.symbol) for c in settings.connections],
    )

    # A signal only sets this event; the shutdown itself happens below, in
    # normal async code, so the final flush can be awaited.
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    tasks = [
        asyncio.create_task(run_connection(c, state)) for c in settings.connections
    ]
    tasks += [
        asyncio.create_task(periodic_flush(state)),
        asyncio.create_task(periodic_snapshots(state)),
        asyncio.create_task(report_health(state)),
        asyncio.create_task(measure_loop_lag(state)),
    ]
    stop_task = asyncio.create_task(stop.wait())

    # These tasks loop forever, so if one returns it crashed (a bug). Stop
    # cleanly and exit non-zero; systemd restarts us.
    done, _ = await asyncio.wait(
        [stop_task, *tasks], return_when=asyncio.FIRST_COMPLETED
    )
    exit_code = 0
    if stop_task not in done:
        crashed = done.pop()
        events.write("task_crashed", error=repr(crashed.exception()))
        exit_code = 1

    events.write("stopping")
    for task in [stop_task, *tasks, *state.background_tasks]:
        task.cancel()
    await asyncio.gather(*tasks, *state.background_tasks, return_exceptions=True)
    await flush_all(state)  # whatever is still buffered goes to disk
    events.write("stop", exit_code=exit_code)
    events.close()
    return exit_code


def main() -> None:
    """Parse arguments, configure logging and run the collector."""
    parser = argparse.ArgumentParser(description="Binance BTCUSDT live collector")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    args = parser.parse_args()

    # stderr goes to the systemd journal; no timestamps, journald adds them.
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    settings = load_settings(args.config)
    sys.exit(asyncio.run(run(settings)))


if __name__ == "__main__":
    main()
