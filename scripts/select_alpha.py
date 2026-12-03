"""Pick one ridge alpha per target and model on the whole validation period.

    systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \\
        uv run python scripts/select_alpha.py

For every alpha in the config grid, run the full walk-forward (same folds,
in-fold winsor bounds and scaler) and pool the out-of-sample squared errors
of all test folds. The alpha with the lowest pooled MSE wins, separately for
each target (y5, y30, |y5|) and model (base, clock). Pre-holdout data only:
the walk-forward test folds are the validation set, the holdout stays the
test. Prints the [ridge_alpha] block to paste into config/research.toml and
writes reports/alpha.md.
"""

import argparse
import os
import sys
from pathlib import Path

import numpy as np

from research.clock import TARGETS, model_inputs
from research.data import REPORTS_DIR, load_model_rows, load_period
from research.features import FEATURES, VOL_FEATURES
from research.models import walk_forward_pair
from research.settings import load_research_config, ridge_alpha
from research.validation import walk_forward_folds

MODELS = {"a": "base", "b": "clock"}


def mse_by_alpha(inputs: dict, folds, cfg) -> dict[str, list[float]]:
    """Return the pooled walk-forward MSE at every grid alpha, per model."""
    out = {name: [] for name in MODELS.values()}
    for alpha in cfg["alpha_grid"]:
        pooled, _ = walk_forward_pair(
            inputs["a"],
            inputs["b"],
            inputs["y"],
            inputs["t"],
            folds,
            cfg,
            inputs["beta_column"],
            (alpha, alpha),
        )
        for key, name in MODELS.items():
            out[name].append(float(np.mean((pooled["y"] - pooled[key]) ** 2)))
    return out


def markdown(curves: dict, chosen: dict, cfg: dict, n_folds: int) -> str:
    """Return reports/alpha.md: the MSE curves relative to each minimum."""
    grid = cfg["alpha_grid"]
    out = ["## Ridge alpha, one per target and model\n"]
    out.append(
        f"Pooled out-of-sample MSE over all {n_folds} walk-forward test folds "
        "(pre-holdout), per alpha, shown as % above that model's minimum; "
        "**bold** is the chosen alpha. Winsor bounds and scaler stay in-fold. "
        "The choice uses the folds the results are reported on, so those "
        "results are very slightly optimistic; the holdout is the clean test.\n"
    )
    out.append("| target | model | " + " | ".join(f"{a:g}" for a in grid) + " |")
    out.append("|---|---|" + "---|" * len(grid))
    for target, by_model in curves.items():
        for model, mse in by_model.items():
            best = min(mse)
            cells = [
                f"**{100 * (m / best - 1):.3f}**"
                if a == chosen[target][model]
                else f"{100 * (m / best - 1):.3f}"
                for a, m in zip(grid, mse, strict=True)
            ]
            out.append(f"| {target} | {model} | " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def main() -> int:
    """Pick the alphas; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit with an error if the chosen alphas differ from the config",
    )
    args = parser.parse_args()
    data_dir = Path(os.environ["DATA_DIR"]).expanduser()
    config = load_research_config()
    cfg = config["validation"]
    rows = load_model_rows(
        data_dir, load_period().cutoff_us, config["horizons_s"], FEATURES + VOL_FEATURES
    )
    folds = walk_forward_folds(
        int(rows["t"][0]),
        int(rows["t"][-1]) + 1,
        cfg["min_train_h"] * 3600,
        cfg["test_fold_h"] * 3600,
        cfg["min_test_h"] * 3600,
        cfg["purge_s"] + cfg["embargo_s"],
    )
    curves, chosen = {}, {}
    for target in TARGETS:
        curves[target] = mse_by_alpha(model_inputs(rows, target), folds, cfg)
        chosen[target] = {
            model: cfg["alpha_grid"][int(np.argmin(mse))]
            for model, mse in curves[target].items()
        }
        print(f"  {target} done", flush=True)
    text = markdown(curves, chosen, cfg, len(folds))
    (REPORTS_DIR / "alpha.md").write_text(text, encoding="utf-8")
    print(text)
    print("[ridge_alpha]")
    for target, by_model in chosen.items():
        print(
            f"{target} = {{ base = {by_model['base']:g}, clock = {by_model['clock']:g} }}"
        )
    differ = [
        f"{target} {model}: config {ridge_alpha(config, target, model):g}, "
        f"chosen {alpha:g}"
        for target, by_model in chosen.items()
        for model, alpha in by_model.items()
        if alpha != ridge_alpha(config, target, model)
    ]
    if differ:
        print(
            "Chosen alphas differ from config/research.toml:\n  " + "\n  ".join(differ)
        )
        return 1 if args.check else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
