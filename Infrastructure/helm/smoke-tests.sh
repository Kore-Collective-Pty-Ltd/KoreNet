#!/usr/bin/env bash
set -euo pipefail

TOKEN="${KORENET_PROD_TOKEN:-}"
CLIENT_HEADER="${KORENET_CLIENT_HEADER:-escrow-release/v1.2}"

if [ -z "$TOKEN" ]; then
  echo "Set KORENET_PROD_TOKEN to run authenticated smoke tests"
  exit 1
fi

hosts=(
  "api.korenet.cloud/healthz"
  "api.korenet.cloud/api/validator/health"
  "koretreasury.korenet.cloud/api/treasury/status"
  "command.korenet.cloud/healthz"
  "watchdog.korenet.cloud/healthz"
  "doctor.korenet.cloud/healthz"
  "explorer.korenet.cloud/"
)

for h in "${hosts[@]}"; do
  echo "=== https://$h ==="
  set +e
  curl -sk -H "Authorization: Bearer $TOKEN" -H "X-KoreNet-Client: $CLIENT_HEADER" -H "Accept: application/json" "https://$h" | head -c 200
  rc=$?
  echo ""
  echo "rc=$rc"
  set -e
done
