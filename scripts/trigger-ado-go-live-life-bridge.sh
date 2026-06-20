#!/usr/bin/env bash
# Queue FastAPI Container App go-live (Life Bridge routes live on FastAPI upstream).
set -euo pipefail

export ADO_BRANCH="${ADO_BRANCH:-cursor/hot-wallet-usdt-transfer-5c07}"
export ADO_PIPELINE_NAME="${ADO_PIPELINE_NAME:-korenet-fastapi-containerapp-go-live}"
export SKIP_BUILD="${SKIP_BUILD:-false}"
export SYNC_BRIDGE="${SYNC_BRIDGE:-true}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "${SCRIPT_DIR}/trigger-ado-go-live-fastapi-containerapp.sh"
