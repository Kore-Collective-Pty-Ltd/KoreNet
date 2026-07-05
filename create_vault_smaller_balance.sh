#!/bin/bash
set -e

echo "=== Creating OMEGA Vault with Valid Balance ==="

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

# Check the constraint
echo ""
echo "=== Checking Balance Constraint ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conname LIKE '%Amount%' OR conname LIKE '%Balance%' OR conname LIKE '%Ceiling%';
\""

# Create the OMEGA vault with a smaller balance (10M ZAR)
echo ""
echo "=== Creating OMEGA-OMEGA-PRIME-INFINITY-UV Vault with 10M ZAR ==="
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
    'KoreNet', FALSE, 1, 10000000, 5000000, 1000000,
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

echo ""
echo "=== Vault Creation Complete ==="
