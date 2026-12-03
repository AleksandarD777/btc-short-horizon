"""Tests on forecast losses: Diebold-Mariano with Newey-West, and an hour-block
bootstrap for ratios of sums. Pure numpy.
"""

import math

import numpy as np

from research.grid import US_PER_HOUR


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
    """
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


def compare_losses(y, pred_a, pred_b, t_us, lag, n_boot, rng) -> dict:
    """Compare two forecasts of y on the same rows; positive favours b.

    gain = R²_zero(b) - R²_zero(a) = sum(d) / sum(y²), with d = e_a² - e_b²;
    mse_cut = sum(d) / sum(e_a²). Both with 1 h block bootstrap bands.
    dm: Diebold-Mariano, a Newey-West test (at lag) that mean(d) = 0.
    """
    d = (y - pred_a) ** 2 - (y - pred_b) ** 2
    hours = t_us // US_PER_HOUR
    return {
        "n": len(y),
        "gain": block_bootstrap_ratio(d, y**2, hours, n_boot, rng),
        "mse_cut": block_bootstrap_ratio(d, (y - pred_a) ** 2, hours, n_boot, rng),
        "dm": newey_west_test(d, lag) if len(d) > lag else None,
    }


def compare_pooled(pooled: dict, rows: np.ndarray, lag: int, n_boot: int, rng) -> dict:
    """Compare the pooled base ("a") and clock ("b") forecasts on some rows."""
    return compare_losses(
        pooled["y"][rows],
        pooled["a"][rows],
        pooled["b"][rows],
        pooled["t"][rows],
        lag,
        n_boot,
        rng,
    )
