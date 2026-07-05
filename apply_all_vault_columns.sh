#!/bin/bash
set -e

echo "=== Applying ALL Missing Vault Columns ==="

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

# Add ALL possible missing columns based on common vault entity patterns
echo ""
echo "=== Adding ALL Missing Columns ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
-- Settlement columns
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableImmediateSettlement\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"SettlementMode\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"SettlementPriority\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"DefaultSettlementType\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"SettlementCutoffTime\\\" TIME;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableT0Settlement\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableFlashSettlement\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableRTGS\\\" BOOLEAN DEFAULT TRUE;

-- Bank integration columns
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LinkedBankAccount\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LinkedBankCode\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LinkedBranchCode\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LinkedSwiftCode\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LinkedIban\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"BankIntegrationEnabled\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"FnbIntegrationEnabled\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"InvestecIntegrationEnabled\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"AbsaIntegrationEnabled\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"StandardBankIntegrationEnabled\\\" BOOLEAN DEFAULT FALSE;

-- Nostro/Vostro columns
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"IsNostroAccount\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"IsVostroAccount\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"NostroAccountId\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"VostroAccountId\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"CorrespondentBankId\\\" TEXT;

-- Transfer limits and controls
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableTransferLimits\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"TransferLimitDaily\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"TransferLimitWeekly\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"TransferLimitMonthly\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"TransferLimitPerTransaction\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"RemainingDailyLimit\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"RemainingWeeklyLimit\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"RemainingMonthlyLimit\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LimitResetDate\\\" TIMESTAMP WITH TIME ZONE;

-- Approval and authorization
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"RequiresApproval\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"ApprovalThreshold\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"ApproverIds\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"AutoApproveBelow\\\" DECIMAL(18,2);
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EnableAutoApproval\\\" BOOLEAN DEFAULT FALSE;

-- LICK and security
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LickEnabled\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LickKeyId\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LickSignatureRequired\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"SecurityLevel\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EncryptionKeyId\\\" TEXT;

-- Blockchain and anchoring
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"BlockchainAnchoringEnabled\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LastAnchorHash\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LastAnchorTimestamp\\\" TIMESTAMP WITH TIME ZONE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"AnchorChain\\\" TEXT;

-- ULL integration
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"UllEnabled\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"UllBroadcastEnabled\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LastUllSync\\\" TIMESTAMP WITH TIME ZONE;

-- Escrow and smart contracts
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EscrowEnabled\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"EscrowContractId\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"SmartContractAddress\\\" TEXT;

-- Pairing and relationships
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"MasterVaultId\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"IsMasterVault\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"PairingEnabled\\\" BOOLEAN DEFAULT TRUE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"LinkedVaultIds\\\" TEXT;

-- Miscellaneous
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"Description\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"Notes\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"ExternalReference\\\" TEXT;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"Version\\\" INTEGER DEFAULT 1;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"IsDeleted\\\" BOOLEAN DEFAULT FALSE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"DeletedAt\\\" TIMESTAMP WITH TIME ZONE;
ALTER TABLE \\\"Vaults\\\" ADD COLUMN IF NOT EXISTS \\\"DeletedBy\\\" TEXT;
\""

echo ""
echo "=== Verifying Schema (Column Count) ==="
kubectl exec -n default korenet-postgresql-0 -- bash -c "PGPASSWORD='$PG_PASSWORD' psql -U postgres -d korenet -c \"
SELECT COUNT(*) as column_count
FROM information_schema.columns 
WHERE table_name = 'Vaults';
\""

echo ""
echo "=== All Vault Columns Migration Complete ==="
