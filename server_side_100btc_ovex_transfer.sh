#!/bin/bash

set -e

OVEX_BTC_ADDRESS="1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS"
TIMESTAMP=$(date +%Y%m%d%H%M%S)
IDEMPOTENCY_KEY="KORE-BTC-OVEX-${TIMESTAMP}"

echo "========================================================================"
echo "100 BTC OVEX TRANSFER - SERVER-SIDE EXECUTION"
echo "========================================================================"
echo ""
echo "Destination: OVEX Exchange"
echo "Address: ${OVEX_BTC_ADDRESS}"
echo "Total: 100 BTC (50 Fidelity + 50 Sohar Bank)"
echo "Idempotency: ${IDEMPOTENCY_KEY}"
echo ""

FIDELITY_PAYLOAD=$(cat <<EOF
{
  "fromAccount": "kore-ai-fidelity-vault",
  "toAddress": "${OVEX_BTC_ADDRESS}",
  "amountBTC": 50.0,
  "priority": "high"
}
EOF
)

SOHAR_PAYLOAD=$(cat <<EOF
{
  "fromAccount": "sohar-bank-oman-reserve-vault",
  "toAddress": "${OVEX_BTC_ADDRESS}",
  "amountBTC": 50.0,
  "priority": "high"
}
EOF
)

echo "========================================================================"
echo "TRANSFER 1: Fidelity Vault (50 BTC)"
echo "========================================================================"
echo ""
echo "Payload: ${FIDELITY_PAYLOAD}"
echo ""

FIDELITY_RESULT=$(curl -s -X POST http://localhost:5000/btc/send \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -H "X-Sentinel-Trace: $(uuidgen)" \
  -H "X-Krpt-Route: vault-to-ovex" \
  -H "Idempotency-Key: ${IDEMPOTENCY_KEY}-fidelity" \
  -d "${FIDELITY_PAYLOAD}" || echo '{"error": "Request failed"}')

echo "Response: ${FIDELITY_RESULT}"
echo ""

sleep 5

echo "========================================================================"
echo "TRANSFER 2: Sohar Bank Vault (50 BTC)"
echo "========================================================================"
echo ""
echo "Payload: ${SOHAR_PAYLOAD}"
echo ""

SOHAR_RESULT=$(curl -s -X POST http://localhost:5000/btc/send \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -H "X-Sentinel-Trace: $(uuidgen)" \
  -H "X-Krpt-Route: vault-to-ovex" \
  -H "Idempotency-Key: ${IDEMPOTENCY_KEY}-sohar" \
  -d "${SOHAR_PAYLOAD}" || echo '{"error": "Request failed"}')

echo "Response: ${SOHAR_RESULT}"
echo ""

echo "========================================================================"
echo "TRANSFER COMPLETE"
echo "========================================================================"
echo ""
echo "Transfer 1 (Fidelity): ${FIDELITY_RESULT}"
echo "Transfer 2 (Sohar Bank): ${SOHAR_RESULT}"
echo ""
echo "✅ Server-side execution completed"
echo "📄 Check logs for transaction IDs and blockchain confirmation"
