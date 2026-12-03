"""Evaluate the frozen models on the holdout, once, at the very end.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/run_holdout.py --holdout

Needs grid_1s_with_holdout.parquet and features_1s_with_holdout.parquet
(build_grid.py --holdout, then build_features.py --holdout).

Everything is frozen before this runs: features, the ridge alphas and θ come
from config/, the models are the ones the walk-forward evaluated. The models
are trained once on all pre-holdout rows (stopping purge + embargo before the
cutoff) and scored once on the holdout. Writes reports/holdout.md with the
commit it ran on, and the headline numbers to reports/holdout_key.json for
the notebook. Refuses to run without --holdout.
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from research.clock import NEAR, after_boundary, model_inputs, regimes
from research.costs import break_even
from research.data import (
    REPO_DIR,
    REPORTS_DIR,
    add_holdout_arg,
    load_model_rows,
    load_period,
)
from research.features import FEATURES, VOL_FEATURES
from research.gaps import us_label
from research.metrics import all_metrics
from research.models import fit_models, walk_forward_pair
from research.report import ci, key_results, metric_table, utc_day
from research.settings import load_research_config, ridge_alphas
from research.stats import compare_pooled
from research.validation import holdout_fold, split

NW_LAG = 5  # Diebold-Mariano lag: y5 rows share up to 4 s of label
N_BOOT = 1000
SEED = 17
MODELS = ["zero", "naive perp beta", "ridge"]


def baseline(inp: dict, fold, cfg, alpha: float, theta: float) -> dict:
    """Train zero, naive and ridge on pre-holdout rows; score on the holdout."""
    train, test = split(inp["t"], fold)
    fitted, _ = fit_models(
        inp["a"][train], inp["y"][train], cfg, inp["beta_column"], alpha
    )
    y = inp["y"][test]
    preds = {m: fitted[m].predict(inp["a"][test]) for m in MODELS}
    days = utc_day(inp["t"][test])
    per_day = [
        {"day": day, "model": "ridge"}
        | all_metrics(y[days == day], preds["ridge"][days == day], theta)
        for day in dict.fromkeys(days)
    ]
    overall = [
        {"rows": "holdout", "model": m} | all_metrics(y, preds[m], theta)
        for m in MODELS
    ]
    return {"n_train": int(train.sum()), "overall": overall, "per_day": per_day}


def clock_and_costs(inp, fold, cfg, alphas, theta, rng) -> dict:
    """Score ridge vs ridge + clock on the holdout, and their break-even cost."""
    pooled, _ = walk_forward_pair(
        inp["a"], inp["b"], inp["y"], inp["t"], [fold], cfg, inp["beta_column"], alphas
    )
    masks = regimes(pooled["t"])
    clock = {
        name: compare_pooled(pooled, masks[name], NW_LAG, N_BOOT, rng)
        for name in [NEAR, "  after hourly", "all"]
    }
    costs = {
        name: break_even(pooled["y"], pooled[key], pooled["t"], theta, N_BOOT, rng)
        for key, name in [("a", "ridge"), ("b", "ridge + clock")]
    }
    return {"clock": clock, "costs": costs, "pooled": pooled}


def size(rows, fold, cfg, alphas, rng) -> dict:
    """Score the |y5| forecast with and without the clock flag on the holdout."""
    inp = model_inputs(rows, "abs_y5")
    pooled, infos = walk_forward_pair(
        inp["a"], inp["b"], inp["y"], inp["t"], [fold], cfg, 0, alphas
    )
    near = after_boundary(pooled["t"])
    return {
        "all": compare_pooled(
            pooled, np.ones(len(near), dtype=bool), NW_LAG, N_BOOT, rng
        ),
        "near": compare_pooled(pooled, near, NW_LAG, N_BOOT, rng),
        "flag_bp": float(infos[0]["raw_coef"][-1]),
        "pooled": pooled,
    }


def markdown(results: dict, sizes: dict, rows, fold, thetas, commit: str) -> str:
    """Return reports/holdout.md."""
    ran = datetime.now(UTC).strftime("%d %b %Y %H:%M UTC")
    out = ["## Holdout: evaluated once\n"]
    out.append(
        f"Run {ran} on commit `{commit}`. Trained on all rows before "
        f"{us_label(fold.train_end_us)} (purge + embargo before the cutoff), "
        f"tested on {us_label(fold.test_start_us)} to {us_label(int(rows['t'][-1]))}. "
        "Features, alphas and θ frozen in config/ before this run.\n"
    )
    for h, res in results.items():
        out.append(f"### y{h} (θ = {thetas[h]:g} bp)\n")
        out.append(f"Training rows: {res['base']['n_train']:,}.\n")
        out += metric_table(res["base"]["overall"], "rows")
        out.append("\n**Ridge per UTC day**\n")
        out += metric_table(res["base"]["per_day"], "day")
        out.append(
            "\n**Clock: gain in R²_zero (percentage points), hour-block bands**\n"
        )
        out.append("| rows | n | gain [95% CI] |")
        out.append("|---|---|---|")
        for name, r in res["clock"].items():
            out.append(f"| {name.strip()} | {r['n']:,} | {ci(r['gain'])} |")
        out.append(
            "\n**Break-even round-trip cost (bp), trading the sign when |forecast| > θ**\n"
        )
        out.append("| model | trades | break-even [95% CI] |")
        out.append("|---|---|---|")
        for name, r in res["costs"].items():
            out.append(
                f"| {name} | {len(r['gross']):,} | {ci(r['break_even'], scale=1)} |"
            )
        out.append("")
    out.append("### |y5| and the clock flag\n")
    out.append(
        f"- MSE cut from the flag, all rows: {ci(sizes['all']['mse_cut'])} %; "
        f"near boundaries: {ci(sizes['near']['mse_cut'])} %."
    )
    out.append(f"- Flag coefficient: {sizes['flag_bp']:+.3f} bp of |y5|.")
    return "\n".join(out) + "\n"


def main() -> int:
    """Evaluate on the holdout once; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_holdout_arg(parser)
    args = parser.parse_args()
    if not args.holdout:
        print("Refusing: the holdout is evaluated once, with --holdout, at freeze.")
        return 2
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    cfg = config["validation"]
    horizons = config["horizons_s"]
    thetas = {h: config["theta_bp"][str(h)] for h in horizons}
    cutoff = load_period().cutoff_us
    rng = np.random.default_rng(SEED)

    rows = load_model_rows(
        data_dir, cutoff, horizons, FEATURES + VOL_FEATURES, holdout=True
    )
    if rows["t"][-1] < cutoff:
        raise SystemExit("no holdout rows: rebuild grid and features with --holdout")
    fold = holdout_fold(int(rows["t"][-1]) + 1, cutoff, config)

    results = {}
    for h in horizons:
        inp = model_inputs(rows, f"y{h}")
        alphas = ridge_alphas(config, f"y{h}")
        results[h] = {
            "base": baseline(inp, fold, cfg, alphas[0], thetas[h])
        } | clock_and_costs(inp, fold, cfg, alphas, thetas[h], rng)
    sizes = size(rows, fold, cfg, ridge_alphas(config, "abs_y5"), rng)

    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_DIR,
    ).stdout.strip()
    text = markdown(results, sizes, rows, fold, thetas, commit)
    (REPORTS_DIR / "holdout.md").write_text(text, encoding="utf-8")
    # The headline numbers, computed exactly as for the walk-forward column of
    # the notebook's overview table.
    pooled = {f"y{h}": results[h]["pooled"] for h in horizons}
    pooled["abs_y5"] = sizes["pooled"]
    named = {f"y{h}": thetas[h] for h in horizons}
    key = key_results(pooled, named, NW_LAG, N_BOOT, rng)
    (REPORTS_DIR / "holdout_key.json").write_text(json.dumps(key, indent=1) + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
