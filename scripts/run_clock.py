"""Step 7: does the clock add anything on top of the baseline?

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/run_clock.py

Primary test: ridge + clock vs ridge, same walk-forward folds and rows,
Diebold-Mariano on squared error for y5 near boundaries (Newey-West, lag 5,
and a 1 h block bootstrap). y30 alongside. Supporting result: the clock flag
in a forecast of |y5| on top of a volatility baseline (recent |return| and
trade rate). Writes reports/clock.md and reports/figures/clock_gain.png.
"""

import os
import sys
from pathlib import Path

import numpy as np

from research import plots
from research.clock import (
    AFTER_WINDOW_S,
    INTERACT_WITH,
    add_clock,
    after_boundary,
    boundary_kind,
)
from research.data import REPO_DIR, US_PER_HOUR, load_model_rows, load_period
from research.features import FEATURES, VOL_FEATURES
from research.gaps import us_label
from research.metrics import all_metrics, rmse
from research.models import fit_models
from research.settings import load_research_config
from research.stats import block_bootstrap_ratio, newey_west_test
from research.validation import split, walk_forward_folds

NW_LAG = 5  # y5 rows share up to 4 s of label with their neighbours
# Robustness: errors cluster within each 60 s window after a boundary, beyond
# the label overlap, so also report a lag covering the whole window.
NW_LAG_LONG = 60
N_BOOT = 1000
SEED = 11
PERP_RET = FEATURES.index("perp_ret_1s")
CLOCK_TERMS = ["flag"] + [f"flag × {c}" for c in INTERACT_WITH]


def walk_forward(x_a, x_b, y, t, folds, cfg, gap_us, beta_column):
    """Fit ridge on x_a and on x_b in every fold; return pooled test forecasts.

    Both ridges see exactly the same rows, folds, winsor bounds and alpha
    grid; only the columns differ. Returns forecasts, y, t, fold index and
    per-fold fit info of the x_b ridge.
    """
    out = {"a": [], "b": [], "y": [], "t": [], "fold": []}
    infos = []
    for fold in folds:
        train, test = split(t, fold)
        if not test.any():
            continue
        fit_a, _ = fit_models(x_a[train], y[train], t[train], cfg, gap_us, beta_column)
        fit_b, info = fit_models(
            x_b[train], y[train], t[train], cfg, gap_us, beta_column
        )
        out["a"].append(fit_a["ridge"].predict(x_a[test]))
        out["b"].append(fit_b["ridge"].predict(x_b[test]))
        out["y"].append(y[test])
        out["t"].append(t[test])
        out["fold"].append(np.full(int(test.sum()), fold.index))
        scaler = fit_b["ridge"][0]
        infos.append(
            info
            | {
                "fold": fold.index,
                # Clock terms in y units: change in forecast (bp) per unit of
                # the raw column, undoing the scaler.
                "raw_coef": info["coef"] / scaler.scale_,
            }
        )
    return {k: np.concatenate(v) for k, v in out.items()}, infos


def compare(pooled: dict, rows: np.ndarray, rng) -> dict:
    """Return the a-vs-b comparison on a subset of pooled test rows.

    gain: R²_zero(b) - R²_zero(a) = sum(d) / sum(y²), d = e_a² - e_b², with a
    1 h block bootstrap band. dm: Newey-West test that mean(d) = 0.
    Positive means b (with the clock) forecasts better.
    """
    y, a, b = pooled["y"][rows], pooled["a"][rows], pooled["b"][rows]
    d = (y - a) ** 2 - (y - b) ** 2
    hours = pooled["t"][rows] // US_PER_HOUR
    return {
        "n": int(rows.sum()),
        "gain": block_bootstrap_ratio(d, y**2, hours, N_BOOT, rng),
        "mse_cut": block_bootstrap_ratio(d, (y - a) ** 2, hours, N_BOOT, rng),
        "dm": newey_west_test(d, NW_LAG),
        "dm_long": newey_west_test(d, NW_LAG_LONG),
    }


def subsets(t: np.ndarray) -> dict[str, np.ndarray]:
    """Return the regimes results are split by: near boundaries, by kind, away."""
    near = after_boundary(t)
    kind = boundary_kind(t)
    return {
        "near (≤60 s after 5/15/60 min)": near,
        "  after hourly": near & (kind == "hourly"),
        "  after 15 min": near & (kind == "15 min"),
        "  after 5 min": near & (kind == "5 min"),
        "away": ~near,
        "all": np.ones(len(t), dtype=bool),
    }


