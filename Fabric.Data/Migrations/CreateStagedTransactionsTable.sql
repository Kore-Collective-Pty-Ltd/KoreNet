-- Migration: Create StagedTransactions table
-- Description: Stores staged (two-phase commit) transactions with states: Prepared=0, Committed=1, Aborted=2
-- Created: 2024-12-07

-- Create StagedTransactions table (uses PascalCase as per entity definition)
CREATE TABLE IF NOT EXISTS "StagedTransactions" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "VaultId" VARCHAR(128) NOT NULL,
    "Type" VARCHAR(32) NOT NULL,
    "Amount" DECIMAL(38,18) NOT NULL DEFAULT 0,
    "Currency" VARCHAR(16) NOT NULL,
    "State" INTEGER NOT NULL DEFAULT 0,
    "PreparedAt" TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    "ExpiresAt" TIMESTAMP WITH TIME ZONE,
    "PreparedBy" VARCHAR(128),
    "ApprovalsJson" TEXT,
    "MetadataJson" TEXT,
    "RowVersion" BYTEA
);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS "idx_StagedTransactions_VaultId" ON "StagedTransactions"("VaultId");
CREATE INDEX IF NOT EXISTS "idx_StagedTransactions_State" ON "StagedTransactions"("State");
CREATE INDEX IF NOT EXISTS "idx_StagedTransactions_Type" ON "StagedTransactions"("Type");
CREATE INDEX IF NOT EXISTS "idx_StagedTransactions_Currency" ON "StagedTransactions"("Currency");
CREATE INDEX IF NOT EXISTS "idx_StagedTransactions_PreparedAt" ON "StagedTransactions"("PreparedAt");

-- Add table comment
COMMENT ON TABLE "StagedTransactions" IS 'Stores staged (two-phase commit) transactions with states: Prepared=0, Committed=1, Aborted=2. Used by sp_reanchor_ledger_transactions to detect and repair missing KoreID linkages for committed transactions.';
