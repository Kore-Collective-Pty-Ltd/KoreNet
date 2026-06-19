#!/bin/bash
set -e

echo "=== Applying Additional Migration - EnableDrawdownManagement ==="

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

# Add the EnableDrawdownManagement column and any other missing columns
echo ""
echo "=== Adding Missing Columns ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableDrawdownManagement\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"DrawdownLimit\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"DrawdownPeriod\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LastDrawdownDate\\\" TIMESTAMP WITH TIME ZONE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"TotalDrawdownAmount\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"RemainingDrawdownLimit\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"DrawdownResetDate\\\" TIMESTAMP WITH TIME ZONE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"AutoApprovalEnabled\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"RequiresMultiSig\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"MinSignatures\\\" INTEGER DEFAULT 1;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"MaxTransactionAmount\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"DailyTransactionLimit\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"MonthlyTransactionLimit\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"AllowedCurrencies\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"AllowedBanks\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"ComplianceLevel\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"KycStatus\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"AmlStatus\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"SanctionsStatus\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LastComplianceCheck\\\" TIMESTAMP WITH TIME ZONE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"NextComplianceCheck\\\" TIMESTAMP WITH TIME ZONE;
\""

echo ""
echo "=== Verifying Schema ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'Vaults'
ORDER BY ordinal_position;
\""

echo ""
echo "=== Additional Migration Complete ==="
