Aleksandar Daskalov — amdaskalov@gmail.com

# BTC short-horizon forecasting (Raven challenge)

Work in progress. See `DECISIONS.md` for the running log.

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

Deploy a new version (after pushing to `main`):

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

`deploy/check_collector.sh` runs from cron every 10 min. It calls
`scripts/status.py --check` and alerts if any required stream's newest file is
older than 5 min. forceOrder and depth snapshots are exempt: they are
legitimately sparse. Alerts go to `$DATA_DIR/alerts.log` and syslog
(`journalctl -t raven-alert`).

```bash
crontab -l    # */10 * * * * $HOME/deploy/btc-short-horizon/deploy/check_collector.sh
```
