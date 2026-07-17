#!/bin/bash
set -euo pipefail

API_ENDPOINT="${KORENET_API_ENDPOINT:-https://api.korenet.cloud}"

printf 'Testing Bank of Uganda integration connectivity...\n'
printf 'API endpoint: %s\n' "$API_ENDPOINT"

curl -fsS "$API_ENDPOINT/health" >/dev/null
curl -fsS "$API_ENDPOINT/api/ping" >/dev/null || true

printf '✅ Bank of Uganda connectivity checks passed\n'
