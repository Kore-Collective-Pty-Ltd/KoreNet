#!/bin/bash
set -e

echo "=== Applying Migration to akskoreneet/default/korenet-postgresql-0 ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet (main production cluster)
echo ""
echo "Getting credentials for akskoreneet..."
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin

# Verify we can see the postgresql pod
echo ""
echo "Checking PostgreSQL pod..."
kubectl get pod korenet-postgresql-0 -n default

# Check current schema
echo ""
echo "=== Current Vaults Table Schema ==="
kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -d korenet_fabric -c "
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'Vaults'
ORDER BY ordinal_position;
"

# Check if Custodian column exists
echo ""
echo "Checking if Custodian column exists..."
CUSTODIAN_EXISTS=$(kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -d korenet_fabric -t -c "
SELECT COUNT(*) 
FROM information_schema.columns 
WHERE table_name = 'Vaults' AND column_name = 'Custodian';
" | tr -d ' ')

echo "Custodian exists check result: '$CUSTODIAN_EXISTS'"

if [ "$CUSTODIAN_EXISTS" = "1" ]; then
    echo ""
    echo "*** Custodian column ALREADY EXISTS! ***"
else
    echo ""
    echo "Custodian column does NOT exist. Adding it now..."
    
    kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -d korenet_fabric -c "
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"Custodian\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"OwnerId\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"OwnerType\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"ParentVaultId\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"VaultType\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"Status\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"Metadata\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"Tags\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"IsActive\" BOOLEAN DEFAULT TRUE;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"CreatedBy\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"ModifiedBy\" TEXT;
    ALTER TABLE \"Vaults\" ADD COLUMN IF NOT EXISTS \"ModifiedAt\" TIMESTAMP WITH TIME ZONE;
    "
    
    echo ""
    echo "Recording migration in __EFMigrationsHistory..."
    kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -d korenet_fabric -c "
    INSERT INTO \"__EFMigrationsHistory\" (\"MigrationId\", \"ProductVersion\")
    VALUES ('20251129111700_AddVaultMissingColumns', '8.0.0')
    ON CONFLICT (\"MigrationId\") DO NOTHING;
    " || echo "Could not record migration (table may not exist)"
fi

echo ""
echo "=== Verifying Migration ==="
kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -d korenet_fabric -c "
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'Vaults'
ORDER BY ordinal_position;
"

echo ""
echo "=== Migration Complete ==="
