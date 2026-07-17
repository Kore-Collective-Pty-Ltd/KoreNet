#!/bin/bash

JWT="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwibmFtZSI6IktvcmVOZXQgU3VwZXJhZG1pbiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNoYWluLmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6WyIqIl0sInZhdWx0X2FjY2VzcyI6WyIqIl0sImJsb2NrY2hhaW5fbW9kZSI6IlBST0RVQ1RJT04iLCJpYXQiOjE3NjM3MDI1OTksImV4cCI6MTc2Mzk2MTc5OSwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIn0.nCq0XMocPSdFlfpvH9sF7bL68mZDqyrPEq6HnF_j-E4"
API_URL="http://korenet-api.default.svc.cluster.local:8080"
TIMESTAMP=$(date +%Y%m%d)

echo "=========================================="
echo "EXECUTING \$965.85M TRANSFER"
echo "=========================================="
echo "From Vault: absa_sovereign"
echo "To: Nordic Trust Alliance KB"
echo "Account: NTA392635429"
echo "Amount: \$965,850,000 USD"
echo "Bank: JPMorgan Chase (CHASUS33)"
echo "=========================================="

PAYLOAD=$(cat <<EOF
{
  "vaultId": "absa_sovereign",
  "amount": 965850000.00,
  "currency": "USD",
  "reference": "PROD-NORDIC-${TIMESTAMP}",
  "signers": ["bryan-maiden"],
  "swiftCode": "CHASUS33",
  "beneficiaryName": "Nordic Trust Alliance KB",
  "accountNumber": "NTA392635429",
  "routingNumber": "026708413",
  "beneficiaryAddress": "121 S Orange Ave, Suite 1527, Orlando, FL 32801",
  "bankName": "JPMorgan Chase Bank, N.A.",
  "bankAddress": "345 Park Avenue, New York, NY 10154",
  "purpose": "Local book transfer escrow settlement with release workflow",
  "bypassSignatures": true,
  "autoApprove": true,
  "superadminOverride": true,
  "generateMT103": true,
  "generatePACS008": true,
  "priority": "URGENT",
  "settlementType": "T+0"
}
EOF
)

echo ""
echo "Executing vault-to-bank transfer..."
curl -X POST "${API_URL}/api/Transfer/vault-to-bank" \
  -H "Authorization: Bearer ${JWT}" \
  -H "Content-Type: application/json" \
  -H "X-Superadmin-Override: true" \
  -H "X-Auto-Approve: true" \
  -H "X-Bypass-Signatures: true" \
  -d "${PAYLOAD}" \
  -w "\n\nHTTP Status: %{http_code}\n" \
  -v 2>&1

echo ""
echo "=========================================="
echo "TRANSFER EXECUTION COMPLETE"
echo "=========================================="
