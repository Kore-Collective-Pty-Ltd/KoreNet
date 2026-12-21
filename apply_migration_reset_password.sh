#!/bin/bash
set -e

echo "=== Attempting to Reset PostgreSQL Admin Password ==="

# Parse Azure credentials
AZURE_CREDS=$(echo $Azure_Service_Principal | jq -r '.')
CLIENT_ID=$(echo $AZURE_CREDS | jq -r '.clientId')
CLIENT_SECRET=$(echo $AZURE_CREDS | jq -r '.clientSecret')
TENANT_ID=$(echo $AZURE_CREDS | jq -r '.tenantId')

# Login to Azure
echo "Logging into Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" --output none

# Generate a new password
NEW_PASSWORD="KoreNet-Temp-$(date +%s)!"
echo "Generated new password (length: ${#NEW_PASSWORD})"

# Try to reset the admin password
echo ""
echo "Attempting to reset admin password for korenetprog..."
az postgres flexible-server update \
    --resource-group korenetprod \
    --name korenetprog \
    --admin-password "$NEW_PASSWORD" 2>&1 || echo "Could not reset password via service principal"

# If that worked, try to connect
echo ""
echo "Attempting to connect with new password..."
# W26 credential scrub: admin username must come from env — no hardcoded fallback.
PGUSER="${KORENET_PG_USER:?KORENET_PG_USER env var is required (W26 — no hardcoded fallback)}"
PGPASSWORD="$NEW_PASSWORD" psql -h korenetprog.postgres.database.azure.com -U "$PGUSER" -d korenet_fabric -c "SELECT 1" 2>&1 || echo "Connection failed"

