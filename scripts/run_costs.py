"""Break-even cost curve for the ridge and the ridge + clock forecasts.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/run_costs.py

Same walk-forward, rows and in-fold fitting as run_clock.py. Rule: trade the
sign of the forecast when |forecast| > theta (config theta_bp), hold h
seconds. Also checks the ridge forecast's calibration: mean actual move per
forecast decile. Writes reports/costs.md, reports/figures/cost_curve.png and
reports/figures/calibration.png.
"""

import os
import sys
from pathlib import Path

import numpy as np

from research import plots
from research.clock import model_inputs
from research.costs import break_even, forecast_deciles, net_per_trade
from research.data import REPORTS_DIR, US_PER_HOUR, load_model_rows, load_period
from research.features import FEATURES, VOL_FEATURES
from research.gaps import us_label
from research.models import walk_forward_pair
from research.report import ci
from research.settings import load_research_config, ridge_alphas
from research.validation import folds_from_config

COSTS_BP = np.linspace(0, 5, 51)  # round-trip cost per trade
N_BOOT = 1000
SEED = 13
# Own seed, so adding the calibration did not change the cost curve's draws.
CALIBRATION_SEED = 14
N_DECILES = 10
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


def costs_for(rows: dict, h: int, folds, cfg, theta, alphas, rng, cal_rng) -> dict:
    """Return trades and the break-even cost for both models at one horizon."""
    inp = model_inputs(rows, f"y{h}")
    pooled, _ = walk_forward_pair(
        inp["a"], inp["b"], inp["y"], inp["t"], folds, cfg, inp["beta_column"], alphas
    )
    test_hours = len(np.unique(pooled["t"] // US_PER_HOUR))
    out = {"n_test": len(pooled["y"]), "test_hours": test_hours}
    out["calibration"] = forecast_deciles(
        pooled["y"], pooled["a"], pooled["t"], N_DECILES, N_BOOT, cal_rng
    )
    for key, name in MODELS.items():
        result = break_even(pooled["y"], pooled[key], pooled["t"], theta, N_BOOT, rng)
        gross = result["gross"]
        out[name] = {
            "n": len(gross),
            "per_hour": len(gross) / test_hours,
            "hit_rate": float(np.mean(gross > 0)) if len(gross) else np.nan,
            "break_even": result["break_even"],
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
            out.append(
                f"| y{h} | {thetas[h]:g} | {name} | {r['n']:,} of {res['n_test']:,} "
                f"| {r['per_hour']:.0f} | {r['hit_rate']:.3f} "
                f"| {ci(r['break_even'], scale=1, digits=3)} |"
            )
    out.append(
        "\nThe net curve is a straight line, mean gross per trade minus the "
        "cost, so the break-even cost is the mean gross PnL per trade.\n"
    )
    out.append("![Break-even cost curve](reports/figures/cost_curve.png)\n")
    out.append("### Calibration of the ridge forecast\n")
    out.append(
        "Test seconds sorted into ten equal groups by the ridge forecast; for each, "
        "the mean forecast and the mean move that followed (95% band, whole "
        "hours resampled). Equal values mean the forecast's size can be taken "
        "at face value.\n"
    )
    for h, res in results.items():
        c = res["calibration"]
        mean, lo, hi = c["actual"]
        out.append(f"\n**y{h}** (θ = {thetas[h]:g} bp)\n")
        out.append(
            "| decile | seconds | mean forecast (bp) | mean actual (bp) [95% CI] |"
        )
        out.append("|---|---|---|---|")
        for k in range(len(mean)):
            out.append(
                f"| {k + 1} | {c['n'][k]:,} | {c['forecast'][k]:+.3f} "
                f"| {mean[k]:+.3f} [{lo[k]:+.3f}, {hi[k]:+.3f}] |"
            )
    out.append("\n![Calibration](reports/figures/calibration.png)\n")
    return "\n".join(out) + "\n"


def main() -> int:
    """Run the cost curve; return the exit code."""
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    cfg = config["validation"]
    horizons = config["horizons_s"]
    thetas = {h: config["theta_bp"][str(h)] for h in horizons}
    rng = np.random.default_rng(SEED)
    cal_rng = np.random.default_rng(CALIBRATION_SEED)

    rows = load_model_rows(
        data_dir, load_period().cutoff_us, horizons, FEATURES + VOL_FEATURES
    )
    folds = folds_from_config(rows["t"], config)
    results = {
        h: costs_for(
            rows, h, folds, cfg, thetas[h], ridge_alphas(config, f"y{h}"), rng, cal_rng
        )
        for h in horizons
    }
    curves = {
        f"y{h} (θ = {thetas[h]:g} bp)": {
            name: (res[name]["net"], res[name]["break_even"], res[name]["n"])
            for name in MODELS.values()
        }
        for h, res in results.items()
    }
    plots.cost_curve(COSTS_BP, curves).savefig(
        REPORTS_DIR / "figures" / "cost_curve.png", dpi=110
    )
    plots.calibration(
        {f"y{h}": res["calibration"] for h, res in results.items()},
        {f"y{h}": thetas[h] for h in horizons},
    ).savefig(REPORTS_DIR / "figures" / "calibration.png", dpi=110)
    text = markdown(results, rows, folds, thetas)
    (REPORTS_DIR / "costs.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