def direction(rows: dict, h: int, folds, cfg, gap_us, theta, rng) -> dict:
    """Run baseline ridge vs ridge + clock for one horizon."""
    has_y = np.isfinite(rows[h])
    t, x, y = rows["t"][has_y], rows["x"][has_y], rows[h][has_y]
    x_base = x[:, : len(FEATURES)]
    columns = [FEATURES.index(c) for c in INTERACT_WITH]
    x_clock = add_clock(x_base, after_boundary(t), columns)
    pooled, infos = walk_forward(x_base, x_clock, y, t, folds, cfg, gap_us, PERP_RET)
    result = {"subsets": {}, "per_fold": [], "infos": infos}
    for name, sub in subsets(pooled["t"]).items():
        result["subsets"][name] = compare(pooled, sub, rng) | {
            "base": all_metrics(pooled["y"][sub], pooled["a"][sub], theta),
            "clock": all_metrics(pooled["y"][sub], pooled["b"][sub], theta),
        }
    near = after_boundary(pooled["t"])
    for fold in np.unique(pooled["fold"]):
        in_fold = pooled["fold"] == fold
        result["per_fold"].append(
            {"fold": int(fold)} | compare(pooled, in_fold & near, rng)
        )
    return result


def size(rows: dict, folds, cfg, gap_us, rng) -> dict:
    """Run the |y5| forecast: volatility baseline vs + clock flag."""
    has_y = np.isfinite(rows[5])
    t, x, y = rows["t"][has_y], rows["x"][has_y], np.abs(rows[5][has_y])
    x_vol = x[:, len(FEATURES) :]
    flag = after_boundary(t)
    x_clock = np.column_stack([x_vol, flag.astype(float)])
    pooled, infos = walk_forward(x_vol, x_clock, y, t, folds, cfg, gap_us, 0)
    near = after_boundary(pooled["t"])
    return {
        "all": compare(pooled, np.ones(len(near), dtype=bool), rng),
        "near": compare(pooled, near, rng),
        "rmse": {
            "vol": rmse(pooled["y"], pooled["a"]),
            "vol + clock": rmse(pooled["y"], pooled["b"]),
        },
        "mean_abs": {"near": float(y[flag].mean()), "away": float(y[~flag].mean())},
        "flag_bp": [float(i["raw_coef"][-1]) for i in infos],
        "folds": [i["fold"] for i in infos],
    }


def ci(value: tuple[float, float, float], scale: float = 100, digits: int = 2) -> str:
    """Format (value, lo, hi) as 'v [lo, hi]', scaled (default: to %)."""
    v, lo, hi = (scale * x for x in value)
    return f"{v:+.{digits}f} [{lo:+.{digits}f}, {hi:+.{digits}f}]"


def dm_cell(r: dict) -> str:
    """Format the Diebold-Mariano t (p) at the short and the long lag."""
    short, long = r["dm"], r["dm_long"]
    return f"{short['t']:+.2f} ({short['p']:.3f}) / {long['t']:+.2f} ({long['p']:.3f})"


