"""Forecast metrics, all on raw (not winsorised) y in bp."""

import numpy as np


def r2_zero(y: np.ndarray, y_hat: np.ndarray) -> float:
    """Return 1 - SSE / sum(y²): skill against forecasting zero (can be < 0)."""
    return float(1 - np.sum((y - y_hat) ** 2) / np.sum(y**2))


def rmse(y: np.ndarray, y_hat: np.ndarray) -> float:
    """Return the root mean squared error in bp."""
    return float(np.sqrt(np.mean((y - y_hat) ** 2)))


def average_ranks(x: np.ndarray) -> np.ndarray:
    """Return ranks 1..n, with tied values sharing their average rank."""
    order = np.argsort(x, kind="stable")
    sorted_x = x[order]
    # Start index of each run of equal values, and the run lengths.
    starts = np.flatnonzero(np.r_[True, sorted_x[1:] != sorted_x[:-1]])
    lengths = np.diff(np.r_[starts, len(x)])
    run_ranks = starts + (lengths + 1) / 2  # average of ranks start+1..start+len
    ranks = np.empty(len(x))
    ranks[order] = np.repeat(run_ranks, lengths)
    return ranks


def ic(y: np.ndarray, y_hat: np.ndarray, rank: bool = False) -> float:
    """Return the Pearson (or Spearman, rank=True) correlation; NaN if constant."""
    if np.std(y_hat) == 0:
        return float("nan")
    if rank:
        y, y_hat = average_ranks(y), average_ranks(y_hat)
    return float(np.corrcoef(y, y_hat)[0, 1])


def directional_accuracy(y: np.ndarray, y_hat: np.ndarray, theta_bp: float):
    """Return (share with the right sign among |y| > theta, rows counted).

    A forecast of exactly 0 makes no call and counts as a coin flip (0.5), so
    every model is scored on the same rows. A model that never makes a call
    (the zero forecast) scores NaN.
    """
    rows = np.abs(y) > theta_bp
    if not rows.any() or not np.any(y_hat[rows]):
        return float("nan"), int(rows.sum())
    right = np.sign(y_hat[rows]) == np.sign(y[rows])
    score = np.where(y_hat[rows] == 0, 0.5, right.astype(float))
    return float(score.mean()), int(rows.sum())


def all_metrics(y: np.ndarray, y_hat: np.ndarray, theta_bp: float) -> dict:
    """Return the standard metric set for one horizon and one set of rows."""
    accuracy, n_dir = directional_accuracy(y, y_hat, theta_bp)
    return {
        "n": len(y),
        "r2_zero": r2_zero(y, y_hat),
        "ic": ic(y, y_hat),
        "ic_spearman": ic(y, y_hat, rank=True),
        "dir_acc": accuracy,
        "n_dir": n_dir,
        "rmse": rmse(y, y_hat),
    }
