# Raven BTC short-horizon challenge

Forecast the Binance BTCUSDT **spot mid price** 5 s and 30 s ahead from data we
collect live ourselves. Individual take-home, **due 7 Dec 2026, 13:00 CET**,
15–20 h of work (hard cap 25).

**Read first:** `documents/RAVEN_BTC_SHORT_HORIZON_CHALLENGE_2026-11-30_.pdf` (the brief,
source of truth) and `documents/RAVEN_CONTEXT.md` (my decisions so far, research idea, scope).
If anything here conflicts with the brief, the brief wins: tell me.

Grading: engineering 25%, rigour 25%, collector 15%, modelling 15%, writing 10%,
judgement + **commit history** 10%. Predictive performance is not graded.
Prefer simple, correct and explainable over clever.

## Hard rules (never break, always flag if at risk)

1. **Information boundary.** A feature for y(t) uses only data with
   **local receive time ≤ t**. Never exchange time.
2. **Frozen holdout.** The last 20% of collected data, by time. The cutoff is
   fixed once in `config/` and committed. Code must refuse to load holdout rows
   unless explicitly asked (`--holdout`). Evaluate it **once**, as the last
   substantive commit. Never touch it during development, not even "just to look".
3. **No fitting before splitting.** Scalers, imputers, feature selection and
   hyperparameters are fit inside each training fold only.
4. `DECISIONS.md` (research question) is committed **before** any modelling code.

## Environment

- VPS (EU), long-running jobs under tmux. The collector runs under **systemd**
  (or a restart loop) so it comes back after a crash or reboot.
- VPS runs AlmaLinux (dnf, SELinux enforcing by default).
- Python managed with **uv**. Never install into a global env.
  `uv add <pkg>` / `uv add --dev pytest ruff`. Commit `pyproject.toml` and `uv.lock`.
- Run everything with `uv run ...`.
- Declare every package you import directly. Double-check names (typosquatting).
- Keep dependencies few: websockets, pyarrow, pandas, numpy, scikit-learn,
  matplotlib, (statsmodels if needed). Ask before adding anything heavier.
- Raw data lives **outside the repo** (path from `DATA_DIR` env var).
- **Memory: the collector shares a 12 GB VPS.** Every research script runs under
  `systemd-run --user --scope -p MemoryMax=6G uv run python scripts/...`, and
  processes data in chunks (per hour or day), never all of it at once.
  (The VPS is shared: on 2 Dec another user's job ran out of memory and froze
  the machine for 6 min, costing collector data.)

## Git workflow

Commit history is graded: they want to see how the week went, including false starts.

- Small commits, one logical change each. Imperative, specific, under ~50 chars
  ("Add depth resync on sequence gap").
- Before every commit: `git status` and `git diff --staged`.
- Feature branches are fine for bigger pieces, but **merge with
  `git merge --no-ff`, never squash**: squashing deletes the history they read.
- Before merging: `uv run ruff format`, `uv run ruff check`, `uv run pytest`,
  then read `git diff main` for debug prints and dead code.
- Push to the private GitHub repo regularly.
- Never commit raw data, secrets or `.env`. **Exception:** a small sample
  (a few MB) in `sample_data/` so reviewers can run the pipeline.

## Layout

```
README.md            name + email on line 1; how to run; findings; data quality
DECISIONS.md         running log of choices; first entry = research question
AI_USAGE.md          where AI helped, where not, one time it was wrong
CV.pdf
config/              collector settings, holdout cutoff, model params
src/collector/       live capture (the only package that touches the network)
src/research/        grid, targets, features, validation, models, evaluation, plots
scripts/             thin entry points (build dataset, run CV, quality report)
notebooks/report.ipynb   the narrative; imports from src/, no logic of its own
tests/               mirrors src/
sample_data/         small committed sample
```

## Code conventions

- PEP 8, snake_case, UPPER_CASE module constants.
- Docstrings: imperative one-line summary ending in a period.
- One responsibility per function; functions don't mutate inputs (`df = df.copy()`).
- Thresholds and windows are parameters with units in the name (`horizon_s`,
  `window_ms`, `theta_bp`).
- **I/O at the edges:** network and disk only in the collector and `scripts/`.
  Feature, target, model and evaluation code takes DataFrames/arrays and is pure.
- Plotting functions return a `Figure`; the caller saves it. No `plt.show()` in
  library code. **Every chart has axis labels with units.**
