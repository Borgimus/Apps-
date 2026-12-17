#!/usr/bin/env bash
# Only the stock-paper service has a paper order path. The observer stays separate.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
PY=/root/trader-release/.venv/bin/python
STATE=/root/trader-lab
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
if [[ "$1" == board ]]; then exec "$PY" -m scripts.stock_board; fi
set -a
source /root/trader-release/.env
source /root/trader-ops.env
set +a
[[ "$LIVE_TRADING_ENABLED" == false && "$BROKER" == alpaca && "$TRADER_RUN_MODE" == equity_research ]]
case "$1" in
    queue) exec "$PY" -m scripts.research_queue "$STATE/research" "${TRADER_DATA_CACHE:-/root/.cache/trader-history}" ;;
    capture|settle) exec "$PY" -m scripts.v1_task "$1" "$STATE" ;;
    scan|run|check|enable-paper) exec "$PY" -m scripts.stock_paper "$1" ;;
    *) exit 2 ;;
esac