def markdown(results: dict, sizes: dict, rows: dict, folds, cfg, thetas) -> str:
    """Return reports/clock.md."""
    out = ["## Step 7: does the clock add to the baseline?\n"]
    out.append(
        f"{len(rows['t']):,} usable grid points, {us_label(int(rows['t'][0]))} to "
        f"{us_label(int(rows['t'][-1]))}, same walk-forward as the baseline "
        f"({len(folds)} test folds, {cfg['purge_s']} s purge + "
        f"{cfg['embargo_s']} s embargo, everything fitted in-fold). Clock: one "
        f"flag, 1 for the {AFTER_WINDOW_S} s from each 5 min boundary (hourly and "
        "15 min ones included), plus flag × "
        + ", ".join(INTERACT_WITH)
        + ". Both ridges use the same rows and alpha grid; alpha is chosen "
        "separately for each. Gain = R²_zero(ridge + clock) − R²_zero(ridge), in "
        "percentage points, with 95% bands resampling whole UTC hours. "
        f"Diebold–Mariano: t on the squared-error difference, Newey–West lag "
        f"{NW_LAG} (label overlap) and {NW_LAG_LONG} (whole window after a "
        "boundary); positive favours the clock. Where the two lags disagree, "
        "the hour-block band is the one to trust. Preliminary: rerun at freeze.\n"
    )
    for h, res in results.items():
        out.append(f"### y{h} (θ = {thetas[h]:g} bp)\n")
        out.append(
            "| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] "
            "| MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock "
            "| dir. acc. ridge → + clock |"
        )
        out.append("|---|---|---|---|---|---|---|---|---|")
        for name, r in res["subsets"].items():
            b, c = r["base"], r["clock"]
            out.append(
                f"| {name} | {r['n']:,} | {b['r2_zero']:.4f} | {c['r2_zero']:.4f} "
                f"| {ci(r['gain'])} | {ci(r['mse_cut'])} | {dm_cell(r)} "
                f"| {b['ic']:.3f} → {c['ic']:.3f} "
                f"| {b['dir_acc']:.3f} → {c['dir_acc']:.3f} |"
            )
        out.append("\n**Near boundaries, per fold**\n")
        out.append("| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |")
        out.append("|---|---|---|---|")
        for r in res["per_fold"]:
            out.append(f"| {r['fold']} | {r['n']:,} | {ci(r['gain'])} | {dm_cell(r)} |")
        out.append(
            "\n**Clock coefficients per fold** (standardised; alpha chosen in-fold)\n"
        )
        out.append(
            "| term | " + " | ".join(f"fold {i['fold']}" for i in res["infos"]) + " |"
        )
        out.append("|---" * (len(res["infos"]) + 1) + "|")
        out.append(
            "| alpha | " + " | ".join(f"{i['alpha']:g}" for i in res["infos"]) + " |"
        )
        for j, term in enumerate(CLOCK_TERMS):
            k = len(FEATURES) + j
            out.append(
                f"| {term} | "
                + " | ".join(f"{i['coef'][k]:+.3f}" for i in res["infos"])
                + " |"
            )
        out.append("")
    s = sizes
    out.append("### Supporting: the flag and the size of moves, |y5|\n")
    out.append(
        "Ridge forecast of |y5| (bp) from a volatility baseline: "
        + " and ".join(VOL_FEATURES)
        + " (mean |1 s spot return| and spot trades per second, both over the "
        "last 60 s), against the same plus the flag. Same folds and in-fold "
        "fitting.\n"
    )
    out.append(
        f"- Mean |y5|: {s['mean_abs']['near']:.3f} bp near boundaries, "
        f"{s['mean_abs']['away']:.3f} bp away (descriptive, before any baseline)."
    )
    out.append(
        f"- RMSE: {s['rmse']['vol']:.4f} bp (volatility baseline) → "
        f"{s['rmse']['vol + clock']:.4f} bp (+ flag)."
    )
    for name in ["all", "near"]:
        r = s[name]
        out.append(
            f"- MSE cut, {name} rows (n = {r['n']:,}): {ci(r['mse_cut'])} %, "
            f"DM t lag 5 / 60 {dm_cell(r)}."
        )
    out.append(
        "- Flag coefficient (bp of |y5| when the flag is on), per fold: "
        + ", ".join(
            f"fold {f}: {v:+.3f}" for f, v in zip(s["folds"], s["flag_bp"], strict=True)
        )
        + "."
    )
    out.append("\n![Clock gain](reports/figures/clock_gain.png)\n")
    return "\n".join(out) + "\n"


def main() -> int:
    """Run step 7; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    cfg = config["validation"]
    horizons = config["horizons_s"]
    thetas = {h: config["theta_bp"][str(h)] for h in horizons}
    gap_s = cfg["purge_s"] + cfg["embargo_s"]
    rng = np.random.default_rng(SEED)

    rows = load_model_rows(
        data_dir, load_period().cutoff_us, horizons, FEATURES + VOL_FEATURES
    )
    folds = walk_forward_folds(
        int(rows["t"][0]),
        int(rows["t"][-1]) + 1,
        cfg["min_train_h"] * 3600,
        cfg["test_fold_h"] * 3600,
        cfg["min_test_h"] * 3600,
        gap_s,
    )
    gap_us = gap_s * 1_000_000
    results = {
        h: direction(rows, h, folds, cfg, gap_us, thetas[h], rng) for h in horizons
    }
    sizes = size(rows, folds, cfg, gap_us, rng)

    panels = {
        f"y{h}: R²_zero gain from the clock": {
            name.strip(): r["gain"] for name, r in res["subsets"].items()
        }
        for h, res in results.items()
    }
    panels["|y5|: MSE cut from the flag"] = {
        name: sizes[name]["mse_cut"] for name in ["near", "all"]
    }
    units = ["percentage points"] * len(results) + ["% of baseline MSE"]
    plots.clock_gain(panels, units).savefig(
        REPO_DIR / "reports" / "figures" / "clock_gain.png", dpi=110
    )
    text = markdown(results, sizes, rows, folds, cfg, thetas)
    (REPO_DIR / "reports" / "clock.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
