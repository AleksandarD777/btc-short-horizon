Aleksandar Daskalov — amdaskalov@gmail.com

# BTC short-horizon forecasting (Raven challenge)

I recorded Binance's Bitcoin feeds live for about five days, from a small VPS,
and tried to forecast the spot mid price 5 and 30 seconds ahead.

**My question:** trading bursts right after round clock times (every minute, more
at 5, 15 and 60 minutes). Does knowing where we are in that cycle improve the
forecast?

**The answer:** no, not for direction. The bursts are real, but they are bursts
of activity, not of direction. A simple model of pressure in the order book
forecasts the direction 5 seconds ahead a little, and the clock adds nothing to
it. For the *size* of the next move the clock helps a little, and that holds on
the holdout.

The full argument is in `notebooks/report.ipynb`. Every choice, including the
ones I dropped, is in `DECISIONS.md`.

## How to run

```bash
uv sync
uv run pytest
```

**Everything at once, on the committed sample** (reproduces every report in
`reports/`; `git diff reports/` stays empty):

```bash
DATA_DIR=sample_data/pre_holdout uv run python scripts/run_pipeline.py --from derived
```

**From raw collector files, on the 10-minute raw sample** (shows the raw → 1-second
steps; its output goes to `sample_data/raw_10min/`):

```bash
DATA_DIR=sample_data/raw_10min uv run python scripts/run_pipeline.py --raw-only \
    --start 2026-12-02T07:55:00Z --end 2026-12-02T08:05:00Z
```

**On the full data** (what I ran; about 20 minutes, capped at 6 GB on the shared VPS):

```bash
systemd-run --user --scope -p MemoryMax=6G env DATA_DIR=~/data/raven \
    uv run python scripts/run_pipeline.py
```

**The notebook** reads the sample by default (`DATA = "sample"` in its first cell):

```bash
uv run jupyter nbconvert --to notebook --execute --inplace notebooks/report.ipynb
```

The holdout is evaluated once, by hand, with `scripts/run_holdout.py --holdout`.
The code refuses to read holdout rows otherwise.

| Folder | What is in it |
|---|---|
| `src/collector/` | live capture (the only code that touches the network) |
| `src/research/` | grid, targets, features, validation, models, statistics, plots |
| `scripts/` | thin entry points, one per step, and `run_pipeline.py` |
| `config/` | collector settings, holdout cutoff, known gaps, research settings |
| `reports/` | every result and figure, written by the scripts |
| `notes/` | incidents, the freeze checklist, mistakes the AI made |

## What I found

- **The data.** About 99.8% uptime. The gaps are two planned restarts, a 6-minute
  freeze when another user's job ran out of memory on the shared server, and a
  short network stall. Binance also sent futures quotes late at busy moments;
  that costs about one second in twenty. Every affected second is dropped and
  counted. Details: `reports/data_quality.md`.
- **The baseline** (a ridge regression on imbalance, order flow, recent returns
  and the futures-spot gap) explains about 1.3% of the 5-second move and 0.5% of
  the 30-second move, compared with predicting no move. At 5 seconds it is above
  zero in every test period, strongest on the calm first day. The book imbalance
  on both venues does most of the work, and the large weights keep their sign in
  every period. It is short-lived: fed one second late, the 5-second model loses
  most of its skill. Details: `reports/baseline.md`.
- **The clock** adds nothing to the direction forecast. The result holds whether
  the model shrinks its weights a lot or a little. For the size of the next
  5-second move, the clock cuts the error near boundaries a little, in every test
  period. Details: `reports/clock.md`.
- **Polymarket.** No sign of anyone pushing the price before short-bet settlement.
  For hourly bets there are too few events to tell.
- **What it is worth.** Trading the 5-second forecast breaks even at a round-trip
  cost of about 1.5 bp, with no delay. A retail taker pays about 5 bp, so it is
  only useful to a market maker. The forecast's size is close to right: on
  average, the move that follows is about as big as forecast. But it is rarely big
  enough to trade on, so the rule trades only its far tail. Details:
  `reports/costs.md`.
- **Holdout**, evaluated once at the end. The 5-second forecast holds, a little
  weaker, and so do the size result and the break-even cost. The 30-second
  forecast fades to about zero, and the clock still adds nothing to direction.
  Details: `reports/holdout.md`.

The weighted mid price is not a separate feature: its distance from the mid
equals the imbalance times half the spread, so the imbalance feature carries it.

## What I cut, and why

- **A local 10-level order book.** The raw depth changes and snapshots are stored
  without loss, and whether a rebuilt book would be valid is already tracked, so
  it can be rebuilt offline at any time. Nothing in my question needed price
  levels beyond the best quotes, so I spent the time on the test instead.
- **Nonlinear features and other models.** Each would add code without changing
  the answer to my question.

## What I would do with another week

1. Compare Binance history across Polymarket's launch and its switch to average
   settlement prices. This is the cleanest test of the pushing idea, and the one I
   most regret cutting.
2. Turn the forecast into a quoting rule for a market maker and measure what it
   earns, since that is who could use it.
3. Build the 10-level book and ask whether depth adds anything.
4. Collect weeks, not days, so hourly boundaries become numerous enough to test.
5. Try simple nonlinear versions of the features that only matter in their tails.
6. Delay the features by fractions of a second (10, 50, 250 ms), to see what speed
   is worth below my 1-second grid.

## What I would change about what I did

- Look at each feature against the target *before* fitting the baseline, not
  after.
- Choose the model's shrinkage once, on all the validation data, from the start.
  Choosing it inside each fold on a few hours was noisy.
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
