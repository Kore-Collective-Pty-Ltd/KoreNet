#!/bin/bash
set -e

echo "=== Creating OMEGA Vault with Valid Limits ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin 2>/dev/null

# Get the password from secret
PG_PASSWORD=$(kubectl get secret korenet-postgresql -n default -o jsonpath='{.data.postgres-password}' | base64 -d)

# Create the OMEGA vault with valid limits (WeeklyLimit <= 10M, DailyLimit <= 2M)
echo ""
echo "=== Creating OMEGA-OMEGA-PRIME-INFINITY-UV Vault ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
INSERT INTO \\\"Vaults\\\" (
    \\\"Id\\\", \\\"Balance\\\", \\\"Currency\\\", \\\"VaultName\\\", \\\"VaultType\\\", \\\"OrganizationType\\\",
    \\\"EnableInfinityFeatures\\\", \\\"EnableDrawdownManagement\\\", \\\"EnableImmediateSettlement\\\",
    \\\"Custodian\\\", \\\"IsPayLockXVault\\\", \\\"MultiSigThreshold\\\", \\\"WeeklyLimit\\\", \\\"DailyLimit\\\", \\\"PerTxLimit\\\",
    \\\"CreatedAt\\\", \\\"LastModified\\\", \\\"IsLocked\\\", \\\"FnbIntegrationEnabled\\\", \\\"EnableT0Settlement\\\",
    \\\"EnableFlashSettlement\\\", \\\"EnableRTGS\\\", \\\"LinkedBankCode\\\", \\\"LinkedSwiftCode\\\", \\\"LickEnabled\\\"
) VALUES (
    'OMEGA-OMEGA-PRIME-INFINITY-UV', 10000000, 'ZAR', 'Omega Omega Prime Infinity UV', 5, 5,
    TRUE, TRUE, TRUE,
    'KoreNet', FALSE, 1, 10000000, 2000000, 500000,
    NOW(), NOW(), FALSE, TRUE, TRUE,
    TRUE, TRUE, '250655', 'FIRNZAJJ', TRUE
) ON CONFLICT (\\\"Id\\\") DO UPDATE SET
    \\\"Balance\\\" = 10000000,
    \\\"EnableInfinityFeatures\\\" = TRUE,
    \\\"EnableImmediateSettlement\\\" = TRUE,
    \\\"FnbIntegrationEnabled\\\" = TRUE;
\""

# Verify vault creation
echo ""
echo "=== Verifying OMEGA Vault ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT \\\"Id\\\", \\\"Balance\\\", \\\"Currency\\\", \\\"VaultName\\\", \\\"EnableInfinityFeatures\\\", \\\"FnbIntegrationEnabled\\\" 
FROM \\\"Vaults\\\" WHERE \\\"Id\\\" = 'OMEGA-OMEGA-PRIME-INFINITY-UV';
\""

# Now execute payment via toolbox
echo ""
echo "=== Executing Payment via Toolbox Pod ==="

KORE_ID="KORE-TXN-$(date +%s)-FNB100K"
UETR=$(cat /proc/sys/kernel/random/uuid)

echo "KoreID: $KORE_ID"
echo "UETR: $UETR"

PAYLOAD="{\"sourceVaultId\":\"OMEGA-OMEGA-PRIME-INFINITY-UV\",\"beneficiaryName\":\"Ambient Morrison Connect\",\"beneficiaryAccount\":\"63137403232\",\"bankCode\":\"250655\",\"swiftCode\":\"FIRNZAJJ\",\"amount\":100000,\"currency\":\"ZAR\",\"reference\":\"FNB-100K-$KORE_ID\",\"settlementType\":\"T0_RTGS\",\"koreId\":\"$KORE_ID\",\"uetr\":\"$UETR\"}"

echo ""
echo "=== Trying nostro-transfer via toolbox ==="
kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/nostro-transfer" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1

echo ""
echo "=== Trying vault-to-account via toolbox ==="
kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/vault-to-account" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1

echo ""
echo "=== Trying straight-bank-transfer via toolbox ==="
kubectl exec korenet-toolbox-exec -n default -- curl -s -X POST \
  "http://korenet-api.default.svc.cluster.local:8080/api/transfer/straight-bank-transfer" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD" 2>&1

echo ""
echo "=== Execution Complete ==="
