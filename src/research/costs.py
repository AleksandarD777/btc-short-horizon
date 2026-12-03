"""Break-even cost curve: trade the sign of a forecast when it is big enough.

A deliberately simple trading rule, to put the forecast in cost terms:
at every test second where |forecast| > theta, take one unit in the
forecast's direction at the mid and close it at the mid h seconds later.
Pure numpy.
"""

import numpy as np

from research.grid import US_PER_HOUR
from research.stats import block_bootstrap_ratio


def trade_gross_bp(y: np.ndarray, y_hat: np.ndarray, theta_bp: float) -> np.ndarray:
    """Return the gross PnL (bp) of every trade: sign(forecast) * realised y.

    Only rows with |forecast| > theta trade; the rest are left out.
    """
    trades = np.abs(y_hat) > theta_bp
    return np.sign(y_hat[trades]) * y[trades]


def net_per_trade(gross_bp: np.ndarray, costs_bp: np.ndarray) -> np.ndarray:
    """Return the mean net PnL per trade (bp) at each round-trip cost.

    Every trade pays the full round-trip cost, so the curve is the mean gross
    PnL minus the cost: a straight line that crosses 0 at the break-even
    cost, which is just the mean gross PnL per trade.
    """
    return gross_bp.mean() - costs_bp


def break_even(y, y_hat, t_us, theta_bp: float, n_boot: int, rng) -> dict:
    """Return the trades' gross PnL and the break-even cost with a 95% band.

    The break-even round-trip cost is the mean gross PnL per trade; the band
    resamples whole UTC hours. A rule that never trades has no break-even (NaN).
    """
    trades = np.abs(y_hat) > theta_bp
    gross = trade_gross_bp(y, y_hat, theta_bp)
    if len(gross) == 0:
        return {"gross": gross, "break_even": (np.nan, np.nan, np.nan)}
    hours = t_us[trades] // US_PER_HOUR
    band = block_bootstrap_ratio(gross, np.ones(len(gross)), hours, n_boot, rng)
    return {"gross": gross, "break_even": band}
