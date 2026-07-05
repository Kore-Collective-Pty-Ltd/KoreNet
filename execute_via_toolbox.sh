#!/bin/bash
set -e

echo "=== Deploying Toolbox Pod for Server-Side Payment Execution ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet
echo "Getting AKS credentials..."
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin 2>/dev/null

# Check if toolbox pod exists, if not create it
echo ""
echo "=== Checking for toolbox pod ==="
if ! kubectl get pod toolbox -n default 2>/dev/null; then
    echo "Creating toolbox pod..."
    kubectl run toolbox --image=curlimages/curl:latest --restart=Never --command -- sleep 3600 -n default
    echo "Waiting for toolbox pod to be ready..."
    kubectl wait --for=condition=Ready pod/toolbox -n default --timeout=60s
fi

# Get the korenet-api service ClusterIP
echo ""
echo "=== Getting korenet-api service details ==="
kubectl get svc korenet-api -n default 2>/dev/null || kubectl get svc -n default | grep -i api

# Execute payment via toolbox pod to korenet-api service
echo ""
echo "=== Executing Payment via Toolbox Pod ==="

# Generate payment payload
KORE_ID="KORE-TXN-$(date +%s)-TOOLBOX"
UETR=$(cat /proc/sys/kernel/random/uuid)

PAYLOAD=$(cat << EOF
{
  "sourceVaultId": "OMEGA-OMEGA-PRIME-INFINITY-UV",
  "beneficiaryName": "Ambient Morrison Connect",
  "beneficiaryAccount": "63137403232",
  "bankCode": "250655",
  "swiftCode": "FIRNZAJJ",
  "amount": 100000,
  "currency": "ZAR",
  "reference": "FNB-100K-$KORE_ID",
  "settlementType": "T0_RTGS",
  "koreId": "$KORE_ID",
  "uetr": "$UETR"
}
EOF
)

echo "KoreID: $KORE_ID"
echo "UETR: $UETR"
echo ""

# Try nostro-transfer endpoint
echo "=== Trying nostro-transfer endpoint ==="
kubectl exec toolbox -n default -- curl -s -X POST \
  "http://korenet-api:8080/api/transfer/nostro-transfer" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1 || echo "nostro-transfer failed"

echo ""
echo "=== Trying vault-to-account endpoint ==="
kubectl exec toolbox -n default -- curl -s -X POST \
  "http://korenet-api:8080/api/transfer/vault-to-account" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1 || echo "vault-to-account failed"

echo ""
echo "=== Trying straight-bank-transfer endpoint ==="
kubectl exec toolbox -n default -- curl -s -X POST \
  "http://korenet-api:8080/api/transfer/straight-bank-transfer" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1 || echo "straight-bank-transfer failed"

echo ""
echo "=== Server-Side Execution Complete ==="
