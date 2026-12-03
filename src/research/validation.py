"""Walk-forward folds on pre-holdout data, with purge and embargo.

Expanding window: each test fold is a fixed block of time, and the model is
trained on everything before it, minus a gap. The gap is the purge (the
longest label window: a training label must end before the test fold
starts) plus the embargo (extra margin, since targets stay slightly
autocorrelated past the label window).
"""

from dataclasses import dataclass

import numpy as np

from research.grid import US_PER_S


@dataclass(frozen=True)
class Fold:
    """One walk-forward fold; train rows have t < train_end_us."""

    index: int
    train_end_us: int
    test_start_us: int
    test_end_us: int


def walk_forward_folds(
    start_us: int,
    end_us: int,
    min_train_s: int,
    test_s: int,
    min_test_s: int,
    gap_s: int,
) -> list[Fold]:
    """Return consecutive test folds after an initial training stretch.

    A final fold shorter than min_test_s is dropped rather than reported.
    """
    folds = []
    test_start = start_us + min_train_s * US_PER_S
    while end_us - test_start >= min_test_s * US_PER_S:
        test_end = min(test_start + test_s * US_PER_S, end_us)
        folds.append(
            Fold(len(folds), test_start - gap_s * US_PER_S, test_start, test_end)
        )
        test_start = test_end
    return folds


def split(t_us: np.ndarray, fold: Fold) -> tuple[np.ndarray, np.ndarray]:
    """Return boolean (train, test) masks for one fold."""
    train = t_us < fold.train_end_us
    test = (t_us >= fold.test_start_us) & (t_us < fold.test_end_us)
    return train, test


def refuse_holdout(t_us: np.ndarray, cutoff_us: int) -> None:
    """Raise if any row is at or after the holdout cutoff."""
    if len(t_us) and t_us.max() >= cutoff_us:
        raise ValueError("holdout rows in the modelling data")


def gap_s(config: dict) -> int:
    """Return purge + embargo in seconds; refuse a purge shorter than a label.

    A training label must end before the test period starts, so the purge
    must cover the longest horizon.
    """
    cfg = config["validation"]
    if cfg["purge_s"] < max(config["horizons_s"]):
        raise ValueError("purge shorter than the longest label window")
    return cfg["purge_s"] + cfg["embargo_s"]


def holdout_fold(end_us: int, cutoff_us: int, config: dict) -> Fold:
    """Return the single final fold: train before the cutoff, test the holdout.

    Training rows stop purge + embargo before the cutoff, so no training
    label reaches into the holdout (the same gap as every walk-forward fold).
    """
    return Fold(0, cutoff_us - gap_s(config) * US_PER_S, cutoff_us, end_us)


def folds_from_config(t_us: np.ndarray, config: dict) -> list[Fold]:
    """Return the walk-forward folds over the rows' time span, from the config."""
    cfg = config["validation"]
    return walk_forward_folds(
        int(t_us[0]),
        int(t_us[-1]) + 1,
        cfg["min_train_h"] * 3600,
        cfg["test_fold_h"] * 3600,
        cfg["min_test_h"] * 3600,
        gap_s(config),
    )
