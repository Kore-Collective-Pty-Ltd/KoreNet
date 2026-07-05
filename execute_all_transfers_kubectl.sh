#!/usr/bin/env bash
set -euo pipefail

echo "🔧 KoreNet Server-Side Transfer Execution via kubectl"
echo "============================================================"

NS="${NS:-korenet}"
EMAIL="${EMAIL:-bryan@korenet.cloud}"

echo "📋 Getting JWT secret from pod environment..."
POD_NAME="$(kubectl get pods -n "${NS}" | grep korenet-api | grep Running | head -1 | awk '{print $1}')"
if [ -z "${POD_NAME}" ]; then
  echo "❌ No running korenet-api pod found"
  exit 1
fi
echo "✅ Using pod: ${POD_NAME}"

RAW_SECRET="$(kubectl exec -n "${NS}" "${POD_NAME}" -- env | grep JWT__SecretKey | cut -d'=' -f2)"
if [ -z "${RAW_SECRET}" ]; then
  echo "❌ JWT__SecretKey not found in pod environment"
  exit 1
fi
echo "✅ JWT secret retrieved: ${#RAW_SECRET} characters"

echo "🔑 Generating JWT token..."
TOKEN="$(python3 tools/gen_korenet_token.py "${RAW_SECRET}" "${EMAIL}")"
if [ -z "${TOKEN}" ]; then
  echo "❌ Failed to generate token"
  exit 1
fi
echo "✅ JWT token generated: ${TOKEN:0:50}..."

transfers=(
  "5M USDT to SpectroCoin:docs/requests/spectrocoin-5m-usdt.json:https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer"
  "5M USD to SpectroCoin:docs/requests/spectrocoin-5m-usd.json:https://api.korenet.cloud/api/transfer/liquidity-bridge-crypto-transfer"
  "250k GBP to Blackstone:docs/requests/blackstone-250k-gbp.json:https://api.korenet.cloud/api/transfer/nostro-transfer"
)

successful=0
failed=0

for transfer_info in "${transfers[@]}"; do
  IFS=':' read -r name payload_file api_url <<< "$transfer_info"
  
  echo ""
  echo "💰 Executing: $name"
  echo "------------------------------------------------------------"
  echo "📄 Payload: $payload_file"
  echo "🌐 Endpoint: $api_url"
  
  response=$(curl -sS -w "\nHTTP_CODE:%{http_code}\n" -m 300 \
    -H "Authorization: Bearer ${TOKEN}" \
    -H "Content-Type: application/json" \
    -H "X-KoreNet-Client: kubectl-execution/v1.0" \
    --data-binary @"${payload_file}" \
    "${api_url}" 2>&1)
  
  if echo "$response" | grep -q "HTTP_CODE:20[0-9]"; then
    echo "✅ $name - SUCCESS"
    echo "📄 Response: $response"
    ((successful++))
  else
    echo "❌ $name - FAILED"
    echo "📄 Response: $response"
    ((failed++))
  fi
  
  sleep 2  # Brief pause between transfers
done

echo ""
echo "============================================================"
echo "📊 KUBECTL TRANSFER EXECUTION SUMMARY"
echo "============================================================"
echo "✅ Successful transfers: $successful"
echo "❌ Failed transfers: $failed"
echo "🕒 Execution completed at: $(date -u '+%Y-%m-%d %H:%M:%S') UTC"
echo "🔧 All transfers executed via kubectl server-side authentication"
