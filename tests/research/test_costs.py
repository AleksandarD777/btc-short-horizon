import numpy as np

from research.costs import net_per_trade, trade_gross_bp


def test_only_forecasts_beyond_theta_trade_in_their_direction():
    y = np.array([2.0, -3.0, 1.0, -1.0, 4.0])
    y_hat = np.array([1.5, 1.2, 0.5, -2.0, -1.0])  # third is inside theta
    gross = trade_gross_bp(y, y_hat, 1.0)
    # long +2, long -3, short wins +1; the exactly-theta short is not traded.
    assert gross.tolist() == [2.0, -3.0, 1.0]


def test_net_curve_crosses_zero_at_the_mean_gross():
    gross = np.array([2.0, -3.0, 1.0, 4.0])  # mean 1.0
    net = net_per_trade(gross, np.array([0.0, 1.0, 2.5]))
    assert net.tolist() == [1.0, 0.0, -1.5]


def test_a_rule_that_never_trades_has_no_break_even():
    from research.costs import break_even

    y = np.array([1.0, -2.0])
    out = break_even(y, np.array([0.5, -0.5]), np.array([0, 1]), 1.0, 10, None)
    assert len(out["gross"]) == 0
    assert np.isnan(out["break_even"]).all()


def test_forecast_deciles_compare_actual_moves_with_forecasts():
    from research.costs import forecast_deciles

    rng = np.random.default_rng(0)
    y_hat = rng.normal(size=200)
    y = 2 * y_hat  # moves are twice the forecast: actual must be, too
    t_us = np.arange(200) * 60_000_000  # one row a minute: several hours
    out = forecast_deciles(y, y_hat, t_us, 4, 50, rng)
    assert np.allclose(out["actual"][0], 2 * out["forecast"])
    assert np.all(np.diff(out["forecast"]) > 0)  # bins in forecast order
    assert out["n"].tolist() == [50, 50, 50, 50]
