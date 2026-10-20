-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Migration: 20260525_sync_ledger_gates
-- Database: korenet_persistence (Azure PostgreSQL Flexible Server)
-- Purpose: UETR/UV/rail/ledger sync gate tables for fail-gated payment executors
--          (Citibank PACS.008, GFO-36, uetr_search.py gate queries)

BEGIN;

-- ---------------------------------------------------------------------------
-- Sync gate tables
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS uetr_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    uetr TEXT,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED'
        CHECK (sync_status IN ('SYNCED', 'PENDING', 'FAILED')),
    correlation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uv_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    uetr TEXT,
    current_state TEXT NOT NULL DEFAULT 'SETTLED'
        CHECK (current_state IN ('VISIBLE', 'DEPENDABLE', 'AVAILABLE', 'SPENDABLE', 'SETTLED', 'PENDING')),
    transition_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rail_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    rail_name TEXT NOT NULL,
    is_synced BOOLEAN NOT NULL DEFAULT TRUE,
    last_ack_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (service_name, rail_name)
);

CREATE TABLE IF NOT EXISTS ledger_sync_status (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    drift_score NUMERIC(10, 6) NOT NULL DEFAULT 0,
    unreconciled_count INTEGER NOT NULL DEFAULT 0,
    last_reconciled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_uetr_sync_service ON uetr_sync_ledger (service_name);
CREATE INDEX IF NOT EXISTS idx_uetr_sync_service_status ON uetr_sync_ledger (service_name, sync_status);
CREATE INDEX IF NOT EXISTS idx_uv_sync_service ON uv_sync_ledger (service_name);
CREATE INDEX IF NOT EXISTS idx_uv_sync_service_state ON uv_sync_ledger (service_name, current_state);
CREATE INDEX IF NOT EXISTS idx_rail_sync_service ON rail_sync_ledger (service_name);
CREATE INDEX IF NOT EXISTS idx_ledger_sync_service_updated ON ledger_sync_status (service_name, updated_at DESC);

-- Upgrade legacy tables (pre-20260525 schema)
ALTER TABLE IF EXISTS uetr_sync_ledger ADD COLUMN IF NOT EXISTS correlation_id TEXT;
ALTER TABLE IF EXISTS uetr_sync_ledger ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS uetr_sync_ledger ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS uetr TEXT;
ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS transition_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE IF EXISTS rail_sync_ledger ADD COLUMN IF NOT EXISTS last_ack_at TIMESTAMPTZ;
ALTER TABLE IF EXISTS rail_sync_ledger ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS rail_sync_ledger ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE IF EXISTS ledger_sync_status ADD COLUMN IF NOT EXISTS last_reconciled_at TIMESTAMPTZ;
ALTER TABLE IF EXISTS ledger_sync_status ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS ledger_sync_status ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'rail_sync_ledger_service_name_rail_name_key'
    ) THEN
        ALTER TABLE rail_sync_ledger
            ADD CONSTRAINT rail_sync_ledger_service_name_rail_name_key UNIQUE (service_name, rail_name);
    END IF;
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

-- ---------------------------------------------------------------------------
-- transactions columns used by uetr_search.search_by_uetr
-- ---------------------------------------------------------------------------

ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS core_status TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS kore_status TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_name TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_account TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_bic TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS sync_status TEXT DEFAULT 'SYNCED';

CREATE INDEX IF NOT EXISTS idx_txn_core_kore_status ON transactions (core_status, kore_status);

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
    '20260525_sync_ledger_gates',
    'UETR/UV/rail/ledger sync gate tables + transactions UETR search columns'
)
ON CONFLICT (migration_id) DO NOTHING;

-- Seed Citibank PACS.008 sovereign stack (GFO-36 Pappas path)
DELETE FROM uetr_sync_ledger WHERE service_name = 'citibank-pacs008-sovereign-stack';
DELETE FROM uv_sync_ledger WHERE service_name = 'citibank-pacs008-sovereign-stack';
DELETE FROM rail_sync_ledger WHERE service_name = 'citibank-pacs008-sovereign-stack';
DELETE FROM ledger_sync_status WHERE service_name = 'citibank-pacs008-sovereign-stack';

INSERT INTO uetr_sync_ledger (service_name, uetr, sync_status, correlation_id)
SELECT 'citibank-pacs008-sovereign-stack', 'BOOT-citibank-pacs008', 'SYNCED', 'MIG-20260525'
FROM generate_series(1, 3);

INSERT INTO uv_sync_ledger (service_name, current_state)
SELECT 'citibank-pacs008-sovereign-stack', 'SETTLED'
FROM generate_series(1, 3);

INSERT INTO rail_sync_ledger (service_name, rail_name, is_synced, last_ack_at)
VALUES
    ('citibank-pacs008-sovereign-stack', 'SWIFT_PACS008', TRUE, NOW()),
    ('citibank-pacs008-sovereign-stack', 'FEDWIRE', TRUE, NOW()),
    ('citibank-pacs008-sovereign-stack', 'CITICONNECT', TRUE, NOW())
ON CONFLICT (service_name, rail_name) DO UPDATE
    SET is_synced = EXCLUDED.is_synced, last_ack_at = NOW(), updated_at = NOW();

INSERT INTO ledger_sync_status (service_name, drift_score, unreconciled_count, last_reconciled_at)
VALUES ('citibank-pacs008-sovereign-stack', 0, 0, NOW());

COMMIT;
