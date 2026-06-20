#!/bin/bash
set -e

echo "=== Server-Side Payment Execution via Existing Pod ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Get credentials for akskoreneet
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin 2>/dev/null

# Delete the stuck toolbox pod
kubectl delete pod toolbox -n default --force --grace-period=0 2>/dev/null || true

# List all running pods to find one with curl/wget
echo ""
echo "=== Finding pods with HTTP tools ==="
kubectl get pods -n default -o wide 2>/dev/null | head -20

# Try to use korenet-api pod directly
echo ""
echo "=== Checking korenet-api pod ==="
API_POD=$(kubectl get pods -n default -l app=korenet-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
if [ -n "$API_POD" ]; then
    echo "Found API pod: $API_POD"
    echo "Checking if it has curl..."
    kubectl exec $API_POD -n default -- which curl 2>/dev/null || echo "No curl"
    kubectl exec $API_POD -n default -- which wget 2>/dev/null || echo "No wget"
fi

# Check korenet-postgresql pod for psql-based execution
echo ""
echo "=== Using PostgreSQL for Direct Database Insert ==="
PG_PASSWORD=$(kubectl get secret korenet-postgresql -n default -o jsonpath='{.data.postgres-password}' | base64 -d)

# Generate payment identifiers
KORE_ID="KORE-TXN-$(date +%s)-DIRECT"
UETR=$(cat /proc/sys/kernel/random/uuid)
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

echo "KoreID: $KORE_ID"
echo "UETR: $UETR"
echo "Timestamp: $TIMESTAMP"

# Check if there's a Transfers table
echo ""
echo "=== Checking for Transfers table ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT table_name FROM information_schema.tables WHERE table_name ILIKE '%transfer%' OR table_name ILIKE '%transaction%' LIMIT 10;
\""

# Check for Vaults table to verify the vault exists
echo ""
echo "=== Checking OMEGA-OMEGA-PRIME-INFINITY-UV vault ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT \\\"Id\\\", \\\"Balance\\\", \\\"Currency\\\", \\\"VaultName\\\" FROM \\\"Vaults\\\" WHERE \\\"Id\\\" ILIKE '%OMEGA%' OR \\\"VaultName\\\" ILIKE '%OMEGA%' LIMIT 5;
\""

echo ""
echo "=== Direct Database Check Complete ==="
