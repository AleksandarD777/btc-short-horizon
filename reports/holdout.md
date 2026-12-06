## Holdout: evaluated once

Run 06 Dec 2026 11:52 UTC on commit `19f05b9`. Trained on all rows before 05 Dec 10:22:38 UTC (purge + embargo before the cutoff), tested on 05 Dec 10:24:08 UTC to 06 Dec 07:59:59 UTC. Features, alphas and θ frozen in config/ before this run.

### y5 (θ = 1 bp)

Training rows: 294,514.

| rows | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| holdout | zero | 74,232 | 0.0000 | - | - | - (58,796) | 6.389 |
| holdout | naive perp beta | 74,232 | 0.0001 | 0.011 | 0.023 | 0.512 (58,796) | 6.389 |
| holdout | ridge | 74,232 | 0.0080 | 0.090 | 0.114 | 0.556 (58,796) | 6.364 |

**Ridge per UTC day**

| day | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 05 Dec | ridge | 45,437 | 0.0062 | 0.079 | 0.092 | 0.542 (38,340) | 7.562 |
| 06 Dec | ridge | 28,795 | 0.0197 | 0.141 | 0.167 | 0.581 (20,456) | 3.764 |

**Clock: gain in R²_zero (percentage points), hour-block bands**

| rows | n | gain [95% CI] |
|---|---|---|
| near (≤60 s after 5/15/60 min) | 14,890 | +0.02 [-0.02, +0.05] |
| after hourly | 1,260 | +0.03 [-0.06, +0.15] |
| all | 74,232 | +0.00 [-0.01, +0.01] |

**Break-even round-trip cost (bp), trading the sign when |forecast| > θ**

| model | trades | break-even [95% CI] |
|---|---|---|
| ridge | 4,637 | +1.41 [+0.84, +1.89] |
| ridge + clock | 4,713 | +1.42 [+0.89, +1.91] |

### y30 (θ = 2.5 bp)

Training rows: 294,514.

| rows | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| holdout | zero | 74,207 | 0.0000 | - | - | - (59,157) | 15.399 |
| holdout | naive perp beta | 74,207 | 0.0000 | 0.003 | -0.006 | 0.495 (59,157) | 15.398 |
| holdout | ridge | 74,207 | 0.0006 | 0.032 | 0.053 | 0.527 (59,157) | 15.394 |

**Ridge per UTC day**

| day | model | n | R²_zero | IC | Spearman IC | dir. acc. (n) | RMSE (bp) |
|---|---|---|---|---|---|---|---|
| 05 Dec | ridge | 45,437 | 0.0007 | 0.029 | 0.046 | 0.524 (38,488) | 18.248 |
| 06 Dec | ridge | 28,770 | -0.0000 | 0.053 | 0.072 | 0.532 (20,669) | 9.236 |

**Clock: gain in R²_zero (percentage points), hour-block bands**

| rows | n | gain [95% CI] |
|---|---|---|
| near (≤60 s after 5/15/60 min) | 14,890 | -0.07 [-0.19, +0.05] |
| after hourly | 1,260 | -0.09 [-0.86, +0.46] |
| all | 74,207 | -0.01 [-0.05, +0.02] |

**Break-even round-trip cost (bp), trading the sign when |forecast| > θ**

| model | trades | break-even [95% CI] |
|---|---|---|
| ridge | 1,244 | +1.19 [-3.35, +5.08] |
| ridge + clock | 1,288 | +1.37 [-2.72, +5.00] |

### |y5| and the clock flag

- MSE cut from the flag, all rows: +0.05 [-0.02, +0.10] %; near boundaries: +0.47 [+0.27, +0.65] %.
- Flag coefficient: +0.177 bp of |y5|.
