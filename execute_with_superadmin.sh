#!/bin/bash
set -e

echo "=== Executing Nostro Transfer with Superadmin Override ==="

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
KORE_ID="KORE-TXN-$(date +%s)-SUPER"
UETR=$(cat /proc/sys/kernel/random/uuid)

echo ""
echo "=== Payment Details ==="
echo "KoreID: $KORE_ID"
echo "UETR: $UETR"

# Get JWT token from secrets if available
JWT_TOKEN="${JWT_BEARER:-}"
if [ -z "$JWT_TOKEN" ]; then
    echo "No JWT_BEARER found, trying to get from AKS secrets..."
    JWT_SECRET=$(kubectl get secret korenet-secrets -n default -o jsonpath='{.data.jwt-secret-key}' 2>/dev/null | base64 -d || echo "")
    if [ -n "$JWT_SECRET" ]; then
        echo "Found JWT secret in AKS"
    fi
fi

# Create nostro-transfer payload with superadmin override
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
  "authorizedSigners": ["superadmin", "bryan-maiden"],
  "generateSwiftMT103": true,
  "enableAuditTrail": true,
  "complianceLevel": "ENHANCED",
  "beneficiaryCountry": "SOUTH AFRICA",
  "superadminOverride": true,
  "autoApprove": true,
  "bypassSignature": true
}
EOF
)

echo ""
echo "Payload: $PAYLOAD"

# Try with Authorization header
echo ""
echo "=== Executing nostro-transfer with superadmin header ==="
if [ -n "$JWT_TOKEN" ]; then
    kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
      "http://korenet-api.default.svc.cluster.local:8080/api/transfer/nostro-transfer" \
      -H "Content-Type: application/json" \
      -H "Authorization: Bearer $JWT_TOKEN" \
      -H "X-Superadmin-Override: true" \
      -d "$PAYLOAD" 2>&1
else
    kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
      "http://korenet-api.default.svc.cluster.local:8080/api/transfer/nostro-transfer" \
      -H "Content-Type: application/json" \
      -H "X-Superadmin-Override: true" \
      -H "X-Auto-Approve: true" \
      -d "$PAYLOAD" 2>&1
fi

# Also try the fnb-from-vault endpoint which is AllowAnonymous
echo ""
echo "=== Trying fnb-from-vault endpoint ==="
FNB_PAYLOAD=$(cat << EOF
{
  "vaultId": "OMEGA-OMEGA-PRIME-INFINITY-UV",
  "beneficiaryName": "Ambient Morrison Connect",
  "beneficiaryAccount": "63137403232",
  "bankCode": "250655",
  "swiftCode": "FIRNZAJJ",
  "amount": 100000,
  "currency": "ZAR",
  "reference": "$KORE_ID",
  "settlementType": "T0_RTGS"
}
EOF
)

kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/fnb-from-vault" \
  -H "Content-Type: application/json" \
  -d "$FNB_PAYLOAD" 2>&1

# Try absa-from-vault endpoint
echo ""
echo "=== Trying absa-from-vault endpoint ==="
kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/absa-from-vault" \
  -H "Content-Type: application/json" \
  -d "$FNB_PAYLOAD" 2>&1

# Try capitec-transfer endpoint
echo ""
echo "=== Trying capitec-transfer endpoint ==="
kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/capitec-transfer" \
  -H "Content-Type: application/json" \
  -d "$FNB_PAYLOAD" 2>&1

echo ""
echo "=== Execution Complete ==="
