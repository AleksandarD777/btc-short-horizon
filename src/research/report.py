"""Small helpers that turn results into markdown, shared by the report scripts."""

import math
from datetime import UTC, datetime

import numpy as np

from research.grid import US_PER_HOUR

US_PER_DAY = 24 * US_PER_HOUR


def fmt(value: float, digits: int = 4) -> str:
    """Format a metric; NaN shows as '-'."""
    return "-" if math.isnan(value) else f"{value:.{digits}f}"


def ci(value: tuple[float, float, float], scale: float = 100, digits: int = 2) -> str:
    """Format (value, lo, hi) as 'v [lo, hi]', scaled (default: to %); NaN as '-'."""
    if math.isnan(value[0]):
        return "-"
    v, lo, hi = (scale * x for x in value)
    return f"{v:+.{digits}f} [{lo:+.{digits}f}, {hi:+.{digits}f}]"


def metric_table(results: list[dict], key: str) -> list[str]:
    """Return markdown rows for a list of metric dicts with a leading key."""
    out = [
        f"| {key} | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        out.append(
            f"| {r[key]} | {r['model']} | {r['n']:,} | {fmt(r['r2_zero'])} "
            f"| {fmt(r['ic'], 3)} | {fmt(r['ic_spearman'], 3)} "
            f"| {fmt(r['dir_acc'], 3)} ({r['n_dir']:,}) | {fmt(r['rmse'], 3)} |"
        )
    return out


def utc_day(t_us: np.ndarray) -> np.ndarray:
    """Return the UTC date of each timestamp as 'DD Mon'."""
    days = t_us // US_PER_DAY
    labels = {
        d: datetime.fromtimestamp(d * 86400, tz=UTC).strftime("%d %b")
        for d in np.unique(days)
    }
    return np.array([labels[d] for d in days])
