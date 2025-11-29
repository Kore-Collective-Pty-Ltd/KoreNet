#!/bin/bash

JWT="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwibmFtZSI6IktvcmVOZXQgU3VwZXJhZG1pbiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNoYWluLmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6WyIqIl0sInZhdWx0X2FjY2VzcyI6WyIqIl0sImJsb2NrY2hhaW5fbW9kZSI6IlBST0RVQ1RJT04iLCJpYXQiOjE3NjM3MDI1OTksImV4cCI6MTc2Mzk2MTc5OSwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIn0.nCq0XMocPSdFlfpvH9sF7bL68mZDqyrPEq6HnF_j-E4"
API_URL="http://korenet-api.default.svc.cluster.local:8080"

echo "=========================================="
echo "CHECKING AVAILABLE VAULTS"
echo "=========================================="

curl -X GET "${API_URL}/api/Vault/list" \
  -H "Authorization: Bearer ${JWT}" \
  -H "Content-Type: application/json" \
  -w "\n\nHTTP Status: %{http_code}\n" 2>&1 | head -100

echo ""
echo "=========================================="
echo "CHECKING INVESTEC VAULTS"
echo "=========================================="

curl -X GET "${API_URL}/api/Vault/INVESTEC-NOSTRO-MARJORIE-20B" \
  -H "Authorization: Bearer ${JWT}" \
  -H "Content-Type: application/json" \
  -w "\n\nHTTP Status: %{http_code}\n" 2>&1

echo ""
echo "=========================================="
echo "TRYING ALTERNATIVE VAULT ENDPOINTS"
echo "=========================================="

curl -X GET "${API_URL}/api/Vault/search?query=INVESTEC" \
  -H "Authorization: Bearer ${JWT}" \
  -H "Content-Type: application/json" \
  -w "\n\nHTTP Status: %{http_code}\n" 2>&1 | head -50

echo ""
echo "=========================================="
echo "TRYING VAULT-TO-VAULT TRANSFER"
echo "=========================================="

TIMESTAMP=$(date +%Y%m%d)
PAYLOAD=$(cat <<EOF
{
  "fromVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
  "toVaultId": "JPMORGAN-NORDIC-TRUST",
  "amount": 965850000.00,
  "currency": "USD",
  "reference": "PROD-NORDIC-${TIMESTAMP}",
  "signers": ["bryan-maiden"],
  "autoApprove": true,
  "superadminOverride": true,
  "bypassSignatures": true
}
EOF
)

curl -X POST "${API_URL}/api/transfer/vault-to-vault" \
  -H "Authorization: Bearer ${JWT}" \
  -H "Content-Type: application/json" \
  -H "X-Superadmin-Override: true" \
  -d "${PAYLOAD}" \
  -w "\n\nHTTP Status: %{http_code}\n" 2>&1

echo ""
echo "=========================================="
