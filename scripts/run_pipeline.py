"""Run the whole research pipeline with one command.

On the committed sample (reproduces every report in reports/):

    DATA_DIR=sample_data/pre_holdout uv run python scripts/run_pipeline.py --from derived

On the full collected data (what I run; start from the raw Parquet files):

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/run_pipeline.py

On the 10-minute raw sample (shows the raw -> derived steps only; its reports
go to sample_data/raw_10min/reports, not reports/):

    DATA_DIR=sample_data/raw_10min uv run python scripts/run_pipeline.py \\
        --raw-only --start 2026-12-02T07:55:00Z --end 2026-12-02T08:05:00Z

Each step is one script, run in order with the same DATA_DIR; the run stops
at the first step that fails. Never touches the holdout (run_holdout.py does,
once, by hand).
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent

# Raw collector files -> derived 1 s tables (needs the raw Parquet files).
RAW_STEPS = [
    ["quality_report.py"],  # data-quality report straight from the raw files
    ["build_grid.py"],  # 1 s grid, mid, targets, gap and late-delivery mask
    ["build_features.py"],  # baseline and volatility features on the grid
    ["build_series.py"],  # per-second activity and 100 ms mids for exploration
]
# Derived tables -> every research report (needs only DATA_DIR/derived).
DERIVED_STEPS = [
    ["explore.py"],  # targets, lead-lag, boundary event study, feature deciles
    ["select_alpha.py", "--check"],  # fails if the frozen alphas no longer win
    ["run_baseline.py"],  # zero, naive and ridge, walk-forward
    ["run_clock.py"],  # ridge + clock vs ridge, |y5| result, sensitivity
    ["run_costs.py"],  # break-even cost curve
]
WINDOW_STEPS = {"quality_report.py", "build_grid.py"}  # take --start / --end


def steps_to_run(source: str, raw_only: bool, window: list[str]) -> list[list[str]]:
    """Return the command lines of the steps to run, in order."""
    steps = []
    if source == "raw":
        for step in RAW_STEPS:
            extra = window if step[0] in WINDOW_STEPS else []
            steps.append(step + extra)
    if not raw_only:
        steps += DERIVED_STEPS
    return steps


def main() -> int:
    """Run the steps; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--from",
        dest="source",
        choices=["raw", "derived"],
        default="raw",
        help="start from the raw collector files or from DATA_DIR/derived",
    )
    parser.add_argument(
        "--raw-only", action="store_true", help="stop after the raw -> derived steps"
    )
    parser.add_argument("--start", help="limit the raw steps to [start, end), ISO UTC")
    parser.add_argument("--end")
    args = parser.parse_args()
    if args.raw_only and args.source != "raw":
        parser.error("--raw-only needs --from raw")
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()

    env = dict(os.environ)
    if args.raw_only:
        # A partial run must not overwrite the committed reports.
        env["REPORTS_DIR"] = str(data_dir / "reports")
    reports = Path(env.get("REPORTS_DIR", SCRIPTS.parent / "reports"))
    (reports / "figures").mkdir(parents=True, exist_ok=True)

    window = []
    if args.start:
        window += ["--start", args.start]
    if args.end:
        window += ["--end", args.end]

    for step in steps_to_run(args.source, args.raw_only, window):
        print(f"\n=== {' '.join(step)} ===", flush=True)
        began = time.time()
        done = subprocess.run(
            [sys.executable, str(SCRIPTS / step[0]), *step[1:]], check=False, env=env
        )
        if done.returncode != 0:
            print(f"Stopped: {step[0]} failed (exit {done.returncode}).")
            return done.returncode
        print(f"--- {step[0]} done in {time.time() - began:.0f} s", flush=True)
    print(f"\nAll steps done. Reports in {reports}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