- Time: timestamps are int64 **microseconds UTC** on disk (`ts_local`,
  `ts_exchange`); convert to pandas datetimes for analysis. Never call
  `datetime.now()` inside research logic; pass time in. The one exception is
  the collector, which stamps receive time itself (see below).

## Collector

Required: spot + USDⓈ-M perp BTCUSDT, `@bookTicker` and `@aggTrade`.
Also collect (cheap, keeps options open): `@depth@100ms` on both,
perp `@markPrice@1s` and `@forceOrder`.

- **Stamp `ts_local` (time.time_ns() // 1000) the moment a message arrives,
  before parsing.** Spot bookTicker has *no* exchange timestamp, only an update
  ID, so `ts_exchange` is nullable.
- Store **parsed, typed, lossless** records (schema in brief Appendix B), not
  derived book state. Derived data with a bug can be rebuilt; lost raw data can't.
- Buffer in memory; flush every 30–60 s as a **new Parquet part file**
  (zstd), partitioned `venue/symbol/date/hour`. Parquet can't be appended to.
  Write to a temp name and rename, so a crash never leaves a half-written file.
- Keepalive: answer pings per current Binance docs (spot and futures differ).
  Binance closes connections every 24 h by design; reconnect with backoff.
  **Read the current docs**: routing has changed and a wrong subscription
  fails silently.
- Depth: snapshot via REST, then apply diffs in order using update IDs
  (sync rules differ for spot vs futures). On any gap or reconnect, **discard
  and resync**, never resume. Emit a `book_valid` flag.
- Health: per-stream message counts logged every minute; warn if any stream is
  silent for > N s. Log every connect, disconnect, resync and gap to a
  machine-readable event log; the data-quality report and gap handling are
  built from it.
- Don't drop anomalies at collection (crossed books, zero spreads, duplicates):
  record them and count them in the data-quality report.

## Research pipeline

- **Grid:** 1 s on the local receive clock. m(t) = last spot BBO with
  `ts_local ≤ t`; mid = (bid + ask) / 2.
- **Target:** `y_h(t) = 1e4 * ln(m(t+h) / m(t))`, h = 5 and 30 s, in bp.
  Last rows without a future value are NaN.
- **Gaps:** decide gaps from the collector's event log (disconnects), not from
  message silence (a quiet book is not a gap). Drop grid points whose feature
  window or label window overlaps a gap, and report how many.
- **Validation:** walk-forward on pre-holdout data only. Never shuffle.
  Purge training samples whose label window reaches into the test fold and
  embargo ≥ 30 s (the longest horizon). Report results per fold/day.
- **Models:** zero forecast → ridge baseline on a few microstructure features
  (OFI, queue imbalance, weighted-mid deviation, spot–perp basis, perp flow) →
  ridge + research-idea features (see `RAVEN_CONTEXT.md`). Anything more
  complex must beat the ridge out of sample to stay.
- **Metrics, for both horizons side by side:**
  R²_zero = 1 − Σ(y−ŷ)² / Σy² (can be negative, say so), IC (Pearson,
  Spearman too), directional accuracy on |y| > θ with θ sensitivity, RMSE in bp,
  and stability across folds/days. Also split by regime for the research idea.
- Optional if time: break-even cost curve (net PnL vs round-trip cost 0–few bp).

## Tests that matter (not coverage for its own sake)

- Book: snapshot + deltas → expected best bid/ask; zero size removes a level;
  sequence gap is detected and triggers resync.
- Targets: on a tiny hand-made series, y5 at t uses the mid at exactly t+5 s;
  trailing rows are NaN.
- **Boundary:** a message with `ts_local` just after t does not change any feature
  at t (perturb future data, assert features unchanged).
- Grid: as-of join picks the last record at or before t, never after.
- Split: every test timestamp is after every train timestamp plus the embargo;
  holdout rows never appear unless `--holdout`.
- Watch each new test fail once (break the code on purpose) before trusting it.

## How Aleksandar wants help

- Write the full code directly, not hints. Human-readable, commented on the
  *why* behind non-obvious decisions, not on what each line does.
- I must explain every line in a walkthrough, so prefer plain code over clever
  one-liners, and after writing something non-trivial give me 2–3 lines on what
  to understand about it.
- Keep replies short.
- Stop and ask before anything that touches the holdout, changes the target
  definition, or adds a new data source.
- When you notice you got something wrong (or I catch you), add a one-line note
  to `notes/ai_mistakes.md` so I can write AI_USAGE.md honestly.
- When a choice has real alternatives, propose a 2–4 line DECISIONS.md entry
  (decision, why, what was rejected). Keep entries short.
