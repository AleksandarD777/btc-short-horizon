"""Check that a feature at t does not change when data after t changes.

Used by the tests for every feature built on the grid: run the feature on the
real records and on a copy whose rows after t are altered, added and removed,
and require identical values at every grid point <= t.
"""

from collections.abc import Callable

import numpy as np


def perturb_after(
    record_ts: np.ndarray, values: np.ndarray, t_us: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    """Return records with everything after t replaced by different random rows.

    Rows at or before t are kept exactly; later rows get new values, half of
    them are dropped, and new rows are added (one just after t).
    """
    before = record_ts <= t_us
    future_ts = record_ts[~before]
    keep = rng.random(len(future_ts)) < 0.5
    extra = np.concatenate([[t_us + 1], t_us + 1 + rng.integers(0, 10**8, size=5)])
    new_ts = np.concatenate([future_ts[keep], extra])
    new_values = values[:1] * rng.uniform(
        0.5, 1.5, size=(len(new_ts), *values.shape[1:])
    )
    ts = np.concatenate([record_ts[before], new_ts])
    vals = np.concatenate([values[before], new_values])
    order = np.argsort(ts, kind="stable")
    return ts[order], vals[order]


def assert_no_lookahead(
    feature_fn: Callable[[np.ndarray, np.ndarray], np.ndarray],
    record_ts: np.ndarray,
    values: np.ndarray,
    grid_ts: np.ndarray,
    t_us: int,
    seed: int = 0,
) -> None:
    """Assert feature_fn(record_ts, values) is unchanged at all grid points <= t."""
    rng = np.random.default_rng(seed)
    original = feature_fn(record_ts, values)
    changed = feature_fn(*perturb_after(record_ts, values, t_us, rng))
    upto = grid_ts <= t_us
    np.testing.assert_array_equal(original[upto], changed[upto])
