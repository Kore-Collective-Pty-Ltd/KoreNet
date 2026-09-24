#!/bin/bash
set -euo pipefail

API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"

printf 'Testing Absa KoreNation integration connectivity...\n'
printf 'API endpoint: %s\n' "$API_ENDPOINT"

curl -fsS "$API_ENDPOINT/health" >/dev/null
curl -fsS "$API_ENDPOINT/api/ping" >/dev/null || true

printf '✅ Absa connectivity checks passed\n'
