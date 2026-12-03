"""Tests on forecast losses: Diebold-Mariano with Newey-West, and an hour-block
bootstrap for ratios of sums. Pure numpy.
"""

import math

import numpy as np


def newey_west_test(d: np.ndarray, lag: int) -> dict:
    """Return the mean of d, its Newey-West standard error, t and two-sided p.

    Used for Diebold-Mariano: d is the loss difference per row, in time
    order. Overlapping labels (y5 shares 4 of 5 seconds with its neighbour)
    make d autocorrelated, so the variance adds Bartlett-weighted
    autocovariances up to lag.
    """
    n = len(d)
    centred = d - d.mean()
    variance = centred @ centred / n
    for k in range(1, lag + 1):
        weight = 1 - k / (lag + 1)
        variance += 2 * weight * (centred[k:] @ centred[:-k]) / n
    se = math.sqrt(variance / n)
    t = float(d.mean() / se)
    return {"mean": float(d.mean()), "se": se, "t": t, "p": math.erfc(abs(t) / 2**0.5)}


def block_bootstrap_ratio(
    numerator: np.ndarray,
    denominator: np.ndarray,
    block: np.ndarray,
    n_boot: int,
    rng: np.random.Generator,
) -> tuple[float, float, float]:
    """Return sum(numerator) / sum(denominator) with a 95% band.

    Resamples whole blocks (UTC hours): rows inside an hour are dependent,
    hours nearly are not. A mean is the ratio with a denominator of ones.
    No rows (e.g. a rule that never trades) gives NaN.
    """
    if len(numerator) == 0:
        return float("nan"), float("nan"), float("nan")
    _, index = np.unique(block, return_inverse=True)
    n_blocks = int(index.max()) + 1
    num = np.bincount(index, weights=numerator, minlength=n_blocks)
    den = np.bincount(index, weights=denominator, minlength=n_blocks)
    weights = np.stack(
        [
            np.bincount(rng.integers(0, n_blocks, n_blocks), minlength=n_blocks)
            for _ in range(n_boot)
        ]
    )
    draws = (weights @ num) / (weights @ den)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return float(num.sum() / den.sum()), float(lo), float(hi)
