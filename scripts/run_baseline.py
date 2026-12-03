"""Walk-forward baseline: zero, naive perp-beta and ridge, for y5 and y30.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/run_baseline.py

Needs grid_1s.parquet and features_1s.parquet (pre-cutoff only). Writes
reports/baseline.md and reports/figures/baseline_folds.png.
"""

import os
import sys
from pathlib import Path

import numpy as np

from research import plots
from research.data import REPORTS_DIR, load_model_rows, load_period
from research.features import FEATURES
from research.gaps import us_label
from research.metrics import all_metrics, directional_accuracy
from research.models import fit_models
from research.report import fmt, metric_table, utc_day
from research.settings import load_research_config, ridge_alpha
from research.validation import folds_from_config, split

MODELS = ["zero", "naive perp beta", "ridge"]  # names as in fit_models


def evaluate(
    rows: dict, h: int, folds, cfg, theta: float, theta_range: list, alpha: float
) -> dict:
    """Run the walk-forward for one horizon; return per-fold and pooled results."""
    has_y = np.isfinite(rows[h])
    t, x, y = rows["t"][has_y], rows["x"][has_y], rows[h][has_y]
    per_fold, infos = [], []
    pooled = {m: [] for m in MODELS}
    pooled_y, pooled_t = [], []
    for fold in folds:
        train, test = split(t, fold)
        if not test.any():
            continue
        fitted, info = fit_models(
            x[train], y[train], cfg, FEATURES.index("perp_ret_1s"), alpha
        )
        preds = {name: model.predict(x[test]) for name, model in fitted.items()}
        infos.append(info | {"fold": fold, "n_train": int(train.sum())})
        for m in MODELS:
            per_fold.append(
                {"fold": fold.index, "model": m} | all_metrics(y[test], preds[m], theta)
            )
            pooled[m].append(preds[m])
        pooled_y.append(y[test])
        pooled_t.append(t[test])
    y_all, t_all = np.concatenate(pooled_y), np.concatenate(pooled_t)
    pred_all = {m: np.concatenate(p) for m, p in pooled.items()}
    overall = {m: all_metrics(y_all, pred_all[m], theta) for m in MODELS}
    days = utc_day(t_all)
    per_day = []
    for day in dict.fromkeys(days):
        rows_day = days == day
        for m in MODELS:
            per_day.append(
                {"day": day, "model": m}
                | all_metrics(y_all[rows_day], pred_all[m][rows_day], theta)
            )
    sensitivity = {
        m: {th: directional_accuracy(y_all, pred_all[m], th) for th in theta_range}
        for m in MODELS[1:]
    }
    return {
        "per_fold": per_fold,
        "overall": overall,
        "per_day": per_day,
        "infos": infos,
        "sensitivity": sensitivity,
    }


def markdown(results: dict, folds, rows: dict, config: dict, alphas: dict) -> str:
    """Return reports/baseline.md."""
    cfg = config["validation"]
    thetas = {h: config["theta_bp"][str(h)] for h in config["horizons_s"]}
    out = ["## Baseline (walk-forward, pre-holdout)\n"]
    out.append(
        f"{len(rows['t']):,} usable grid points of {rows['n_grid']:,} "
        f"(kept by the gap mask, all features present), "
        f"{us_label(int(rows['t'][0]))} to {us_label(int(rows['t'][-1]))}. "
        f"Expanding window: first test fold after {cfg['min_train_h']} h, "
        f"test folds of {cfg['test_fold_h']} h, gap {cfg['purge_s']} s purge + "
        f"{cfg['embargo_s']} s embargo. Ridge on {len(FEATURES)} standardised "
        f"features; scaler, winsor bounds ({cfg['winsor_quantiles'][0]:.1%} / "
        f"{cfg['winsor_quantiles'][1]:.1%}) and beta fitted in each fold; one "
        "ridge alpha per horizon (reports/alpha.md): "
        + ", ".join(f"y{h} {a:g}" for h, a in alphas.items())
        + ". "
        "Metrics on raw y, out of sample only. Preliminary: rerun at freeze.\n"
    )
    out.append("| fold | train until | test from | test to |")
    out.append("|---|---|---|---|")
    for f in folds:
        out.append(
            f"| {f.index} | {us_label(f.train_end_us)} | {us_label(f.test_start_us)} "
            f"| {us_label(f.test_end_us)} |"
        )
    for h, res in results.items():
        out.append(f"\n### y{h} (θ = {thetas[h]:g} bp)\n")
        out.append("**All test folds pooled**\n")
        pooled = [{"all": "all", "model": m} | res["overall"][m] for m in MODELS]
        out += metric_table(pooled, "all")
        out.append("\n**Per fold**\n")
        out += metric_table(res["per_fold"], "fold")
        out.append("\n**Per day**\n")
        out += metric_table(res["per_day"], "day")
        out.append("\n**Directional accuracy by θ (pooled)**\n")
        ths = config["theta_range_bp"][str(h)]
        out.append("| model | " + " | ".join(f"θ={th:g} bp" for th in ths) + " |")
        out.append("|---" * (len(ths) + 1) + "|")
        for m, by_theta in res["sensitivity"].items():
            cells = " | ".join(f"{fmt(a, 3)} ({n:,})" for a, n in by_theta.values())
            out.append(f"| {m} | {cells} |")
        out.append("\n**Ridge per fold: naive beta, standardised coefficients**\n")
        out.append(
            "| feature | "
            + " | ".join(f"fold {i['fold'].index}" for i in res["infos"])
            + " |"
        )
        out.append("|---" * (len(res["infos"]) + 1) + "|")
        out.append(
            "| naive beta | "
            + " | ".join(f"{i['beta']:.3f}" for i in res["infos"])
            + " |"
        )
        for j, name in enumerate(FEATURES):
            out.append(
                f"| {name} | "
                + " | ".join(f"{i['coef'][j]:+.3f}" for i in res["infos"])
                + " |"
            )
    out.append("\n![Baseline per fold](reports/figures/baseline_folds.png)\n")
    return "\n".join(out) + "\n"


def main() -> int:
    """Run the baseline; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    cfg = config["validation"]
    horizons = config["horizons_s"]
    thetas = {h: config["theta_bp"][str(h)] for h in horizons}

    rows = load_model_rows(data_dir, load_period().cutoff_us, horizons, FEATURES)
    folds = folds_from_config(rows["t"], config)
    alphas = {h: ridge_alpha(config, f"y{h}", "base") for h in horizons}
    results = {
        h: evaluate(
            rows, h, folds, cfg, thetas[h], config["theta_range_bp"][str(h)], alphas[h]
        )
        for h in horizons
    }
    fig = plots.baseline_folds(
        {h: r["per_fold"] for h, r in results.items()}, MODELS[1:]
    )
    fig.savefig(REPORTS_DIR / "figures" / "baseline_folds.png", dpi=110)
    text = markdown(results, folds, rows, config, alphas)
    (REPORTS_DIR / "baseline.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
