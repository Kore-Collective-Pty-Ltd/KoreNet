#!/usr/bin/env bash
set -euo pipefail
NS="${NS:-korenet}"
API_URL="${API_URL:-https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer}"
EMAIL="${EMAIL:-bryan@korenet.cloud}"
PAYLOAD_FILE="${1:-docs/requests/liquidity-bridge-erc20-usdt.json}"
RAW_SECRET="$(kubectl -n "${NS}" get secret korenet-secrets -o jsonpath='{.data.jwt-secret-key}' | base64 -d)"
if [ -z "${RAW_SECRET}" ]; then
  echo "jwt-secret-key not found in korenet-secrets"
  exit 1
fi
TOKEN="$(python3 tools/gen_korenet_token.py "${RAW_SECRET}" "${EMAIL}")"
if [ -z "${TOKEN}" ]; then
  echo "Failed to generate token"
  exit 1
fi
curl -sS -m 300 -H "Authorization: Bearer ${TOKEN}" -H "Content-Type: application/json" -H "X-KoreNet-Client: escrow-release/v1.2" --data-binary @"${PAYLOAD_FILE}" "${API_URL}"
