#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

export KORENET_SHADOW_MODE=true
export KORENET_MONITOR_HOST="${KORENET_MONITOR_HOST:-127.0.0.1}"
export KORENET_MONITOR_PORT="${KORENET_MONITOR_PORT:-8090}"
export KORENET_MONITOR_INTERVAL_SECONDS="${KORENET_MONITOR_INTERVAL_SECONDS:-30}"
export KORENET_MONITOR_TIMEOUT_SECONDS="${KORENET_MONITOR_TIMEOUT_SECONDS:-5}"
export KORENET_MONITOR_DATA_DIR="${KORENET_MONITOR_DATA_DIR:-data}"
export KORENET_TENANT_ID="${KORENET_TENANT_ID:-local-development}"
export KORENET_MONITOR_TARGETS_JSON="${KORENET_MONITOR_TARGETS_JSON:-[{\"name\":\"self\",\"url\":\"http://127.0.0.1:8090/health\",\"expectedStatus\":200}]}"

python3 korenet/tests/test_all.py

echo "Starting KoreNet shadow monitor at http://${KORENET_MONITOR_HOST}:${KORENET_MONITOR_PORT}/health"
exec python3 korenet/ops/controller.py
