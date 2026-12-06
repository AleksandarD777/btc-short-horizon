Aleksandar Daskalov — amdaskalov@gmail.com

# BTC short-horizon forecasting (Raven challenge)

I recorded Binance's Bitcoin feeds live for about five days, on a small rented
server (a VPS), and tried to forecast the spot mid price 5 and 30 seconds ahead.

**My question:** trading bursts right after round clock times (every minute, more
at 5, 15 and 60 minutes). Does knowing where we are in that cycle improve the
forecast?

**The answer:** not for direction. The bursts are bursts of activity, not of
direction. Pressure in the order book forecasts the next 5 seconds a little, and
the clock adds nothing to it. For the *size* of the next move the clock helps a
little, and that holds on the holdout.

The argument is in `notebooks/report.ipynb`. Every choice, including the ones I
dropped, is in `DECISIONS.md`.

## How to run

```bash
uv sync
uv run pytest
```

**On the committed sample** (reproduces every report in `reports/`;
`git diff reports/` stays empty):

```bash
DATA_DIR=sample_data/pre_holdout uv run python scripts/run_pipeline.py --from derived
```

**From raw collector files**, on a 10-minute raw sample (output goes to
`sample_data/raw_10min/`):

```bash
DATA_DIR=sample_data/raw_10min uv run python scripts/run_pipeline.py --raw-only \
    --start 2026-12-02T07:55:00Z --end 2026-12-02T08:05:00Z
```

**On the full data** (about 20 minutes, capped at 6 GB on the shared server):

```bash
systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \
    uv run python scripts/run_pipeline.py
```

**The notebook** reads the sample by default (`DATA = "sample"` in its first cell):

```bash
uv run jupyter nbconvert --to notebook --execute --inplace notebooks/report.ipynb
```

The holdout was evaluated once, with `scripts/run_holdout.py --holdout`. The code
refuses to read holdout rows otherwise.

| Folder | What is in it |
|---|---|
| `src/collector/` | live capture (the only code that touches the network) |
| `src/research/` | grid, targets, features, validation, models, statistics, plots |
| `scripts/` | thin entry points, one per step, and `run_pipeline.py` |
| `config/` | collector settings, holdout cutoff, known gaps, research settings |
| `reports/` | every result and figure, written by the scripts |
| `notes/` | incidents, the freeze checklist, mistakes the AI made |

## What I found

Headline numbers for the baseline, out of sample. Share explained is against a
"no move" forecast; right direction counts moves above 1 bp at 5 s and 2.5 bp at
30 s.

| | 5 s, walk-forward | 5 s, holdout | 30 s, walk-forward | 30 s, holdout |
|---|---|---|---|---|
| share explained (R² vs zero) | 1.27% | 0.80% | 0.46% | 0.06% |
| correlation (IC) | 0.112 | 0.090 | 0.062 | 0.032 |
| right direction | 57.6% | 55.6% | 53.8% | 52.7% |
| typical error (RMSE, bp) | 5.10 | 6.36 | 12.18 | 15.39 |

- **The data.** About 99.8% uptime. The gaps: two planned restarts, a 6-minute
  freeze of the shared server, and a short network stall. Binance also sent
  futures quotes late at busy moments, which costs about one second in twenty.
  Every affected second is dropped and counted (`reports/data_quality.md`).
- **The baseline**, a linear model on book imbalance, order flow, recent returns
  and the futures-spot gap, explains about 1.3% of the 5-second move and 0.5% of
  the 30-second move. At 5 seconds it works in every test period, best on the calm
  first day. The book imbalance does most of the work. The signal is short-lived:
  one second late, most of it is gone (`reports/baseline.md`).
- **The clock** adds nothing to the direction forecast, however much the model
  shrinks its weights. It does cut the error on the *size* of the next 5-second
  move a little, in every test period (`reports/clock.md`).
- **Polymarket.** No sign of anyone pushing the price before short bets settle.
  For hourly bets there are too few events to tell.
- **What it is worth.** Trading the 5-second forecast breaks even at a cost of
  about 1.5 bp per round trip, with no delay. A retail taker pays about 5 bp, so
  only a market maker could use it (`reports/costs.md`).
- **The holdout**, used once at the end, agrees at 5 seconds: the forecast is a
  little weaker, and the size result and break-even cost hold. The 30-second
  forecast fades to about zero (`reports/holdout.md`).

## How I spent the time

About 25–30 hours. Two parts took most of it:

- **Setting up**: the server, the collector, and reading the brief carefully.
- **Getting the test right**: purging and embargo from López de Prado's *Advances
  in Financial Machine Learning*, bootstrap confidence intervals, and the
  literature on overlapping targets, since two 5-second targets one second apart
  share most of their move.

That is also why the model is linear: its weights can be read, and each has an
economic meaning.

## What I cut

- **A 10-level order book.** The raw depth data is stored without loss, so the
  book can be rebuilt offline. My question needed only the best quotes.
- **A weighted mid price feature.** Its distance from the mid equals the imbalance
  times half the spread, so the imbalance already carries it.
