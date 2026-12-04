"""Small helpers that turn results into markdown, shared by the scripts and notebook."""

import math
from datetime import UTC, datetime

import numpy as np

from research.clock import NEAR, regimes
from research.costs import break_even
from research.grid import US_PER_HOUR
from research.metrics import all_metrics, directional_accuracy
from research.stats import compare_pooled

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


def table(header: list[str], rows: list[list[str]]) -> str:
    """Return a markdown table."""
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def drop_summary(reasons: np.ndarray) -> str:
    """Return a table of grid seconds kept and dropped, by reason."""
    labels = {
        "": "kept",
        "feature": "dropped: look-back window touches a gap",
        "label": "dropped: look-ahead window touches a gap",
        "both": "dropped: both windows touch a gap",
        "late delivery": "dropped: data arrived late",
    }
    rows = [
        [label, f"{np.sum(reasons == r):,}", f"{np.mean(reasons == r):.1%}"]
        for r, label in labels.items()
    ]
    return table(["seconds", "count", "share"], rows)


# Each model's out-of-sample forecast, by its key in walk_forward_pair's output.
FORECASTS = {
    "no move": None,
    "naive perp beta": "naive",
    "ridge": "a",
    "ridge + clock": "b",
}


def forecast(p: dict, model: str) -> np.ndarray:
    """Return one model's pooled forecast; 'no move' is all zeros."""
    key = FORECASTS[model]
    return np.zeros(len(p["y"])) if key is None else p[key]


def model_metrics(pooled: dict, thetas: dict[str, float]) -> str:
    """Return every metric for every model, both horizons, all test folds pooled."""
    results = [
        {"horizon": f"{target[1:]} s", "model": model}
        | all_metrics(p["y"], forecast(p, model), thetas[target])
        for target, p in pooled.items()
        for model in FORECASTS
    ]
    return "\n".join(metric_table(results, "horizon"))


def theta_sensitivity(pooled: dict, theta_ranges: dict[str, list[float]]) -> str:
    """Return directional accuracy at several thresholds θ, per model."""
    models = list(FORECASTS)[1:]
    rows = []
    for target, p in pooled.items():
        for theta in theta_ranges[target]:
            cells = []
            for model in models:
                accuracy, n = directional_accuracy(p["y"], forecast(p, model), theta)
                cells.append(f"{accuracy:.1%}")
            rows.append([f"{target[1:]} s", f"{theta:g}", f"{n:,}"] + cells)
    return table(["horizon", "θ (bp)", "moves above θ"] + models, rows)


def stability(pooled: dict, thetas: dict[str, float], by: str) -> str:
    """Return the ridge's metrics per test fold or per UTC day, both horizons."""
    results = []
    for target, p in pooled.items():
        if by == "fold":
            groups = np.array([f"fold {k}" for k in p["fold"]])
        else:
            groups = utc_day(p["t"])
        for g in dict.fromkeys(groups):
            rows = groups == g
            results.append(
                {by: f"{target[1:]} s, {g}", "model": "ridge"}
                | all_metrics(p["y"][rows], p["a"][rows], thetas[target])
            )
    return "\n".join(metric_table(results, by))


def clock_summary(pooled: dict, lag: int, n_boot: int, rng) -> str:
    """Return the clock's gain per group of test rows, horizons side by side."""
    names = list(regimes(next(iter(pooled.values()))["t"]))
    cells = {}
    for target, p in pooled.items():
        masks = regimes(p["t"])
        cells[target] = {
            n: ci(compare_pooled(p, masks[n], lag, n_boot, rng)["gain"]) for n in names
        }
    header = ["test rows"] + [f"{t[1:]} s ahead: gain [95% range]" for t in pooled]
    rows = [[n.strip()] + [cells[t][n] for t in pooled] for n in names]
    return table(header, rows)


def key_results(pooled: dict, thetas: dict[str, float], lag, n_boot, rng) -> dict:
    """Return the headline numbers from walk-forward or holdout forecasts.

    pooled holds y5, y30 and abs_y5, each with y, a (baseline), b (+ clock), t.
    Used for the notebook's overview and by run_holdout.py, so both columns of
    that table are computed the same way.
    """
    out = {}
    for target in ["y5", "y30"]:
        p = pooled[target]
        m = all_metrics(p["y"], p["a"], thetas[target])
        out[f"baseline: share explained, {target[1:]} s"] = f"{m['r2_zero']:.1%}"
        out[f"baseline: right direction, {target[1:]} s"] = f"{m['dir_acc']:.0%}"
    for target in ["y5", "y30"]:
        p = pooled[target]
        near = regimes(p["t"])[NEAR]
        gain = compare_pooled(p, near, lag, n_boot, rng)["gain"]
        out[f"clock: gain near boundaries, {target[1:]} s (points)"] = ci(gain)
    p = pooled["abs_y5"]
    near = regimes(p["t"])[NEAR]
    cut = compare_pooled(p, near, lag, n_boot, rng)["mse_cut"]
    out["clock: error cut on size of 5 s move, near (%)"] = ci(cut)
    p = pooled["y5"]
    be = break_even(p["y"], p["a"], p["t"], thetas["y5"], n_boot, rng)["break_even"]
    out["baseline: break-even cost, 5 s rule (bp)"] = ci(be, scale=1)
    return out


def overview(walk: dict, holdout: dict | None) -> str:
    """Return the headline numbers, walk-forward next to holdout."""
    rows = [
        [label, value, holdout[label] if holdout else "at freeze"]
        for label, value in walk.items()
    ]
    return table(["", "walk-forward", "holdout"], rows)


def coefficients(
    infos: dict[str, list[dict]], names: list[str], key: str, first: int = 0
) -> str:
    """Return each term's standardised weight across folds, horizons side by side.

    infos[target] is walk_forward_pair's per-fold info; key is "coef_a" for
    the ridge or "coef" for the ridge + clock. names label the columns to
    show, starting at column first of that model's design matrix. Features
    are standardised, so a weight is bp of forecast per standard deviation.
    """
    cells = {}
    for target, folds in infos.items():
        # One row per fold, one column per term.
        w = np.array([info[key][first : first + len(names)] for info in folds])
        cells[target] = [
            f"{w[:, j].mean():+.2f} [{w[:, j].min():+.2f}, {w[:, j].max():+.2f}]"
            for j in range(len(names))
        ]
    header = ["term"] + [f"{t[1:]} s: mean [lowest, highest]" for t in infos]
    rows = [[n] + [cells[t][j] for t in infos] for j, n in enumerate(names)]
    return table(header, rows)
