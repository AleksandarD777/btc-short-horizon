import argparse
from datetime import timedelta

import pyarrow as pa
import pyarrow.parquet as pq

from research.data import (
    US_PER_HOUR,
    Period,
    add_holdout_arg,
    add_window_args,
    hour_dir,
    iter_hours,
    load_period,
    read_window,
    us_to_datetime,
    window_from_args,
)

HOUR_0 = 1_796_000_000 * 1_000_000 // US_PER_HOUR * US_PER_HOUR  # an hour start
# Cutoff in the middle of the second hour, so one partition straddles it.
PERIOD = Period(
    start_us=HOUR_0,
    stop_us=HOUR_0 + 4 * US_PER_HOUR,
    cutoff_us=HOUR_0 + US_PER_HOUR + 1_800_000_000,
)


def write_rows(data_dir, ts_values):
    """Write one part file per hour for spot bookTicker-like rows."""
    by_hour = {}
    for ts in ts_values:
        by_hour.setdefault(ts - ts % US_PER_HOUR, []).append(ts)
    for hour_start, values in by_hour.items():
        directory = hour_dir(data_dir, "binance_spot", "bookTicker", hour_start)
        directory.mkdir(parents=True)
        table = pa.table({"ts_local": values, "bid_px": [1.0] * len(values)})
        pq.write_table(table, directory / "part-0.parquet")


def all_ts():
    """Rows every 10 min over four hours, plus ones right at the cutoff."""
    ten_min = 600_000_000
    ts = [HOUR_0 + i * ten_min for i in range(24)]
    return sorted(
        set(ts + [PERIOD.cutoff_us - 1, PERIOD.cutoff_us, PERIOD.cutoff_us + 1])
    )


def test_no_row_at_or_after_cutoff_without_holdout(tmp_path):
    write_rows(tmp_path, all_ts())
    rows = read_window(
        tmp_path,
        "binance_spot",
        "bookTicker",
        PERIOD.start_us,
        PERIOD.stop_us,
        period=PERIOD,
    )
    ts = rows["ts_local"].to_pylist()
    assert max(ts) == PERIOD.cutoff_us - 1  # the last row before is kept
    assert all(t < PERIOD.cutoff_us for t in ts)


def test_hours_after_cutoff_are_never_opened(tmp_path):
    write_rows(tmp_path, all_ts())
    hours = [
        hour
        for hour, _ in iter_hours(
            tmp_path,
            "binance_spot",
            "bookTicker",
            PERIOD.start_us,
            PERIOD.stop_us,
            period=PERIOD,
        )
    ]
    assert max(hours) < PERIOD.cutoff_us


def test_holdout_flag_returns_everything(tmp_path):
    write_rows(tmp_path, all_ts())
    rows = read_window(
        tmp_path,
        "binance_spot",
        "bookTicker",
        PERIOD.start_us,
        PERIOD.stop_us,
        holdout=True,
        period=PERIOD,
    )
    assert rows["ts_local"].to_pylist() == all_ts()


def test_window_entirely_in_holdout_is_empty(tmp_path):
    write_rows(tmp_path, all_ts())
    rows = read_window(
        tmp_path,
        "binance_spot",
        "bookTicker",
        PERIOD.cutoff_us,
        PERIOD.stop_us,
        columns=["bid_px"],
        period=PERIOD,
    )
    assert rows.num_rows == 0


def test_script_flag_defaults_to_no_holdout():
    parser = argparse.ArgumentParser()
    add_holdout_arg(parser)
    assert parser.parse_args([]).holdout is False
    assert parser.parse_args(["--holdout"]).holdout is True


def test_real_config_is_last_20_percent():
    period = load_period()
    exact = period.start_us + 0.8 * (period.stop_us - period.start_us)
    assert 0 <= exact - period.cutoff_us < 1_000_000  # rounded down, < 1 s
    assert us_to_datetime(period.cutoff_us) - us_to_datetime(
        period.start_us
    ) > timedelta(hours=80)


def test_window_args_narrow_the_period_but_never_pass_the_cutoff():
    parser = argparse.ArgumentParser()
    add_holdout_arg(parser)
    add_window_args(parser)
    start = us_to_datetime(PERIOD.start_us + US_PER_HOUR).isoformat()
    late_end = us_to_datetime(PERIOD.stop_us).isoformat()
    now = PERIOD.stop_us + US_PER_HOUR
    args = parser.parse_args(["--start", start, "--end", late_end])
    s, e = window_from_args(args, PERIOD, now, settle_s=0)
    assert s == PERIOD.start_us + US_PER_HOUR
    assert e == PERIOD.cutoff_us  # --end past the cutoff is clipped
    args = parser.parse_args(["--end", late_end, "--holdout"])
    s, e = window_from_args(args, PERIOD, now, settle_s=0)
    assert (s, e) == (PERIOD.start_us, PERIOD.stop_us)
