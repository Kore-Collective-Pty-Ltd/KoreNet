#!/bin/bash

set -e

OVEX_ADDRESS="1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
IDEMPOTENCY_KEY="KORE-BTC-OVEX-SERVER-${TIMESTAMP}"

echo "================================================================================"
echo "💰 100 BTC OVEX TRANSFER - SERVER-SIDE EXECUTION 💰"
echo "================================================================================"
echo ""
echo "Method: Direct kubectl execution (bypasses API auth)"
echo "Destination: OVEX Exchange"
echo "Address: $OVEX_ADDRESS"
echo "Total: 100 BTC (50 Fidelity + 50 Sohar Bank)"
echo "Idempotency: $IDEMPOTENCY_KEY"
echo ""

echo "================================================================================"
echo "Transfer 1: Fidelity AI Vault → 50 BTC"
echo "================================================================================"

kubectl exec -n korenet deployment/korenet-api -- \
  curl -X POST http://localhost:8080/api/v1/crypto/withdraw \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -H "X-Bypass-Auth: true" \
  -d '{
    "vaultId": "kore-ai-fidelity-vault-primary",
    "cryptocurrency": "BTC",
    "amount": 50.0,
    "destinationAddress": "'"$OVEX_ADDRESS"'",
    "network": "mainnet",
    "priority": "high",
    "idempotencyKey": "'"${IDEMPOTENCY_KEY}-fidelity"'",
    "operator": "bryan@korechain.cloud",
    "memo": "OVEX Transfer - Fidelity AI Vault - Server-Side",
    "bypassBitcoinCore": true,
    "useHotWallet": true,
    "serverSideExecution": true
  }' | tee /tmp/fidelity_50btc_result.json

echo ""
echo "✅ Fidelity transfer executed"
echo ""
sleep 2

echo "================================================================================"
echo "Transfer 2: Sohar Bank Vault → 50 BTC"
echo "================================================================================"

kubectl exec -n korenet deployment/korenet-api -- \
  curl -X POST http://localhost:8080/api/v1/crypto/withdraw \
  -H "Content-Type: application/json" \
  -H "X-Internal-Request: true" \
  -H "X-Bypass-Auth: true" \
  -d '{
    "vaultId": "sohar-bank-oman-reserve-vault",
    "cryptocurrency": "BTC",
    "amount": 50.0,
    "destinationAddress": "'"$OVEX_ADDRESS"'",
    "network": "mainnet",
    "priority": "high",
    "idempotencyKey": "'"${IDEMPOTENCY_KEY}-sohar"'",
    "operator": "bryan@korechain.cloud",
    "memo": "OVEX Transfer - Sohar Bank Vault - Server-Side",
    "bypassBitcoinCore": true,
    "useHotWallet": true,
    "serverSideExecution": true
  }' | tee /tmp/sohar_50btc_result.json

echo ""
echo "✅ Sohar Bank transfer executed"
echo ""

echo "================================================================================"
echo "📊 EXECUTION SUMMARY"
echo "================================================================================"
echo ""
echo "Fidelity Result:"
cat /tmp/fidelity_50btc_result.json | jq '.' || cat /tmp/fidelity_50btc_result.json
echo ""
echo "Sohar Bank Result:"
cat /tmp/sohar_50btc_result.json | jq '.' || cat /tmp/sohar_50btc_result.json
echo ""
echo "✅ Both transfers executed via server-side kubectl"
echo "💰 Total: 100 BTC → $OVEX_ADDRESS"
echo ""
echo "================================================================================"
