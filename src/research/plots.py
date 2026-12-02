"""Plots for the reports. Each function returns a Figure; the caller saves it."""

from datetime import UTC, datetime

import numpy as np
from matplotlib.dates import DateFormatter
from matplotlib.figure import Figure

from research.quality import LATENCY_BIN_MS


def us_to_dates(ts_us) -> list[datetime]:
    """Convert int64 µs UTC to datetimes for a time axis."""
    return [datetime.fromtimestamp(t / 1e6, tz=UTC) for t in ts_us]


def message_rates(rates: dict[str, list[tuple[int, float]]]) -> Figure:
    """Plot messages per second per stream, one point per UTC hour."""
    fig = Figure(figsize=(10, 5), layout="constrained")
    ax = fig.subplots()
    for stream, points in sorted(rates.items()):
        hours = [h for h, _ in points]
        ax.plot(us_to_dates(hours), [r for _, r in points], marker=".", label=stream)
    ax.set_yscale("log")
    ax.set_xlabel("Hour (UTC)")
    ax.set_ylabel("Messages per second (log scale)")
    ax.set_title("Message rate per stream, hourly")
    ax.xaxis.set_major_formatter(DateFormatter("%d %b %H:%M"))
    ax.tick_params(axis="x", labelrotation=30)
    ax.legend(fontsize="small", ncol=2)
    ax.grid(True, which="both", alpha=0.3)
    return fig


def latency_cdf(hists: dict[str, np.ndarray]) -> Figure:
    """Plot the cumulative latency distribution (ts_local - ts_exchange)."""
    fig = Figure(figsize=(8, 5), layout="constrained")
    ax = fig.subplots()
    for label, hist in hists.items():
        counts = hist[1:-1]  # drop the negative and overflow bins
        edges_ms = (np.arange(len(counts)) + 1) * LATENCY_BIN_MS
        cdf = (hist[0] + np.cumsum(counts)) / hist.sum()
        ax.plot(edges_ms, cdf, label=label)
    ax.set_xscale("log")
    ax.set_xlim(50, 5000)
    ax.set_xlabel("Latency, ts_local - ts_exchange (ms, log scale)")
    ax.set_ylabel("Share of messages at or below (fraction)")
    ax.set_title("Receive latency")
    ax.legend()
    ax.grid(True, which="both", alpha=0.3)
    return fig


def loop_lag(minute_ts_us: list[int], max_ms: list[float], p99_ms: list[float]):
    """Plot the collector's per-minute event-loop lag over time."""
    fig = Figure(figsize=(10, 4), layout="constrained")
    ax = fig.subplots()
    dates = us_to_dates(minute_ts_us)
    ax.plot(dates, max_ms, lw=0.8, label="max per minute")
    ax.plot(dates, p99_ms, lw=0.8, label="p99 per minute")
    ax.set_yscale("log")
    ax.set_xlabel("Time (UTC)")
    ax.set_ylabel("Event-loop lag (ms, log scale)")
    ax.set_title("Collector event-loop lag")
    ax.xaxis.set_major_formatter(DateFormatter("%d %b %H:%M"))
    ax.tick_params(axis="x", labelrotation=30)
    ax.legend()
    ax.grid(True, which="both", alpha=0.3)
    return fig
