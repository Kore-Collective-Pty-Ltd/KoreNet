#!/bin/bash
set -e

echo "=== Executing All 3 Approaches in Parallel ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')
SUBSCRIPTION_ID=$(echo $AZURE_CREDS | jq -r '.subscriptionId')

# Login to Azure
echo "=== Azure Login ==="
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none
az account set --subscription "$SUBSCRIPTION_ID"

echo ""
echo "=== APPROACH 3: Get Database Connection String from Key Vault ==="
echo "Listing secrets in koreconfigsa..."
az keyvault secret list --vault-name koreconfigsa --query "[].name" -o tsv 2>/dev/null | head -30 || echo "Failed to list secrets"

echo ""
echo "Trying to get FabricDb connection string..."
for secret_name in "FabricDb-ConnectionString" "FabricDbConnectionString" "Fabric-ConnectionString" "PostgreSQL-ConnectionString" "postgres-connection-string" "ConnectionStrings--FabricDb"; do
    echo "Trying: $secret_name"
    result=$(az keyvault secret show --vault-name koreconfigsa -n "$secret_name" --query "value" -o tsv 2>/dev/null || echo "NOT_FOUND")
    if [ "$result" != "NOT_FOUND" ] && [ -n "$result" ]; then
        echo "FOUND: $secret_name"
        # Don't print the actual connection string for security
        echo "Connection string retrieved (length: ${#result})"
        export FABRIC_DB_CONNECTION="$result"
        break
    fi
done

echo ""
echo "=== APPROACH 2: List All AKS Clusters ==="
az aks list -o table 2>/dev/null || echo "Failed to list AKS clusters"

echo ""
echo "=== Check App Services ==="
az webapp list -o table 2>/dev/null | head -20 || echo "Failed to list App Services"

echo ""
echo "=== Check Azure Database for PostgreSQL ==="
az postgres server list -o table 2>/dev/null || echo "No classic PostgreSQL servers"
az postgres flexible-server list -o table 2>/dev/null || echo "No flexible PostgreSQL servers"

