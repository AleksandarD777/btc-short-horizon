"""Break-even cost curve for the ridge and the ridge + clock forecasts.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/run_costs.py

Same walk-forward, rows and in-fold fitting as run_clock.py. Rule: trade the
sign of the forecast when |forecast| > theta (config theta_bp), hold h
seconds. Writes reports/costs.md and reports/figures/cost_curve.png.
"""

import os
import sys
from pathlib import Path

import numpy as np

from research import plots
from research.clock import model_inputs
from research.costs import net_per_trade, trade_gross_bp
from research.data import REPO_DIR, US_PER_HOUR, load_model_rows, load_period
from research.features import FEATURES, VOL_FEATURES
from research.gaps import us_label
from research.models import walk_forward_pair
from research.settings import load_research_config, ridge_alpha
from research.stats import block_bootstrap_ratio
from research.validation import walk_forward_folds

COSTS_BP = np.linspace(0, 5, 51)  # round-trip cost per trade
N_BOOT = 1000
SEED = 13
MODELS = {"a": "ridge", "b": "ridge + clock"}

ASSUMPTIONS = [
    (
        "Enter at the spot mid at t, exit at the mid at t + h: no latency and no "
        "slippage beyond the cost. The baseline loses most of its skill when its "
        "features are 1 s late, so this is the best case."
    ),
    (
        "Cost is the whole round trip (spread crossed twice plus fees), in bp of "
        "the mid, the same for every trade; no market impact."
    ),
    (
        "Every test second with |forecast| > θ is one trade of one unit. Trades "
        "overlap (a new one can start every second while older ones are open); "
        "there is no position or capital limit."
    ),
    "Gross PnL per trade = sign(forecast) × y_h, the log mid return in bp.",
    (
        "Out-of-sample test folds only, pre-holdout; ridge refitted in each fold "
        "exactly as in the baseline, with the alphas from reports/alpha.md. θ fixed "
        "from config, not tuned on this curve."
    ),
]


def costs_for(rows: dict, h: int, folds, cfg, theta, alphas, rng) -> dict:
    """Return trades and the break-even cost for both models at one horizon."""
    inp = model_inputs(rows, f"y{h}")
    pooled, _ = walk_forward_pair(
        inp["a"], inp["b"], inp["y"], inp["t"], folds, cfg, inp["beta_column"], alphas
    )
    test_hours = len(np.unique(pooled["t"] // US_PER_HOUR))
    out = {"n_test": len(pooled["y"]), "test_hours": test_hours}
    for key, name in MODELS.items():
        trades = np.abs(pooled[key]) > theta
        gross = trade_gross_bp(pooled["y"], pooled[key], theta)
        hours = pooled["t"][trades] // US_PER_HOUR
        out[name] = {
            "n": len(gross),
            "per_hour": len(gross) / test_hours,
            "hit_rate": float(np.mean(gross > 0)),
            "break_even": block_bootstrap_ratio(
                gross, np.ones(len(gross)), hours, N_BOOT, rng
            ),
            "net": net_per_trade(gross, COSTS_BP),
        }
    return out


def markdown(results: dict, rows: dict, folds, thetas: dict) -> str:
    """Return reports/costs.md."""
    out = ["## Break-even cost curve\n"]
    out.append(
        f"Rule: trade the sign of the forecast when |forecast| > θ, hold for the "
        f"horizon. Test rows from {len(folds)} walk-forward folds, "
        f"{us_label(int(rows['t'][0]))} to {us_label(int(rows['t'][-1]))} "
        "(first 12 h are training only). Preliminary: rerun at freeze.\n"
    )
    out.append("**Assumptions**\n")
    out += [f"- {a}" for a in ASSUMPTIONS]
    out.append(
        "\n| horizon | θ (bp) | model | trades | trades per test hour | hit rate "
        "| break-even round-trip cost (bp) [95% CI, hour blocks] |"
    )
    out.append("|---|---|---|---|---|---|---|")
    for h, res in results.items():
        for name in MODELS.values():
            r = res[name]
            be, lo, hi = r["break_even"]
            out.append(
                f"| y{h} | {thetas[h]:g} | {name} | {r['n']:,} of {res['n_test']:,} "
                f"| {r['per_hour']:.0f} | {r['hit_rate']:.3f} "
                f"| {be:.3f} [{lo:.3f}, {hi:.3f}] |"
            )
    out.append(
        "\nThe net curve is a straight line, mean gross per trade minus the "
        "cost, so the break-even cost is the mean gross PnL per trade.\n"
    )
    out.append("![Break-even cost curve](reports/figures/cost_curve.png)\n")
    return "\n".join(out) + "\n"


def main() -> int:
    """Run the cost curve; return the exit code."""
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
    alphas = {
        h: (
            ridge_alpha(config, f"y{h}", "base"),
            ridge_alpha(config, f"y{h}", "clock"),
        )
        for h in horizons
    }
    results = {
        h: costs_for(rows, h, folds, cfg, thetas[h], alphas[h], rng) for h in horizons
    }
    curves = {
        f"y{h} (θ = {thetas[h]:g} bp)": {
            name: (res[name]["net"], res[name]["break_even"], res[name]["n"])
            for name in MODELS.values()
        }
        for h, res in results.items()
    }
    plots.cost_curve(COSTS_BP, curves).savefig(
        REPO_DIR / "reports" / "figures" / "cost_curve.png", dpi=110
    )
    text = markdown(results, rows, folds, thetas)
    (REPO_DIR / "reports" / "costs.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
