#!/bin/bash
set -e

echo "=== Applying VaultRecord Entity Columns ==="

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

# Add the exact columns from VaultRecord.cs entity model
echo ""
echo "=== Adding VaultRecord Entity Columns ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
-- From VaultRecord.cs entity model
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableInfinityFeatures\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"OrganizationType\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"IntegrationTags\\\" TEXT;
\""

echo ""
echo "=== Verifying Schema ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'Vaults' AND column_name IN ('EnableInfinityFeatures', 'OrganizationType', 'IntegrationTags', 'EnableDrawdownManagement', 'EnableImmediateSettlement', 'Custodian')
ORDER BY column_name;
\""

echo ""
echo "=== VaultRecord Columns Migration Complete ==="
