import numpy as np
import pytest

from research.metrics import average_ranks, directional_accuracy, ic, r2_zero
from research.models import BetaModel, fit_models
from research.validation import refuse_holdout, split, walk_forward_folds

S = 1_000_000
T0 = 1_796_200_000 * S


def folds_for_one_day():
    return walk_forward_folds(T0, T0 + 86_400 * S, 12 * 3600, 6 * 3600, 2 * 3600, 90)


def test_every_test_row_is_after_every_train_row_plus_the_gap():
    t = T0 + np.arange(0, 86_400) * S
    for fold in folds_for_one_day():
        train, test = split(t, fold)
        assert test.any() and train.any()
        assert t[test].min() - t[train].max() > 90 * S - S  # purge + embargo
        # Every training label window [t, t + 30 s] ends before the test fold.
        assert t[train].max() + 30 * S < t[test].min()


def test_folds_tile_the_test_period_without_overlap():
    folds = folds_for_one_day()
    assert [f.test_start_us for f in folds[1:]] == [f.test_end_us for f in folds[:-1]]
    assert folds[0].test_start_us == T0 + 12 * 3600 * S


def test_short_last_fold_is_dropped():
    folds = walk_forward_folds(
        T0, T0 + 19 * 3600 * S, 12 * 3600, 6 * 3600, 2 * 3600, 90
    )
    assert len(folds) == 1


def test_holdout_rows_are_refused():
    with pytest.raises(ValueError):
        refuse_holdout(np.array([T0, T0 + S]), cutoff_us=T0 + S)
    refuse_holdout(np.array([T0]), cutoff_us=T0 + S)


def test_winsor_bounds_and_fit_use_training_rows_only():
    rng = np.random.default_rng(4)
    x = rng.normal(size=(3000, 3))
    y = x @ [1.0, -0.5, 0.2] + rng.standard_t(3, size=3000)
    t = T0 + np.arange(3000) * S
    train = t < T0 + 2000 * S
    cfg = {"winsor_quantiles": [0.01, 0.99]}
    fitted, info = fit_models(x[train], y[train], cfg, 0, 1.0)
    lo, hi = np.quantile(y[train], [0.01, 0.99])
    assert info["winsor"] == (pytest.approx(lo), pytest.approx(hi))
    # Refit on the training rows of a copy whose test labels are wrecked.
    wrecked = y.copy()
    wrecked[~train] = 1e6
    again, _ = fit_models(x[train], wrecked[train], cfg, 0, 1.0)
    for name in fitted:
        np.testing.assert_array_equal(
            fitted[name].predict(x[~train]), again[name].predict(x[~train])
        )


def test_beta_model_has_no_intercept():
    x = np.array([[1.0], [2.0], [3.0]])
    # y = 2x + 5: through the origin the least-squares slope is
    # sum(xy) / sum(x²) = 58 / 14, not the slope 2 of a fit with intercept.
    model = BetaModel(0).fit(x, np.array([7.0, 9.0, 11.0]))
    assert model.beta == pytest.approx(58 / 14)
    assert model.predict(np.array([[0.0]])).tolist() == [0.0]


def test_r2_zero_of_zero_forecast_is_zero_and_perfect_is_one():
    y = np.array([1.0, -2.0, 3.0])
    assert r2_zero(y, np.zeros(3)) == 0.0 and r2_zero(y, y) == 1.0


def test_average_ranks_share_ties():
    assert average_ranks(np.array([0.0, 5.0, 0.0, -1.0])).tolist() == [
        2.5,
        4.0,
        2.5,
        1.0,
    ]


def test_spearman_ic_is_one_for_a_monotone_forecast():
    y = np.array([-3.0, -1.0, 0.0, 2.0, 7.0])
    assert ic(y, y**3, rank=True) == pytest.approx(1.0)


def test_directional_accuracy_counts_no_call_as_half():
    y = np.array([2.0, -2.0, 0.5, 3.0])
    y_hat = np.array([1.0, 1.0, 9.0, 0.0])  # right, wrong, ignored (|y| <= 1), no call
    assert directional_accuracy(y, y_hat, 1.0) == (pytest.approx(0.5), 3)
    assert np.isnan(directional_accuracy(y, np.zeros(4), 1.0)[0])


def test_holdout_fold_trains_before_the_gap_and_tests_only_the_holdout():
    from research.validation import holdout_fold

    cutoff = T0 + 1000 * S
    t = T0 + np.arange(2000) * S
    config = {"horizons_s": [5, 30], "validation": {"purge_s": 30, "embargo_s": 60}}
    fold = holdout_fold(int(t[-1]) + 1, cutoff, config)
    train, test = split(t, fold)
    # Every training label (30 s) plus the 60 s embargo ends before the holdout.
    assert t[train].max() + 30 * S + 60 * S < cutoff
    assert t[train].max() == cutoff - 91 * S
    assert np.array_equal(test, t >= cutoff)  # exactly the holdout


def test_holdout_script_refuses_without_the_flag():
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "run_holdout.py"
    # No DATA_DIR on purpose: it must stop before touching any data.
    done = subprocess.run(
        [sys.executable, str(script)],
        check=False,
        capture_output=True,
        text=True,
        env={},
    )
    assert done.returncode == 2
    assert "Refusing" in done.stdout


def test_purge_shorter_than_a_label_is_refused():
    from research.validation import gap_s

    config = {"horizons_s": [5, 30], "validation": {"purge_s": 29, "embargo_s": 60}}
    with pytest.raises(ValueError):
        gap_s(config)
    config["validation"]["purge_s"] = 30
    assert gap_s(config) == 90