- **Nonlinear features and other models.** They would add code without changing
  the answer.

## With another week

1. Compare Binance history before and after Polymarket's launch and its switch to
   average settlement prices: the cleanest test of the pushing idea.
2. Turn the forecast into a quoting rule for a market maker and measure what it
   earns.
3. Build the 10-level book and ask whether depth adds anything.
4. Collect weeks, not days, so there are enough hourly boundaries to test.
5. Delay the features by fractions of a second, to see what speed is worth below
   my 1-second grid.

## What I would do differently

- Look at each feature against the target *before* fitting the baseline.
- Choose the model's shrinkage once, on all validation data, from the start.
- Watch delivery delay, not only whether files keep arriving. My alerts missed the
  late futures quotes because files kept coming.

## Collector

Captures Binance BTCUSDT spot and USD-M perp market data live and writes it
to Parquet. Raw records only: order books are rebuilt offline from the depth
diffs and REST snapshots.

| venue | streams |
|---|---|
| `binance_spot` | `bookTicker`, `aggTrade`, `depth@100ms`, REST depth snapshot (1000 levels) |
| `binance_um` | `bookTicker`, `depth@100ms` (`/public`); `aggTrade`, `markPrice@1s`, `forceOrder` (`/market`); REST depth snapshot |

Snapshots are taken after every (re)connect and every 10 min. Every row has
`ts_local` (our receive time, int64 µs UTC, stamped before parsing),
`ts_exchange` (nullable: spot bookTicker has none), `run_id` and `conn_id`.

Layout under `$DATA_DIR`:

```
<venue>/<table>/date=YYYY-MM-DD/hour=HH/part-<first ts_local>-<id>.parquet
events.jsonl   connect/disconnect/snapshot/flush events, per-minute counts and loop lag
```

Settings live in `config/collector.toml`.

### Data captured

- **Continuous capture since 2026-12-01 20:00:41 UTC** (run `1796155240829954`).
- Before that, 19:57:24–20:00:31 UTC, a first service run that I stopped to test
  restarts, leaving a ~10 s gap. It's kept, and it shows up as a separate `run_id`.

### Run it by hand

```bash
uv sync
DATA_DIR=~/data/raven-smoke uv run python -m collector   # Ctrl-C flushes and exits
uv run pytest
```

### Run it as a service (VPS)

The service runs from a separate deploy checkout, a git worktree on its own
`deploy` branch that tracks `origin/main`. Editing the working copy never
touches the running collector, and only pushed code gets deployed.

One-time setup:

```bash
sudo loginctl enable-linger $USER            # user services survive logout/reboot
git worktree add -b deploy ~/deploy/btc-short-horizon origin/main
git -C ~/deploy/btc-short-horizon branch --set-upstream-to=origin/main
(cd ~/deploy/btc-short-horizon && uv sync --frozen --no-dev)
systemctl --user link ~/deploy/btc-short-horizon/deploy/raven-collector.service
systemctl --user enable --now raven-collector
```

Deploy a new version (after pushing to `main`). Restart at about HH:02:30 UTC,
so Binance's daily 24 h disconnects land away from settlement boundaries
(see DECISIONS, "The daily 24h seam"):

```bash
git -C ~/deploy/btc-short-horizon pull --ff-only
systemctl --user daemon-reload               # only needed if the unit file changed
systemctl --user restart raven-collector
```

Watch it:

```bash
systemctl --user status raven-collector
# This VPS's journal is volatile, so `journalctl --user` shows nothing; filter the
# system journal instead. events.jsonl is the durable record.
journalctl _SYSTEMD_USER_UNIT=raven-collector.service -f
tail -f ~/data/raven/events.jsonl
DATA_DIR=~/data/raven uv run python scripts/status.py   # file ages, disk, GB today, reconnects
```

### Alerting

Pushes go to a phone through [ntfy.sh](https://ntfy.sh) (free app, no account).
`deploy/notify.sh` runs `scripts/notify.py` from cron in two modes:

- `check`, every minute: one high-priority push for new problems in
  `events.jsonl` (disconnects, restarts, stops, crashed tasks, failed flushes
  or snapshots, parse errors, unknown fields) and for any required stream with
  no file newer than 5 min. A stale stream is pushed once, then once more when
  it recovers.
- `summary`, every 30 min: a low-priority push with uptime, reconnects, file
  freshness, depth-chain breaks and disk. It turns high-priority if anything
  needs attention.

The topic name is the only credential, so it is a random string kept in
`~/.config/raven/ntfy_topic` (chmod 600), never in the repo. Messages hold
stream names, counts and ages only. If a push fails, the error goes to
`$DATA_DIR/alerts.log` and syslog (`journalctl -t raven-alert`), and the
next run retries.

```bash
crontab -l
# * * * * *    $HOME/deploy/btc-short-horizon/deploy/notify.sh check
# */30 * * * * $HOME/deploy/btc-short-horizon/deploy/notify.sh summary
deploy/notify.sh test    # send one test push
```
