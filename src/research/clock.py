"""Clock features: one flag for "just after a 5/15/60 min boundary".

Every hourly and 15 min boundary is also a 5 min boundary, so one flag on the
5 min grid covers all three. The flag at t depends only on t itself, so it
cannot look ahead.
"""

import numpy as np

from research.features import FEATURES, VOL_FEATURES
from research.grid import US_PER_S

BOUNDARY_PERIOD_S = 300  # 5 min; hourly and 15 min boundaries are multiples
AFTER_WINDOW_S = 60

# Baseline features the flag interacts with (DECISIONS, "Simplified the scope").
INTERACT_WITH = ["spot_imbalance", "perp_imbalance", "spot_ofi_1s", "perp_ofi_1s"]
# Names of the columns add_clock appends, in order.
CLOCK_TERMS = ["flag"] + [f"flag × {c}" for c in INTERACT_WITH]


def after_boundary(
    t_us: np.ndarray,
    period_s: int = BOUNDARY_PERIOD_S,
    window_s: int = AFTER_WINDOW_S,
) -> np.ndarray:
    """Return True where 0 <= t - last boundary < window_s."""
    return t_us % (period_s * US_PER_S) < window_s * US_PER_S


def seconds_since_boundary(
    t_us: np.ndarray, period_s: int = BOUNDARY_PERIOD_S
) -> np.ndarray:
    """Return whole seconds since the last 5 min boundary at or before t."""
    return t_us // US_PER_S % period_s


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


TARGETS = ["y5", "y30", "abs_y5"]


def model_inputs(rows: dict, target: str) -> dict:
    """Return t, y and the two design matrices compared for one target.

    rows comes from data.load_model_rows with FEATURES + VOL_FEATURES.
    y5 / y30: baseline features (a) vs baseline + clock (b), direction.
    abs_y5: volatility baseline (a) vs volatility baseline + flag (b), size.
    Rows without a target value (end of data) are dropped.
    """
    h = 5 if target == "abs_y5" else int(target[1:])
    has_y = np.isfinite(rows[h])
    t, x, y = rows["t"][has_y], rows["x"][has_y], rows[h][has_y]
    flag = after_boundary(t)
    if target == "abs_y5":
        x_a = x[:, len(FEATURES) : len(FEATURES) + len(VOL_FEATURES)]
        x_b = np.column_stack([x_a, flag.astype(float)])
        return {"t": t, "y": np.abs(y), "a": x_a, "b": x_b, "beta_column": 0}
    x_a = x[:, : len(FEATURES)]
    columns = [FEATURES.index(c) for c in INTERACT_WITH]
    x_b = add_clock(x_a, flag, columns)
    beta_column = FEATURES.index("perp_ret_1s")
    return {"t": t, "y": y, "a": x_a, "b": x_b, "beta_column": beta_column}


NEAR = "near (≤60 s after 5/15/60 min)"


def regimes(t_us: np.ndarray) -> dict[str, np.ndarray]:
    """Return the row masks results are split by: near boundaries, by kind, away."""
    near = after_boundary(t_us)
    kind = boundary_kind(t_us)
    return {
        NEAR: near,
        "  after hourly": near & (kind == "hourly"),
        "  after 15 min": near & (kind == "15 min"),
        "  after 5 min": near & (kind == "5 min"),
        "away": ~near,
        "all": np.ones(len(t_us), dtype=bool),
    }
