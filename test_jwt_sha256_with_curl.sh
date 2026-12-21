#!/bin/bash

API_BASE_URL="http://korenet-api.korenet-prod.svc.cluster.local:8080"

JWT_TOKEN_AKV='${KORENET_SUPERADMIN_JWT:?KORENET_SUPERADMIN_JWT env var required (W26 credential scrub)}'

JWT_TOKEN_K8S='${KORENET_SUPERADMIN_JWT:?KORENET_SUPERADMIN_JWT env var required (W26 credential scrub)}'

PAYLOAD='{"FromVaultId":"sohar-bank-oman-reserve-vault","ToIban":"BE44967234903145","Amount":5000000.00,"Currency":"EUR","RemittanceInfo":"Payroll","BeneficiaryName":"Kings Queens TV Ltd","BeneficiaryBic":"TRWIBEB1XXX","Signers":["BW Maiden Governor","General Benjii","Kore Society Sovereign DAO Cooperative","Notary Public"]}'

echo "================================================================================"
echo "TESTING JWT WITH SHA256-HASHED SECRETS"
echo "================================================================================"

echo ""
echo "================================================================================"
echo "APPROACH 1: Azure Key Vault / prod-values (SHA256-hashed)"
echo "================================================================================"
echo "JWT Token (first 50 chars): ${JWT_TOKEN_AKV:0:50}..."
echo ""
curl -X POST "${API_BASE_URL}/api/Transfer/iban-transfer" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${JWT_TOKEN_AKV}" \
  -H "X-Internal-Call: 1" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -H "x-krpt-route: korenet-production" \
  -H "idempotency_key: $(uuidgen)" \
  -d "${PAYLOAD}" \
  -v 2>&1 | head -50

echo ""
echo ""
echo "================================================================================"
echo "APPROACH 2: korenet-secrets K8S (SHA256-hashed)"
echo "================================================================================"
echo "JWT Token (first 50 chars): ${JWT_TOKEN_K8S:0:50}..."
echo ""
curl -X POST "${API_BASE_URL}/api/Transfer/iban-transfer" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${JWT_TOKEN_K8S}" \
  -H "X-Internal-Call: 1" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -H "x-krpt-route: korenet-production" \
  -H "idempotency_key: $(uuidgen)" \
  -d "${PAYLOAD}" \
  -v 2>&1 | head -50

echo ""
echo "================================================================================"
echo "TESTING COMPLETE"
echo "================================================================================"
