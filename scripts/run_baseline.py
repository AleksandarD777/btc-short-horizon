"""Walk-forward baseline: zero, naive perp-beta and ridge, for y5 and y30.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/run_baseline.py

Needs grid_1s.parquet and features_1s.parquet (pre-cutoff only). Writes
reports/baseline.md and reports/figures/baseline_folds.png.
"""

import math
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from research import plots
from research.data import REPO_DIR, load_period
from research.features import FEATURES
from research.gaps import us_label
from research.metrics import all_metrics, directional_accuracy
from research.models import fit_models
from research.settings import label_window_s, load_research_config
from research.validation import refuse_holdout, split, walk_forward_folds

MODELS = ["zero", "naive perp beta", "ridge"]  # names as in fit_models


def load_rows(data_dir: Path, cutoff_us: int, horizons: list[int]) -> dict:
    """Return t, the targets and the feature matrix for usable grid rows."""
    grid = pq.read_table(data_dir / "derived" / "grid_1s.parquet")
    feats = pq.read_table(data_dir / "derived" / "features_1s.parquet")
    t = grid["t"].to_numpy()
    if not np.array_equal(t, feats["t"].to_numpy()):
        raise SystemExit("grid and features are out of step; rebuild features")
    refuse_holdout(t, cutoff_us)
    x = np.column_stack([feats[f].to_numpy() for f in FEATURES])
    # Usable: kept by the gap mask and every feature present. Targets can
    # still be NaN at the end of the data; that is handled per horizon.
    usable = grid["keep"].to_numpy() & np.isfinite(x).all(axis=1)
    rows = {"t": t[usable], "x": x[usable], "n_grid": len(t)}
    for h in horizons:
        rows[h] = grid[f"y{h}"].to_numpy()[usable]
    return rows


def utc_day(t_us: np.ndarray) -> np.ndarray:
    """Return the UTC date of each timestamp as 'DD Mon'."""
    days = t_us // 86_400_000_000
    labels = {
        d: datetime.fromtimestamp(d * 86400, tz=UTC).strftime("%d %b")
        for d in np.unique(days)
    }
    return np.array([labels[d] for d in days])


def evaluate(rows: dict, h: int, folds, cfg, theta: float, gap_us: int) -> dict:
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
            x[train], y[train], t[train], cfg, gap_us, FEATURES.index("perp_ret_1s")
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
        m: {
            th: directional_accuracy(y_all, pred_all[m], th)
            for th in cfg_theta_range(h)
        }
        for m in MODELS[1:]
    }
    return {
        "per_fold": per_fold,
        "overall": overall,
        "per_day": per_day,
        "infos": infos,
        "sensitivity": sensitivity,
    }


def cfg_theta_range(h: int) -> list[float]:
    """Return the theta sensitivity range for one horizon from the config."""
    return load_research_config()["theta_range_bp"][str(h)]


def fmt(value: float, digits: int = 4) -> str:
    """Format a metric; NaN shows as '-'."""
    return "-" if math.isnan(value) else f"{value:.{digits}f}"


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


def markdown(results: dict, folds, rows: dict, cfg: dict, thetas: dict) -> str:
    """Return reports/baseline.md."""
    out = ["## Baseline (walk-forward, pre-holdout)\n"]
    out.append(
        f"{len(rows['t']):,} usable grid points of {rows['n_grid']:,} "
        f"(kept by the gap mask, all features present), "
        f"{us_label(int(rows['t'][0]))} to {us_label(int(rows['t'][-1]))}. "
        f"Expanding window: first test fold after {cfg['min_train_h']} h, "
        f"test folds of {cfg['test_fold_h']} h, gap {cfg['purge_s']} s purge + "
        f"{cfg['embargo_s']} s embargo. Ridge on {len(FEATURES)} standardised "
        f"features; scaler, winsor bounds ({cfg['winsor_quantiles'][0]:.1%} / "
        f"{cfg['winsor_quantiles'][1]:.1%}), alpha and beta fitted in each fold. "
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
        ths = cfg_theta_range(h)
        out.append("| model | " + " | ".join(f"θ={th:g} bp" for th in ths) + " |")
        out.append("|---" * (len(ths) + 1) + "|")
        for m, by_theta in res["sensitivity"].items():
            cells = " | ".join(f"{fmt(a, 3)} ({n:,})" for a, n in by_theta.values())
            out.append(f"| {m} | {cells} |")
        out.append(
            "\n**Ridge per fold: alpha, naive beta, standardised coefficients**\n"
        )
        out.append(
            "| feature | "
            + " | ".join(f"fold {i['fold'].index}" for i in res["infos"])
            + " |"
        )
        out.append("|---" * (len(res["infos"]) + 1) + "|")
        out.append(
            "| alpha | " + " | ".join(f"{i['alpha']:g}" for i in res["infos"]) + " |"
        )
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
    if cfg["purge_s"] < label_window_s(config):
        raise SystemExit("purge shorter than the longest label window")
    gap_s = cfg["purge_s"] + cfg["embargo_s"]

    rows = load_rows(data_dir, load_period().cutoff_us, horizons)
    folds = walk_forward_folds(
        int(rows["t"][0]),
        int(rows["t"][-1]) + 1,
        cfg["min_train_h"] * 3600,
        cfg["test_fold_h"] * 3600,
        cfg["min_test_h"] * 3600,
        gap_s,
    )
    results = {
        h: evaluate(rows, h, folds, cfg, thetas[h], gap_s * 1_000_000) for h in horizons
    }
    fig = plots.baseline_folds(
        {h: r["per_fold"] for h, r in results.items()}, MODELS[1:]
    )
    fig.savefig(REPO_DIR / "reports" / "figures" / "baseline_folds.png", dpi=110)
    text = markdown(results, folds, rows, cfg, thetas)
    (REPO_DIR / "reports" / "baseline.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
