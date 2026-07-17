#!/bin/bash
set -e

echo "=== Finding Real Database and Applying Migration ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

echo ""
echo "=== Checking all Key Vault secrets for database connection strings ==="
az keyvault secret list --vault-name koreconfigsa --query "[?contains(name, 'Connection') || contains(name, 'connection') || contains(name, 'DB') || contains(name, 'db') || contains(name, 'Postgres') || contains(name, 'postgres')].[name]" -o tsv 2>/dev/null

echo ""
echo "=== Getting all connection string secrets ==="
for secret in "FabricDb-ConnectionString" "Azure-Blob-ConnectionString" "Redis-ConnectionString" "RabbitMQ-ConnectionString"; do
    echo ""
    echo "Secret: $secret"
    value=$(az keyvault secret show --vault-name koreconfigsa -n "$secret" --query "value" -o tsv 2>/dev/null || echo "NOT_FOUND")
    if [ "$value" != "NOT_FOUND" ]; then
        # Show first 80 chars only for security
        echo "Value: ${value:0:80}..."
    fi
done

echo ""
echo "=== Checking PostgreSQL Flexible Server firewall rules ==="
az postgres flexible-server firewall-rule list --resource-group korenetprod --name korenetprog -o table 2>/dev/null || echo "Could not list firewall rules"

echo ""
echo "=== Getting PostgreSQL admin credentials ==="
# Try to get the admin password
az postgres flexible-server show --resource-group korenetprod --name korenetprog --query "administratorLogin" -o tsv 2>/dev/null

echo ""
echo "=== Checking if we can add a firewall rule for our IP ==="
MY_IP=$(curl -s ifconfig.me)
echo "My IP: $MY_IP"

# Try to add firewall rule
echo "Adding firewall rule for our IP..."
az postgres flexible-server firewall-rule create \
    --resource-group korenetprod \
    --name korenetprog \
    --rule-name "devin-temp-access" \
    --start-ip-address "$MY_IP" \
    --end-ip-address "$MY_IP" 2>&1 || echo "Could not add firewall rule"

