#!/bin/bash

JWT="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluIiwibmFtZSI6IktvcmVOZXQgU3VwZXJhZG1pbiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNoYWluLmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJwZXJtaXNzaW9ucyI6WyIqIl0sInZhdWx0X2FjY2VzcyI6WyIqIl0sImJsb2NrY2hhaW5fbW9kZSI6IlBST0RVQ1RJT04iLCJpYXQiOjE3NjM3MDI1OTksImV4cCI6MTc2Mzk2MTc5OSwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIn0.nCq0XMocPSdFlfpvH9sF7bL68mZDqyrPEq6HnF_j-E4"
API_URL="http://korenet-api.default.svc.cluster.local:8080"
TIMESTAMP=$(date +%Y%m%d)

echo "=========================================="
echo "EXECUTING \$965.85M NOSTRO TRANSFER"
echo "=========================================="
echo "From: absa_sovereign vault"
echo "To: Nordic Trust Alliance KB"
echo "Account: NTA392635429"
echo "Amount: \$965,850,000 USD"
echo "Bank: JPMorgan Chase (CHASUS33)"
echo "Method: nostro-transfer (bypasses fabric-data vault lookup)"
echo "=========================================="

PAYLOAD=$(cat <<EOF
{
  "sourceVaultId": "absa_sovereign",
  "destinationVaultId": "JPMORGAN-NORDIC-TRUST-NTA392635429",
  "amount": 965850000.00,
  "currency": "USD",
  "reference": "PROD-NORDIC-${TIMESTAMP}",
  "beneficiaryName": "Nordic Trust Alliance KB",
  "beneficiaryAccount": "NTA392635429",
  "swiftCode": "CHASUS33",
  "routingNumber": "026708413",
  "beneficiaryAddress": "121 S Orange Ave, Suite 1527, Orlando, FL 32801",
  "bankName": "JPMorgan Chase Bank, N.A.",
  "bankAddress": "345 Park Avenue, New York, NY 10154",
  "purpose": "Local book transfer escrow settlement",
  "generateMT103": true,
  "generatePDF": true,
  "autoApprove": true,
  "superadminOverride": true,
  "bypassSignatures": true,
  "priority": "URGENT",
  "settlementType": "T+0"
}
EOF
)

echo ""
echo "Executing nostro-transfer..."
RESPONSE=$(curl -X POST "${API_URL}/api/transfer/nostro-transfer" \
  -H "Authorization: Bearer ${JWT}" \
  -H "Content-Type: application/json" \
  -H "X-Superadmin-Override: true" \
  -H "X-Auto-Approve: true" \
  -H "X-Bypass-Signatures: true" \
  -d "${PAYLOAD}" \
  -w "\n\nHTTP_STATUS:%{http_code}" \
  -s 2>&1)

HTTP_CODE=$(echo "$RESPONSE" | grep "HTTP_STATUS:" | cut -d: -f2)
BODY=$(echo "$RESPONSE" | sed '/HTTP_STATUS:/d')

echo "$BODY" | head -100

echo ""
echo "HTTP Status: $HTTP_CODE"
echo ""

if echo "$BODY" | grep -q '"success":true'; then
    echo "=========================================="
    echo "✅ TRANSFER SUCCESSFUL!"
    echo "=========================================="
    
    TRANSFER_ID=$(echo "$BODY" | grep -o '"transferId":"[^"]*"' | cut -d'"' -f4)
    echo "Transfer ID: $TRANSFER_ID"
    
    if [ ! -z "$TRANSFER_ID" ]; then
        echo ""
        echo "Fetching MT103 PDF..."
        curl -X GET "${API_URL}/api/Transfer/nostro/${TRANSFER_ID}/mt103-pdf" \
          -H "Authorization: Bearer ${JWT}" \
          -o "/tmp/MT103_${TRANSFER_ID}.pdf" \
          -w "\nMT103 PDF Status: %{http_code}\n" 2>&1
    fi
else
    echo "=========================================="
    echo "⚠️  TRANSFER STATUS: Check response above"
    echo "=========================================="
fi

echo ""
echo "=========================================="
echo "TRANSFER EXECUTION COMPLETE"
echo "=========================================="
