"""Research settings from config/research.toml: horizons and window lengths.

The gap mask's feature window is derived from the feature lookbacks listed in
the config, so a feature with a longer lookback widens the mask automatically.
"""

import tomllib
from pathlib import Path

from research.data import REPO_DIR

RESEARCH_CONFIG = REPO_DIR / "config" / "research.toml"


def load_research_config(path: Path = RESEARCH_CONFIG) -> dict:
    """Read config/research.toml."""
    with open(path, "rb") as f:
        return tomllib.load(f)


def feature_window_s(config: dict) -> int:
    """Return the mask's feature window: the longest lookback, at least the floor."""
    lookbacks = config.get("feature_lookback_s", {}).values()
    return max([config["min_feature_window_s"], *lookbacks])


def label_window_s(config: dict) -> int:
    """Return the mask's label window: the longest target horizon."""
    return max(config["horizons_s"])


def check_lookbacks(lookbacks_s: dict[str, int], window_s: int) -> None:
    """Raise if any feature looks back further than the mask's feature window.

    Such a feature would read data across a gap that the mask did not drop.
    """
    too_long = {name: s for name, s in lookbacks_s.items() if s > window_s}
    if too_long:
        raise ValueError(
            f"feature lookback exceeds the {window_s} s mask window: {too_long}; "
            "list it under [feature_lookback_s] in config/research.toml"
        )


def ridge_alpha(config: dict, target: str, model: str) -> float:
    """Return the ridge alpha for a target ('y5', 'y30', 'abs_y5') and model.

    model is 'base' or 'clock'. The values are chosen by
    scripts/select_alpha.py and written into config/research.toml by hand.
    """
    return float(config["ridge_alpha"][target][model])


def ridge_alphas(config: dict, target: str) -> tuple[float, float]:
    """Return the (base, clock) ridge alphas for one target."""
    return ridge_alpha(config, target, "base"), ridge_alpha(config, target, "clock")
