#!/usr/bin/env bash
# Cron wrapper for scripts/notify.py. Crontab:
#   * * * * *    $HOME/deploy/btc-short-horizon/deploy/notify.sh check
#   */30 * * * * $HOME/deploy/btc-short-horizon/deploy/notify.sh summary
# If notify.py itself fails (ntfy unreachable, Python error), the error goes
# to $DATA_DIR/alerts.log and syslog instead, so nothing is lost silently.
set -u

MODE="${1:?usage: notify.sh check|summary|test}"
DEPLOY_DIR="$HOME/deploy/btc-short-horizon"
export DATA_DIR="${DATA_DIR:-$HOME/data/raven}"

local_alert() {
    local message="$1"
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $message" >> "$DATA_DIR/alerts.log"
    logger -t raven-alert "$message"
}

cd "$DEPLOY_DIR" || { local_alert "raven notify: $DEPLOY_DIR missing"; exit 1; }

if ! output=$("$HOME/.local/bin/uv" run --frozen --no-dev --quiet \
        python scripts/notify.py "$MODE" 2>&1); then
    local_alert "raven notify $MODE failed: ${output//$'\n'/; }"
    exit 1
fi
