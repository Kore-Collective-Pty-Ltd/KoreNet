#!/bin/bash
set -e

echo "=== Getting Database Connection from Azure Key Vault ==="

# Get the FabricDb connection string from Key Vault
echo "Fetching FabricDb-ConnectionString from koreconfigsa..."
DB_CONN=$(az keyvault secret show --vault-name koreconfigsa --name FabricDb-ConnectionString --query value -o tsv 2>/dev/null || echo "")

if [ -z "$DB_CONN" ]; then
    echo "FabricDb-ConnectionString not found, trying alternative names..."
    az keyvault secret list --vault-name koreconfigsa --query "[].name" -o tsv | head -30
else
    echo "Found connection string (first 50 chars): ${DB_CONN:0:50}..."
    echo ""
    echo "Full connection string saved to env var"
    export FABRIC_DB_CONN="$DB_CONN"
fi
