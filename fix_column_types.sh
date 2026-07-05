#!/bin/bash
set -e

echo "=== Fixing Column Types (TEXT -> INTEGER for enums) ==="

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

# Fix the column types - drop TEXT columns and recreate as INTEGER
echo ""
echo "=== Fixing VaultType and OrganizationType columns ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
-- Drop the TEXT columns and recreate as INTEGER
ALTER TABLE \\\"Vaults\\\" DROP COLUMN IF EXISTS \\\"VaultType\\\";
ALTER TABLE \\\"Vaults\\\" DROP COLUMN IF EXISTS \\\"OrganizationType\\\";

-- Recreate as INTEGER (enum backing type)
ALTER TABLE \\\"Vaults\\\" ADD COLUMN \\\"VaultType\\\" INTEGER DEFAULT 0;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN \\\"OrganizationType\\\" INTEGER DEFAULT 0;
\""

echo ""
echo "=== Verifying Column Types ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'Vaults' AND column_name IN ('VaultType', 'OrganizationType', 'EnableInfinityFeatures', 'EnableDrawdownManagement', 'EnableImmediateSettlement', 'Custodian')
ORDER BY column_name;
\""

echo ""
echo "=== Column Type Fix Complete ==="
