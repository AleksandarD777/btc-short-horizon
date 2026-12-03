"""Forecast models: zero, naive perp-beta, and ridge, and the walk-forward
that compares two ridges. Everything is fitted on
the training rows passed in, never on test rows (no fitting before splitting).
"""

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from research.validation import split


def winsor_bounds(y_train: np.ndarray, q_low: float, q_high: float):
    """Return the clip bounds for y from the training rows' quantiles."""
    return tuple(np.quantile(y_train, [q_low, q_high]))


@dataclass
class ZeroModel:
    """Forecast no move: the benchmark R²_zero is measured against."""

    def fit(self, x: np.ndarray, y: np.ndarray) -> "ZeroModel":
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.zeros(len(x))


@dataclass
class BetaModel:
    """Forecast beta * one feature (no intercept), beta by least squares."""

    column: int
    beta: float = 0.0

    def fit(self, x: np.ndarray, y: np.ndarray) -> "BetaModel":
        col = x[:, self.column]
        self.beta = float(col @ y / (col @ col))
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self.beta * x[:, self.column]


def ridge(alpha: float) -> Pipeline:
    """Return a scaler + ridge pipeline; both are fitted on training rows only."""
    return make_pipeline(StandardScaler(), Ridge(alpha=alpha))


def choose_alpha(
    x: np.ndarray,
    y_fit: np.ndarray,
    y_raw: np.ndarray,
    t_us: np.ndarray,
    alphas: list[float],
    val_share: float,
    gap_us: int,
) -> float:
    """Pick alpha on the last val_share of the training rows (by time).

    Fit on the earlier rows (winsorised y), score MSE on the later rows
    (raw y, as in evaluation), with the same gap as between train and test.
    """
    val_start = np.quantile(t_us, 1 - val_share)
    fit_rows = t_us < val_start - gap_us
    val_rows = t_us >= val_start
    errors = []
    for alpha in alphas:
        model = ridge(alpha).fit(x[fit_rows], y_fit[fit_rows])
        errors.append(np.mean((y_raw[val_rows] - model.predict(x[val_rows])) ** 2))
    return alphas[int(np.argmin(errors))]


def fit_models(
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    t_tr: np.ndarray,
    cfg: dict,
    gap_us: int,
    beta_column: int,
) -> tuple[dict, dict]:
    """Fit every model on one fold's training rows; return models and fit info.

    Only training rows come in, so winsor bounds, the scaler, alpha and beta
    cannot see the test fold.
    """
    lo, hi = winsor_bounds(y_tr, *cfg["winsor_quantiles"])
    y_fit = np.clip(y_tr, lo, hi)  # train on winsorised y, evaluate on raw y
    alpha = choose_alpha(
        x_tr, y_fit, y_tr, t_tr, cfg["alphas"], cfg["alpha_val_share"], gap_us
    )
    fitted = {
        "zero": ZeroModel().fit(x_tr, y_fit),
        "naive perp beta": BetaModel(beta_column).fit(x_tr, y_fit),
        "ridge": ridge(alpha).fit(x_tr, y_fit),
    }
    info = {
        "alpha": alpha,
        "winsor": (lo, hi),
        "beta": fitted["naive perp beta"].beta,
        # Coefficients on standardised features: comparable across features.
        "coef": fitted["ridge"][-1].coef_,
    }
    return fitted, info


def walk_forward_pair(x_a, x_b, y, t, folds, cfg, gap_us, beta_column):
    """Fit ridge on x_a and on x_b in every fold; return pooled test forecasts.

    Both ridges see exactly the same rows, folds, winsor bounds and alpha
    grid; only the columns differ. Returns forecasts, y, t, fold index and
    per-fold fit info of the x_b ridge.
    """
    out = {"a": [], "b": [], "y": [], "t": [], "fold": []}
    infos = []
    for fold in folds:
        train, test = split(t, fold)
        if not test.any():
            continue
        fit_a, _ = fit_models(x_a[train], y[train], t[train], cfg, gap_us, beta_column)
        fit_b, info = fit_models(
            x_b[train], y[train], t[train], cfg, gap_us, beta_column
        )
        out["a"].append(fit_a["ridge"].predict(x_a[test]))
        out["b"].append(fit_b["ridge"].predict(x_b[test]))
        out["y"].append(y[test])
        out["t"].append(t[test])
        out["fold"].append(np.full(int(test.sum()), fold.index))
        scaler = fit_b["ridge"][0]
        infos.append(
            info
            | {
                "fold": fold.index,
                # Clock terms in y units: change in forecast (bp) per unit of
                # the raw column, undoing the scaler.
                "raw_coef": info["coef"] / scaler.scale_,
            }
        )
    return {k: np.concatenate(v) for k, v in out.items()}, infos
