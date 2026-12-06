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
    CLOCK_TERMS,
    INTERACT_WITH,
    NEAR,
    after_boundary,
    model_inputs,
    regimes,
    seconds_since_boundary,
)
from research.data import REPORTS_DIR, load_model_rows, load_period
from research.features import FEATURES, VOL_FEATURES
from research.gaps import us_label
from research.metrics import all_metrics, rmse
from research.models import walk_forward_pair
from research.report import ci
from research.settings import load_research_config, ridge_alphas
from research.stats import compare_pooled
from research.validation import folds_from_config

NW_LAG = 5  # y5 rows share up to 4 s of label with their neighbours
N_BOOT = 1000
SEED = 11
# Own seed for the by-second chart, so adding it left the other draws unchanged.
BY_SECOND_SEED = 12
BIN_S = 10  # width of a bin of seconds since the boundary
# Sensitivity: the same alpha for both models at both ends of the range.
SENSITIVITY_ALPHAS = [1.0, 10_000.0]


def compare(pooled: dict, rows: np.ndarray, rng) -> dict:
    """Return the base-vs-clock comparison on a subset of pooled test rows."""
    return compare_pooled(pooled, rows, NW_LAG, N_BOOT, rng)


def run_pair(rows: dict, target: str, folds, cfg, alphas) -> tuple[dict, list]:
    """Run the base and clock ridges for one target; alphas = (base, clock)."""
    inp = model_inputs(rows, target)
    return walk_forward_pair(
        inp["a"], inp["b"], inp["y"], inp["t"], folds, cfg, inp["beta_column"], alphas
    )


def direction(rows: dict, h: int, folds, cfg, theta, alphas, rng) -> dict:
    """Run baseline ridge vs ridge + clock for one horizon."""
    pooled, infos = run_pair(rows, f"y{h}", folds, cfg, alphas)
    result = {"subsets": {}, "per_fold": [], "infos": infos, "alphas": alphas}
    result["pooled"] = pooled
    for name, sub in regimes(pooled["t"]).items():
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


def gain_by_second(pooled: dict, rng) -> dict[int, tuple[float, float, float]]:
    """Return the clock's gain on the rows in each bin of seconds since a boundary."""
    bins = seconds_since_boundary(pooled["t"]) // BIN_S * BIN_S
    return {int(b): compare(pooled, bins == b, rng)["gain"] for b in np.unique(bins)}


def sensitivity(rows: dict, horizons, folds, cfg, rng) -> dict:
    """Return the clock gain with one shared alpha, at each sensitivity alpha."""
    out = {}
    for h in horizons:
        for alpha in SENSITIVITY_ALPHAS:
            pooled, _ = run_pair(rows, f"y{h}", folds, cfg, (alpha, alpha))
            subs = regimes(pooled["t"])
            out[(h, alpha)] = {
                name: compare(pooled, subs[name], rng)["gain"]
                for name in [NEAR, "  after hourly", "all"]
            }
    return out


def size(rows: dict, folds, cfg, alphas, rng) -> dict:
    """Run the |y5| forecast: volatility baseline vs + clock flag."""
    pooled, infos = run_pair(rows, "abs_y5", folds, cfg, alphas)
    near = after_boundary(pooled["t"])
    y = pooled["y"]
    return {
        "all": compare(pooled, np.ones(len(near), dtype=bool), rng),
        "near": compare(pooled, near, rng),
        "rmse": {
            "vol": rmse(y, pooled["a"]),
            "vol + clock": rmse(y, pooled["b"]),
        },
        "mean_abs": {"near": float(y[near].mean()), "away": float(y[~near].mean())},
        "flag_bp": [float(i["raw_coef"][-1]) for i in infos],
        "folds": [i["fold"] for i in infos],
        "alphas": alphas,
    }


def dm_cell(r: dict) -> str:
    """Format the Diebold-Mariano t and p."""
    return f"{r['dm']['t']:+.2f} ({r['dm']['p']:.3f})"


