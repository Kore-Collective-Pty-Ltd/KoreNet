#!/bin/bash

JWT_TOKEN="${JWT_TOKEN:-$1}"
LICK_TS="${LICK_TS:-$2}"
LICK_SIG="${LICK_SIG:-$3}"

echo "Testing Bitcoin Service with corrected JWT..."
curl -s -H "Authorization: Bearer $JWT_TOKEN" \
  http://korenet-bitcoinservice:80/btc/node/status

echo ""
echo ""
echo "Testing nostro transfer with corrected auth..."
BODY_JSON='{"sourceVaultId":"emergency-vault-001","destinationVaultId":"fidelity-vault-001","accountHolder":"Sarah B Thompson","accountNumber":"466024726988","swiftBic":"BOFAUS3N","bankName":"Fidelity","currency":"USD","amount":9000000.0,"reference":"Institutional","flashSettle":true,"superadminOverride":true,"productionMode":true}'

curl -s -X POST \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Host: api.korenet.cloud" \
  -H "x-lick-ts: $LICK_TS" \
  -H "x-lick-sig: $LICK_SIG" \
  -H "x-sentinel-trace: $(cat /proc/sys/kernel/random/uuid)" \
  -H "idempotency-key: $(cat /proc/sys/kernel/random/uuid)" \
  -d "$BODY_JSON" \
  http://korenet-api:80/api/v1/transfer/nostro-transfer
