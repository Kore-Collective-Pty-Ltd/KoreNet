#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer}"
TOKEN="${KORENET_PROD_TOKEN:?KORENET_PROD_TOKEN not set}"
PAYLOAD_FILE="${1:-docs/requests/liquidity-bridge-erc20-usdt.json}"

curl -sS -X POST "$API_URL" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H "X-KoreNet-Client: escrow-release/v1.2" \
  --data-binary @"$PAYLOAD_FILE"