def markdown(
    results: dict, sizes: dict, sens: dict, rows: dict, folds, cfg, thetas
) -> str:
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
        + ". Both ridges use the same rows; each has its own alpha, picked once "
        "on all test folds pooled (reports/alpha.md). Gain = R²_zero(ridge + clock) − R²_zero(ridge), in "
        "percentage points, with 95% bands resampling whole UTC hours. "
        f"Diebold–Mariano: t on the squared-error difference, Newey–West lag "
        f"{NW_LAG}; positive favours the clock. Lag {NW_LAG} covers the y5 label "
        "overlap (4 s) but not y30's (29 s), so the y30 DM column is indicative "
        "only. Errors also cluster within the minute after a boundary, which "
        "neither lag covers, so the hour-block band is the one to trust.\n"
    )
    for h, res in results.items():
        a_base, a_clock = res["alphas"]
        out.append(
            f"### y{h} (θ = {thetas[h]:g} bp; alpha {a_base:g} ridge, "
            f"{a_clock:g} + clock)\n"
        )
        out.append(
            "| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] "
            "| MSE cut (%) [95% CI] | DM t (p) | IC ridge → + clock "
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
        out.append("| fold | n | gain (pp) [95% CI] | DM t (p) |")
        out.append("|---|---|---|---|")
        for r in res["per_fold"]:
            out.append(f"| {r['fold']} | {r['n']:,} | {ci(r['gain'])} | {dm_cell(r)} |")
        out.append("\n**Clock coefficients per fold** (standardised)\n")
        out.append(
            "| term | " + " | ".join(f"fold {i['fold']}" for i in res["infos"]) + " |"
        )
        out.append("|---" * (len(res["infos"]) + 1) + "|")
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
        f"{s['mean_abs']['away']:.3f} bp away (test rows, before any baseline)."
    )
    out.append(
        f"- RMSE: {s['rmse']['vol']:.4f} bp (volatility baseline) → "
        f"{s['rmse']['vol + clock']:.4f} bp (+ flag)."
    )
    for name in ["all", "near"]:
        r = s[name]
        out.append(
            f"- MSE cut, {name} rows (n = {r['n']:,}): {ci(r['mse_cut'])} %, "
            f"DM t {dm_cell(r)}."
        )
    out.append(
        "- Flag coefficient (bp of |y5| when the flag is on), per fold: "
        + ", ".join(
            f"fold {f}: {v:+.3f}" for f, v in zip(s["folds"], s["flag_bp"], strict=True)
        )
        + "."
    )
    out.append(
        f"- Alpha: {s['alphas'][0]:g} (volatility baseline), {s['alphas'][1]:g} (+ flag)."
    )
    out.append("\n### Sensitivity: one shared alpha at both ends of the range\n")
    out.append(
        "The same alpha for both ridges, so only the clock terms differ. Gain in "
        "R²_zero percentage points, 95% bands resampling whole hours.\n"
    )
    out.append("| target | alpha | near | after hourly | all |")
    out.append("|---|---|---|---|---|")
    for (h, alpha), gains in sens.items():
        cells = " | ".join(ci(g) for g in gains.values())
        out.append(f"| y{h} | {alpha:g} | {cells} |")
    out.append("\n![Clock gain](reports/figures/clock_gain.png)\n")
    out.append(
        f"The gain in each {BIN_S} s bin of seconds since the last 5 min boundary; "
        "the flag is on in the first 60 s:\n"
    )
    out.append("![Clock gain by second](reports/figures/clock_by_second.png)\n")
    return "\n".join(out) + "\n"


def main() -> int:
    """Run step 7; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    cfg = config["validation"]
    horizons = config["horizons_s"]
    thetas = {h: config["theta_bp"][str(h)] for h in horizons}
    rng = np.random.default_rng(SEED)

    rows = load_model_rows(
        data_dir, load_period().cutoff_us, horizons, FEATURES + VOL_FEATURES
    )
    folds = folds_from_config(rows["t"], config)

    results = {
        h: direction(rows, h, folds, cfg, thetas[h], ridge_alphas(config, f"y{h}"), rng)
        for h in horizons
    }
    sizes = size(rows, folds, cfg, ridge_alphas(config, "abs_y5"), rng)
    sens = sensitivity(rows, horizons, folds, cfg, rng)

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
        REPORTS_DIR / "figures" / "clock_gain.png", dpi=110
    )
    by_second_rng = np.random.default_rng(BY_SECOND_SEED)
    by_second = {
        f"y{h}": gain_by_second(res["pooled"], by_second_rng)
        for h, res in results.items()
    }
    plots.clock_by_second(by_second, BIN_S, AFTER_WINDOW_S).savefig(
        REPORTS_DIR / "figures" / "clock_by_second.png", dpi=110
    )
    text = markdown(results, sizes, sens, rows, folds, cfg, thetas)
    (REPORTS_DIR / "clock.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
