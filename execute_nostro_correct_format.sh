#!/bin/bash
set -e

echo "=== Executing Nostro Transfer with Correct Format ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin 2>/dev/null

# First, create a destination vault for FNB account
PG_PASSWORD=$(kubectl get secret korenet-postgresql -n default -o jsonpath='{.data.postgres-password}' | base64 -d)

echo ""
echo "=== Creating FNB Destination Vault ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
INSERT INTO \\\"Vaults\\\" (
    \\\"Id\\\", \\\"Balance\\\", \\\"Currency\\\", \\\"VaultName\\\", \\\"VaultType\\\", \\\"OrganizationType\\\",
    \\\"EnableInfinityFeatures\\\", \\\"EnableImmediateSettlement\\\",
    \\\"Custodian\\\", \\\"IsPayLockXVault\\\", \\\"MultiSigThreshold\\\", \\\"WeeklyLimit\\\", \\\"DailyLimit\\\", \\\"PerTxLimit\\\",
    \\\"CreatedAt\\\", \\\"LastModified\\\", \\\"IsLocked\\\", \\\"FnbIntegrationEnabled\\\", \\\"EnableT0Settlement\\\",
    \\\"LinkedBankAccount\\\", \\\"LinkedBankCode\\\", \\\"LinkedSwiftCode\\\"
) VALUES (
    'FNB-AMBIENT-MORRISON-63137403232', 0, 'ZAR', 'Ambient Morrison Connect FNB', 0, 0,
    FALSE, TRUE,
    'FNB', FALSE, 1, 10000000, 2000000, 500000,
    NOW(), NOW(), FALSE, TRUE, TRUE,
    '63137403232', '250655', 'FIRNZAJJ'
) ON CONFLICT (\\\"Id\\\") DO NOTHING;
\""

# Generate payment identifiers
KORE_ID="KORE-TXN-$(date +%s)-NOSTRO"
UETR=$(cat /proc/sys/kernel/random/uuid)

echo ""
echo "=== Payment Details ==="
echo "KoreID: $KORE_ID"
echo "UETR: $UETR"

# Create correct nostro-transfer payload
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
  "authorizedSigners": ["bryan-maiden"],
  "generateSwiftMT103": true,
  "enableAuditTrail": true,
  "complianceLevel": "ENHANCED",
  "beneficiaryCountry": "SOUTH AFRICA"
}
EOF
)

echo ""
echo "Payload: $PAYLOAD"

echo ""
echo "=== Executing nostro-transfer via toolbox ==="
kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/nostro-transfer" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1

echo ""
echo "=== Execution Complete ==="
