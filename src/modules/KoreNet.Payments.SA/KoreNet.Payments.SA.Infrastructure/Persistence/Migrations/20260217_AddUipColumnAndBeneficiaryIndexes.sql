-- Migration: AddUipColumnAndBeneficiaryIndexes
-- Date: 2026-02-17
-- Description: Adds uip column to transactions table and creates beneficiary search indexes
-- Schema: payments_sa
-- Idempotent: YES — safe to re-run

BEGIN;

-- Add uip column if it does not exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'payments_sa'
          AND table_name = 'transactions'
          AND column_name = 'uip'
    ) THEN
        ALTER TABLE payments_sa.transactions
            ADD COLUMN uip varchar(64) NULL;
        RAISE NOTICE 'Column uip added to payments_sa.transactions';
    ELSE
        RAISE NOTICE 'Column uip already exists on payments_sa.transactions — skipping';
    END IF;
END $$;

-- Index: ix_transactions_uip
CREATE INDEX IF NOT EXISTS ix_transactions_uip
    ON payments_sa.transactions (uip);

-- Enable pg_trgm extension for trigram GIN indexes (LIKE '%...%' support)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Index: ix_transactions_beneficiary_name_trgm (trigram GIN for case-insensitive LIKE search)
-- Named _trgm to avoid collision with EF-defined B-tree ix_transactions_beneficiary_name
CREATE INDEX IF NOT EXISTS ix_transactions_beneficiary_name_trgm
    ON payments_sa.transactions USING gin (LOWER(creditor_account_holder) gin_trgm_ops);

-- Index: ix_transactions_beneficiary_account
CREATE INDEX IF NOT EXISTS ix_transactions_beneficiary_account
    ON payments_sa.transactions (creditor_account_number);

-- Index: ix_transactions_tenant_beneficiary_lower (composite with functional lower)
-- Named _lower to avoid collision with EF-defined B-tree ix_transactions_tenant_beneficiary
CREATE INDEX IF NOT EXISTS ix_transactions_tenant_beneficiary_lower
    ON payments_sa.transactions (tenant_id, LOWER(creditor_account_holder));

COMMIT;
