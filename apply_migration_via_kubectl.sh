#!/bin/bash
set -e

echo "=== Applying Migration via kubectl to Production PostgreSQL ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for the Australia cluster (where production is running)
echo ""
echo "Getting credentials for akskorenetaustralia..."
az aks get-credentials -g korenetprod -n akskorenetaustralia --overwrite-existing --admin

# Verify we can see the postgresql pod
echo ""
echo "Checking PostgreSQL pod..."
kubectl get pod korenet-postgresql-0 -n default

# Get the PostgreSQL password from the secret
echo ""
echo "Getting PostgreSQL credentials..."
PG_PASSWORD=$(kubectl get secret korenet-postgresql -n default -o jsonpath='{.data.postgresql-password}' 2>/dev/null | base64 -d || echo "")
if [ -z "$PG_PASSWORD" ]; then
    echo "Trying alternative secret name..."
    PG_PASSWORD=$(kubectl get secret korenet-postgresql -n default -o jsonpath='{.data.password}' 2>/dev/null | base64 -d || echo "")
fi
if [ -z "$PG_PASSWORD" ]; then
    echo "Trying postgres-password..."
    PG_PASSWORD=$(kubectl get secret korenet-postgresql -n default -o jsonpath='{.data.postgres-password}' 2>/dev/null | base64 -d || echo "")
fi

echo "Password retrieved (length: ${#PG_PASSWORD})"

# List all secrets to find the right one
echo ""
echo "Available secrets:"
kubectl get secrets -n default | grep -i postgres || true

# Get secret details
echo ""
echo "PostgreSQL secret keys:"
kubectl get secret korenet-postgresql -n default -o json | jq '.data | keys' 2>/dev/null || true

# Execute SQL directly in the PostgreSQL pod
echo ""
echo "=== Applying Migration ==="
echo "Checking current Vaults table schema..."

kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -d korenet_fabric -c "
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'Vaults'
ORDER BY ordinal_position;
"

echo ""
echo "Checking if Custodian column exists..."
CUSTODIAN_EXISTS=$(kubectl exec -n default korenet-postgresql-0 -- psql -U postgres -d korenet_fabric -t -c "
SELECT COUNT(*) 
FROM information_schema.columns 
WHERE table_name = 'Vaults' AND column_name = 'Custodian';
" | tr -d ' ')

if [ "$CUSTODIAN_EXISTS" = "1" ]; then
    echo "Custodian column ALREADY EXISTS!"
else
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
    "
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
