#!/bin/bash
set -e

echo "=== Executing Nostro Transfer with Both Required Signers ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin 2>/dev/null

# Generate payment identifiers
KORE_ID="KORE-TXN-$(date +%s)-DUAL"
UETR=$(cat /proc/sys/kernel/random/uuid)

echo ""
echo "=== Payment Details ==="
echo "KoreID: $KORE_ID"
echo "UETR: $UETR"
echo "Amount: ZAR 100,000.00"
echo "Beneficiary: Ambient Morrison Connect"
echo "Account: 63137403232"
echo "Bank: FNB (FIRNZAJJ)"

# Create nostro-transfer payload with BOTH required signers
PAYLOAD=$(cat << EOF
{
  "sourceVaultId": "OMEGA-OMEGA-PRIME-INFINITY-UV",
  "destinationVaultId": "FNB-AMBIENT-MORRISON-63137403232",
  "amount": 100000,
  "currency": "ZAR",
  "transferType": "nostro_to_bank",
  "priority": "IMMEDIATE",
  "settlementMode": "T0_REAL_TIME",
  "reference": "$KORE_ID",
  "authorizedSigners": ["bryan-maiden", "general-benjii"],
  "generateSwiftMT103": true,
  "enableAuditTrail": true,
  "complianceLevel": "ENHANCED",
  "beneficiaryCountry": "SOUTH AFRICA"
}
EOF
)

echo ""
echo "Payload with both signers (bryan-maiden + general-benjii):"
echo "$PAYLOAD"

echo ""
echo "=== Executing nostro-transfer via toolbox ==="
RESULT=$(kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/nostro-transfer" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1)

echo "$RESULT"

# Save result to file
echo "$RESULT" > "fnb_100k_dual_signer_$(date +%Y%m%d_%H%M%S).json"

echo ""
echo "=== Execution Complete ==="
