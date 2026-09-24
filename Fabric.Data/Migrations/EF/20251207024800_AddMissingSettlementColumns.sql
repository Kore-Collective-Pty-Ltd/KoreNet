-- Migration: AddMissingSettlementColumns
-- Date: 2025-12-07
-- Purpose: Add missing columns to settlement_transactions for vault reconciliation
-- 
-- This migration adds columns that exist in the EF model but are missing from production:
-- - vault_id: Links settlements to vaults for reconciliation
-- - reconciled_at: Tracks when a settlement was reconciled
-- - settlement_reference, branch_code, gl_account, description, metadata, posted_at, last_error

-- Add vault_id column for vault-to-settlement reconciliation
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS vault_id VARCHAR(100);

-- Add reconciled_at column for tracking reconciliation status
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS reconciled_at TIMESTAMP WITH TIME ZONE;

-- Add settlement_reference column
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS settlement_reference VARCHAR(100);

-- Add branch_code column
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS branch_code VARCHAR(20);

-- Add gl_account column
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS gl_account VARCHAR(50);

-- Add description column
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS description VARCHAR(500);

-- Add metadata column (if not exists - production may have it)
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS metadata TEXT;

-- Add posted_at column
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS posted_at TIMESTAMP WITH TIME ZONE;

-- Add last_error column
ALTER TABLE settlement_transactions 
ADD COLUMN IF NOT EXISTS last_error VARCHAR(1000);

-- Create index on vault_id for efficient reconciliation queries
CREATE INDEX IF NOT EXISTS idx_settlement_transactions_vault_id 
ON settlement_transactions(vault_id);

-- Create index on reconciled_at for tracking unreconciled transactions
CREATE INDEX IF NOT EXISTS idx_settlement_transactions_reconciled_at 
ON settlement_transactions(reconciled_at);

-- Record migration in EF history
INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20251207024800_AddMissingSettlementColumns', '9.0.0')
ON CONFLICT ("MigrationId") DO NOTHING;

-- Verify the columns were added
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'settlement_transactions' 
AND column_name IN ('vault_id', 'reconciled_at', 'settlement_reference', 'branch_code', 'gl_account', 'description', 'metadata', 'posted_at', 'last_error')
ORDER BY column_name;
