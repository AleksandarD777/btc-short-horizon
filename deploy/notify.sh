#!/usr/bin/env bash
# Cron job (every 10 min): alert if any required stream has stopped writing.
#   */10 * * * * $HOME/deploy/btc-short-horizon/deploy/check_collector.sh
# Quiet when healthy. On a problem it appends to $DATA_DIR/alerts.log and
# syslog; delivery to phone/email is added in send_alert below once chosen.
set -u

DEPLOY_DIR="$HOME/deploy/btc-short-horizon"
export DATA_DIR="${DATA_DIR:-$HOME/data/raven}"
MAX_AGE_S="${MAX_AGE_S:-300}"  # overridable, e.g. to test the alert path

send_alert() {
    local message="$1"
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $message" >> "$DATA_DIR/alerts.log"
    logger -t raven-alert "$message"
}

cd "$DEPLOY_DIR" || { send_alert "raven collector check: $DEPLOY_DIR missing"; exit 1; }

# status.py --check prints one line per stale stream and exits 1. Any other
# failure (uv or Python error) also exits non-zero, and alerts too.
if ! problems=$("$HOME/.local/bin/uv" run --frozen --no-dev --quiet \
        python scripts/status.py --check --max-age-s "$MAX_AGE_S" 2>&1); then
    send_alert "raven collector: ${problems//$'\n'/; }"
fi
