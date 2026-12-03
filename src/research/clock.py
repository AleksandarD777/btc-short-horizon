"""Clock features: one flag for "just after a 5/15/60 min boundary".

Every hourly and 15 min boundary is also a 5 min boundary, so one flag on the
5 min grid covers all three. The flag at t depends only on t itself, so it
cannot look ahead.
"""

import numpy as np

US_PER_S = 1_000_000
BOUNDARY_PERIOD_S = 300  # 5 min; hourly and 15 min boundaries are multiples
AFTER_WINDOW_S = 60

# Baseline features the flag interacts with (DECISIONS, "Simplified the scope").
INTERACT_WITH = ["spot_imbalance", "perp_imbalance", "spot_ofi_1s", "perp_ofi_1s"]


def after_boundary(
    t_us: np.ndarray,
    period_s: int = BOUNDARY_PERIOD_S,
    window_s: int = AFTER_WINDOW_S,
) -> np.ndarray:
    """Return True where 0 <= t - last boundary < window_s."""
    return t_us % (period_s * US_PER_S) < window_s * US_PER_S


def boundary_kind(t_us: np.ndarray, period_s: int = BOUNDARY_PERIOD_S) -> np.ndarray:
    """Return 'hourly', '15 min' or '5 min' for the last boundary at or before t."""
    last = t_us // US_PER_S // period_s * period_s
    return np.where(
        last % 3600 == 0, "hourly", np.where(last % 900 == 0, "15 min", "5 min")
    )


def add_clock(x: np.ndarray, flag: np.ndarray, columns: list[int]) -> np.ndarray:
    """Return x with the flag and flag x each chosen column appended."""
    f = flag.astype(float)[:, None]
    return np.hstack([x, f, f * x[:, columns]])
