## Step 7: does the clock add to the baseline?

94,206 usable grid points, 01 Dec 20:01:42 UTC to 02 Dec 22:21:22 UTC, same walk-forward as the baseline (3 test folds, 30 s purge + 60 s embargo, everything fitted in-fold). Clock: one flag, 1 for the 60 s from each 5 min boundary (hourly and 15 min ones included), plus flag × spot_imbalance, perp_imbalance, spot_ofi_1s, perp_ofi_1s. Both ridges use the same rows and alpha (1, fixed). Gain = R²_zero(ridge + clock) − R²_zero(ridge), in percentage points, with 95% bands resampling whole UTC hours. Diebold–Mariano: t on the squared-error difference, Newey–West lag 5 (label overlap) and 60 (whole window after a boundary); positive favours the clock. Where the two lags disagree, the hour-block band is the one to trust. Preliminary: rerun at freeze.

### y5 (θ = 1 bp)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 10,200 | 0.0637 | 0.0629 | -0.08 [-0.47, +0.25] | -0.09 [-0.54, +0.23] | -0.62 (0.533) / -0.60 (0.552) | 0.255 → 0.254 | 0.692 → 0.695 |
|   after hourly | 840 | 0.1105 | 0.1229 | +1.24 [-0.50, +2.62] | +1.39 [-0.62, +3.24] | +1.97 (0.049) / +1.38 (0.168) | 0.317 → 0.317 | 0.722 → 0.736 |
|   after 15 min | 2,520 | 0.0665 | 0.0637 | -0.28 [-0.82, -0.03] | -0.30 [-0.94, -0.02] | -1.26 (0.209) / -1.49 (0.135) | 0.269 → 0.262 | 0.674 → 0.685 |
|   after 5 min | 6,840 | 0.0567 | 0.0553 | -0.14 [-0.61, +0.16] | -0.15 [-0.68, +0.13] | -0.83 (0.408) / -0.87 (0.387) | 0.238 → 0.240 | 0.695 → 0.693 |
| away | 40,801 | 0.0585 | 0.0580 | -0.05 [-0.09, +0.01] | -0.05 [-0.10, +0.02] | -2.04 (0.042) / -1.87 (0.062) | 0.242 → 0.241 | 0.674 → 0.674 |
| all | 51,001 | 0.0598 | 0.0592 | -0.06 [-0.15, +0.04] | -0.06 [-0.16, +0.03] | -1.46 (0.143) / -1.41 (0.160) | 0.244 → 0.243 | 0.678 → 0.678 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,320 | +0.09 [-1.40, +0.95] | +0.24 (0.809) / +0.21 (0.836) |
| 1 | 4,200 | -0.10 [-0.39, +0.01] | -0.64 (0.525) / -0.66 (0.509) |
| 2 | 1,680 | -0.28 [-3.34, +0.11] | -1.06 (0.291) / -1.06 (0.290) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| flag | -0.037 | -0.023 | -0.006 |
| flag × spot_imbalance | +0.016 | +0.041 | +0.031 |
| flag × perp_imbalance | +0.035 | +0.004 | +0.002 |
| flag × spot_ofi_1s | -0.007 | -0.002 | +0.020 |
| flag × perp_ofi_1s | +0.001 | +0.004 | -0.012 |

### y30 (θ = 2.5 bp)

| rows | n | R²_zero ridge | R²_zero + clock | gain (pp) [95% CI] | MSE cut (%) [95% CI] | DM t (p), lag 5 / 60 | IC ridge → + clock | dir. acc. ridge → + clock |
|---|---|---|---|---|---|---|---|---|
| near (≤60 s after 5/15/60 min) | 10,193 | 0.0091 | -0.0024 | -1.15 [-2.02, -0.13] | -1.16 [-1.94, -0.11] | -3.64 (0.000) / -2.17 (0.030) | 0.107 → 0.118 | 0.575 → 0.577 |
|   after hourly | 840 | 0.0351 | 0.0504 | +1.54 [-3.39, +4.02] | +1.59 [-2.86, +4.29] | +1.31 (0.189) / +0.83 (0.409) | 0.128 → 0.121 | 0.568 → 0.588 |
|   after 15 min | 2,520 | 0.0130 | -0.0100 | -2.30 [-3.78, -1.24] | -2.33 [-3.70, -1.32] | -3.91 (0.000) / -3.01 (0.003) | 0.130 → 0.126 | 0.559 → 0.563 |
|   after 5 min | 6,833 | 0.0035 | -0.0079 | -1.13 [-2.29, +0.24] | -1.14 [-2.30, +0.23] | -2.93 (0.003) / -1.72 (0.085) | 0.087 → 0.107 | 0.583 → 0.582 |
| away | 40,783 | 0.0101 | 0.0101 | -0.00 [-0.15, +0.15] | -0.00 [-0.15, +0.14] | -0.08 (0.937) / -0.05 (0.962) | 0.105 → 0.104 | 0.576 → 0.575 |
| all | 50,976 | 0.0099 | 0.0070 | -0.28 [-0.48, -0.07] | -0.29 [-0.47, -0.08] | -3.32 (0.001) / -2.09 (0.036) | 0.105 → 0.098 | 0.576 → 0.575 |

**Near boundaries, per fold**

| fold | n | gain (pp) [95% CI] | DM t (p), lag 5 / 60 |
|---|---|---|---|
| 0 | 4,320 | +0.03 [-2.94, +1.69] | +0.03 (0.973) / +0.02 (0.983) |
| 1 | 4,200 | -1.98 [-2.88, -1.61] | -5.42 (0.000) / -3.23 (0.001) |
| 2 | 1,673 | +0.11 [-5.31, +0.69] | +0.29 (0.775) / +0.21 (0.837) |

**Clock coefficients per fold** (standardised)

| term | fold 0 | fold 1 | fold 2 |
|---|---|---|---|
| flag | -0.173 | -0.116 | +0.005 |
| flag × spot_imbalance | +0.101 | +0.102 | +0.059 |
| flag × perp_imbalance | +0.182 | +0.118 | +0.087 |
| flag × spot_ofi_1s | -0.062 | -0.069 | -0.031 |
| flag × perp_ofi_1s | -0.014 | +0.039 | +0.034 |

### Supporting: the flag and the size of moves, |y5|

Ridge forecast of |y5| (bp) from a volatility baseline: abs_ret_60s and trade_rate_60s (mean |1 s spot return| and spot trades per second, both over the last 60 s), against the same plus the flag. Same folds and in-fold fitting.

- Mean |y5|: 1.127 bp near boundaries, 0.939 bp away (descriptive, before any baseline).
- RMSE: 1.3418 bp (volatility baseline) → 1.3406 bp (+ flag).
- MSE cut, all rows (n = 51,001): +0.18 [-0.02, +0.36] %, DM t lag 5 / 60 +2.14 (0.032) / +1.51 (0.131).
- MSE cut, near rows (n = 10,200): +1.05 [-0.55, +1.98] %, DM t lag 5 / 60 +3.58 (0.000) / +2.37 (0.018).
- Flag coefficient (bp of |y5| when the flag is on), per fold: fold 0: +0.158, fold 1: +0.148, fold 2: +0.162.

![Clock gain](reports/figures/clock_gain.png)

