-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Migration: 20260527_identifier_sync_searchable
-- Database: korenet_persistence
-- Purpose: Searchable UETR (UUIDv4), ISIN, CUSIP, CINS sync ledger + UETR index on transactions

BEGIN;

CREATE TABLE IF NOT EXISTS identifier_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    id_type TEXT NOT NULL
        CHECK (id_type IN ('UETR', 'ISIN', 'CUSIP', 'CINS')),
    identifier_value TEXT NOT NULL,
    format_valid BOOLEAN NOT NULL DEFAULT TRUE,
    searchable BOOLEAN NOT NULL DEFAULT TRUE,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED'
        CHECK (sync_status IN ('SYNCED', 'PENDING', 'FAILED')),
    ncd_id TEXT,
    instrument_kore_id TEXT,
    correlation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (service_name, id_type, identifier_value)
);

CREATE INDEX IF NOT EXISTS idx_identifier_sync_type_value
    ON identifier_sync_ledger (id_type, identifier_value);
CREATE INDEX IF NOT EXISTS idx_identifier_sync_ncd
    ON identifier_sync_ledger (ncd_id);
CREATE INDEX IF NOT EXISTS idx_identifier_sync_kore_id
    ON identifier_sync_ledger (instrument_kore_id);

ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS uetr TEXT;
CREATE INDEX IF NOT EXISTS idx_txn_uetr ON transactions (uetr);

INSERT INTO persistence_schema_migrations (migration_id, description)
VALUES (
    '20260527_identifier_sync_searchable',
    'identifier_sync_ledger for UETR/ISIN/CUSIP/CINS + transactions.uetr index'
)
ON CONFLICT (migration_id) DO NOTHING;

COMMIT;
