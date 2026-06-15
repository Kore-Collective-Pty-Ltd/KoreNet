#!/bin/bash
set -e

echo "=== Checking Available Vaults and Executing Payment ==="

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

# List all vaults
echo ""
echo "=== All Available Vaults ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT \\\"Id\\\", \\\"Balance\\\", \\\"Currency\\\", \\\"VaultName\\\" FROM \\\"Vaults\\\" ORDER BY \\\"Balance\\\" DESC LIMIT 20;
\""

# Check vault columns
echo ""
echo "=== Vault Table Columns ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'Vaults' ORDER BY ordinal_position;
\""

# Try using korenet-toolbox-exec for HTTP calls
echo ""
echo "=== Testing korenet-toolbox-exec pod ==="
kubectl exec korenet-toolbox-exec -n default -- curl --version 2>/dev/null || echo "No curl in toolbox-exec"
kubectl exec korenet-toolbox-exec -n default -- wget --version 2>/dev/null | head -1 || echo "No wget in toolbox-exec"

echo ""
echo "=== Check Complete ==="
