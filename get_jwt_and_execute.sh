#!/bin/bash
set -e

echo "=== Getting JWT Secret from Azure Key Vault ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Try to get JWT secret from koreconfigsa
echo ""
echo "=== Fetching JWT-API-KEY from koreconfigsa ==="
JWT_SECRET=$(az keyvault secret show --vault-name koreconfigsa --name JWT-API-KEY --query value -o tsv 2>/dev/null || echo "")

if [ -z "$JWT_SECRET" ]; then
    echo "JWT-API-KEY not found, trying JWT-SECRET-KEY..."
    JWT_SECRET=$(az keyvault secret show --vault-name koreconfigsa --name JWT-SECRET-KEY --query value -o tsv 2>/dev/null || echo "")
fi

if [ -z "$JWT_SECRET" ]; then
    echo "JWT-SECRET-KEY not found, trying jwt-secret..."
    JWT_SECRET=$(az keyvault secret show --vault-name koreconfigsa --name jwt-secret --query value -o tsv 2>/dev/null || echo "")
fi

if [ -z "$JWT_SECRET" ]; then
    echo "jwt-secret not found, listing available secrets..."
    az keyvault secret list --vault-name koreconfigsa --query "[].name" -o tsv 2>/dev/null | head -20
fi

if [ -n "$JWT_SECRET" ]; then
    echo "Found JWT secret (length: ${#JWT_SECRET})"
    # Export for Python script
    export JWT_SECRET_KEY="$JWT_SECRET"
fi

# Also get LICK HMAC key
echo ""
echo "=== Fetching KORE-LICK-HMAC-KEY ==="
LICK_KEY=$(az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv 2>/dev/null || echo "")

if [ -n "$LICK_KEY" ]; then
    echo "Found LICK HMAC key (length: ${#LICK_KEY})"
    export KORE_LICK_HMAC_KEY="$LICK_KEY"
fi

echo ""
echo "=== Secrets Retrieved ==="
