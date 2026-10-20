-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Migration: 20260617_transaction_party_references
-- Database: korenet_persistence
-- Purpose: First-class party, bank, and payment-reference columns on transactions
--          plus normalized settlement party / reference tables for connectors.

BEGIN;

-- ---------------------------------------------------------------------------
-- transactions: party + reference columns
-- ---------------------------------------------------------------------------

ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS sender_bank TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS sender_account TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS receiver_bank TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_bank TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS transaction_reference TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS end_to_end_id TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS payment_reference TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS reference_line TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS remittance_info TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS runbook_id TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS purpose_code TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS gfo_protocol TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS settlement TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS correlation_id TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS payment_key TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS rail TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS label TEXT;

CREATE INDEX IF NOT EXISTS idx_txn_transaction_reference ON transactions (transaction_reference);
CREATE INDEX IF NOT EXISTS idx_txn_correlation_id ON transactions (correlation_id);
CREATE INDEX IF NOT EXISTS idx_txn_payment_key ON transactions (payment_key);
CREATE INDEX IF NOT EXISTS idx_txn_runbook_id ON transactions (runbook_id);
CREATE INDEX IF NOT EXISTS idx_txn_sender_receiver_bic ON transactions (sender_bic, receiver_bic);

-- ---------------------------------------------------------------------------
-- Normalized settlement party snapshot (1:1 with transactions)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS transaction_settlement_parties (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    uetr TEXT,
    sender_bic TEXT,
    sender_bank TEXT,
    sender_account TEXT,
    receiver_bic TEXT,
    receiver_bank TEXT,
    beneficiary_name TEXT,
    beneficiary_account TEXT,
    beneficiary_bic TEXT,
    beneficiary_bank TEXT,
    rail TEXT,
    amount NUMERIC(20, 2),
    currency TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tsp_uetr ON transaction_settlement_parties (uetr);
CREATE INDEX IF NOT EXISTS idx_tsp_sender_bic ON transaction_settlement_parties (sender_bic);
CREATE INDEX IF NOT EXISTS idx_tsp_receiver_bic ON transaction_settlement_parties (receiver_bic);
CREATE INDEX IF NOT EXISTS idx_tsp_beneficiary_account ON transaction_settlement_parties (beneficiary_account);

-- ---------------------------------------------------------------------------
-- Normalized payment reference snapshot (1:1 with transactions)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS transaction_payment_references (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    transaction_reference TEXT,
    end_to_end_id TEXT,
    payment_reference TEXT,
    reference_line TEXT,
    remittance_info TEXT,
    runbook_id TEXT,
    purpose_code TEXT,
    gfo_protocol TEXT,
    settlement TEXT,
    correlation_id TEXT,
    payment_key TEXT,
    label TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tpr_transaction_reference ON transaction_payment_references (transaction_reference);
CREATE INDEX IF NOT EXISTS idx_tpr_correlation_id ON transaction_payment_references (correlation_id);
CREATE INDEX IF NOT EXISTS idx_tpr_payment_key ON transaction_payment_references (payment_key);
CREATE INDEX IF NOT EXISTS idx_tpr_runbook_id ON transaction_payment_references (runbook_id);

-- ---------------------------------------------------------------------------
-- Migration audit
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS persistence_schema_migrations (
    migration_id TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    description TEXT
);

INSERT INTO persistence_schema_migrations (migration_id, description)
VALUES (
    '20260617_transaction_party_references',
    'Transaction party/reference columns + settlement party and payment reference tables'
)
ON CONFLICT (migration_id) DO NOTHING;

COMMIT;
