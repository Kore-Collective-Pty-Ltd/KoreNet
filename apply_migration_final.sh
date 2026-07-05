#!/bin/bash
set -e

echo "=== Applying Migration to korenet database ==="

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

# Get the password from secret
PG_PASSWORD=$(kubectl get secret korenet-postgresql -n default -o jsonpath='{.data.postgres-password}' | base64 -d)
echo "Password retrieved (length: ${#PG_PASSWORD})"

# Check current schema in korenet database
echo ""
echo "=== Checking Current Schema in 'korenet' database ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'Vaults'
ORDER BY ordinal_position;
\""

# Check if Custodian column exists
echo ""
echo "=== Checking if Custodian Column Exists ==="
CUSTODIAN_EXISTS=$(kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -t -c \"
SELECT COUNT(*) 
FROM information_schema.columns 
WHERE table_name = 'Vaults' AND column_name = 'Custodian';
\"" | tr -d ' \n')

echo "Custodian exists: '$CUSTODIAN_EXISTS'"

if [ "$CUSTODIAN_EXISTS" = "1" ]; then
    echo ""
    echo "*** Custodian column ALREADY EXISTS! ***"
else
    echo ""
    echo "=== Adding Missing Columns ==="
    kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"Custodian\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"OwnerId\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"OwnerType\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"ParentVaultId\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"VaultType\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"Status\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"Metadata\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"Tags\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"IsActive\\\" BOOLEAN DEFAULT TRUE;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"CreatedBy\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"ModifiedBy\\\" TEXT;
    ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"ModifiedAt\\\" TIMESTAMP WITH TIME ZONE;
    \""
    
    echo ""
    echo "=== Recording Migration in History ==="
    kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
    INSERT INTO \\\"__EFMigrationsHistory\\\" (\\\"MigrationId\\\", \\\"ProductVersion\\\")
    VALUES ('20251129111700_AddVaultMissingColumns', '8.0.0')
    ON CONFLICT (\\\"MigrationId\\\") DO NOTHING;
    \"" || echo "Could not record migration (table may not exist)"
fi

echo ""
echo "=== Verifying Migration ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'Vaults'
ORDER BY ordinal_position;
\""

echo ""
echo "=== Migration Complete ==="
