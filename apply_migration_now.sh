#!/bin/bash
set -e

echo "=== Applying Migration Directly to Production Database ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')
SUBSCRIPTION_ID=$(echo $AZURE_CREDS | jq -r '.subscriptionId')

# Login to Azure
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none
az account set --subscription "$SUBSCRIPTION_ID"

# Get the connection string
echo "Fetching FabricDb connection string from Key Vault..."
CONN_STRING=$(az keyvault secret show --vault-name koreconfigsa -n "FabricDb-ConnectionString" --query "value" -o tsv)

if [ -z "$CONN_STRING" ]; then
    echo "ERROR: Could not retrieve connection string"
    exit 1
fi

echo "Connection string retrieved successfully (length: ${#CONN_STRING})"

# Export for dotnet ef
export ConnectionStrings__FabricDb="$CONN_STRING"

# Navigate to Fabric.Data
cd /home/ubuntu/repos/KoreNet/Fabric.Data

# Check if dotnet ef is installed
if ! dotnet ef --version 2>/dev/null; then
    echo "Installing dotnet-ef tool..."
    dotnet tool install --global dotnet-ef || dotnet tool update --global dotnet-ef
fi

# List pending migrations
echo ""
echo "=== Checking Pending Migrations ==="
dotnet ef migrations list --context FabricDbContext 2>&1 | tail -20 || echo "Could not list migrations"

# Apply migrations
echo ""
echo "=== Applying Migrations ==="
dotnet ef database update --context FabricDbContext --connection "$CONN_STRING" 2>&1

echo ""
echo "=== Migration Complete ==="
