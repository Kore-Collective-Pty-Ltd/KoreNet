#!/bin/bash

API_BASE_URL="http://korenet-api.korenet-prod.svc.cluster.local:8080"

JWT_TOKEN_AKV='eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3NjM2MTYyMTUsImV4cCI6MTc2NjIwODIxNX0.4XixDL3jDAGzm73O7_9v1n7BQcnh6ukhVtGGRtEwRLw'

JWT_TOKEN_K8S='eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3NjM2MTYyMTUsImV4cCI6MTc2NjIwODIxNX0.w_XuKFUnFiBgqR694bGyg2Ftqmmcp1a7rlYcNRi3kO8'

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
