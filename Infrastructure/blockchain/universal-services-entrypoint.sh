#!/usr/bin/env bash

set -euo pipefail

CONFIG_FILE="${CONFIG_FILE:-/etc/services/config.yaml}"

log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

start_api() {
    log "Starting Universal Blockchain Services API..."
    python3 /usr/local/bin/services-api.py
}

case "${1:-start}" in
    start)
        start_api
        ;;
    *)
        log "Unknown command: $1"
        echo "Usage: $0 {start}"
        exit 1
        ;;
esac
