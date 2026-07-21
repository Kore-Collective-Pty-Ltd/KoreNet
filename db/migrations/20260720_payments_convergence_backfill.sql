-- Migration: 20260720_payments_convergence_backfill
-- Database: korenet_persistence
-- Purpose: Companion schema for the payments source-of-truth convergence + backfill.
--          (1) crm_payments_shadow — the DRY-RUN target for the shadow CRM
--              projection (korenet_infrastructure/reconciliation/payments_convergence.py
--              :func:`project_crm_shadow`). This is NEVER the live crm_payments table;
--              it exists so a gated, reviewed sync can materialise the projection for
--              inspection without touching live CRM state.
--          (2) A provenance audit index on public.transactions.sync_status so backfilled
--              rows written by the population module
--              (payments_population.PopulationExecutor, sync_status = 'BACKFILL:<store>')
--              are cheaply auditable.
--
-- Safety: additive + idempotent only. No canonical payment row is altered or deleted.
--         No unique constraint is added to public.transactions(uetr): the population
--         module is idempotent via a NOT EXISTS (uetr) guard, and forcing uniqueness
--         on the money record-of-truth could fail on pre-existing duplicates and is a
--         human-gated data-integrity decision, not an autonomous one.

BEGIN;

-- ---------------------------------------------------------------------------
-- (1) Shadow CRM projection target — DRY-RUN ONLY, never live crm_payments.
--     Mirrors ShadowCrmRow (uetr, status, amount, currency) plus provenance.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS crm_payments_shadow (
    id              BIGSERIAL PRIMARY KEY,
    uetr            TEXT NOT NULL,
    status          TEXT,
    amount          NUMERIC(38, 4),
    currency        VARCHAR(3),
    source          TEXT NOT NULL DEFAULT 'convergence-shadow',
    correlation_id  TEXT,
    projected_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- One shadow projection row per UETR; a gated re-projection upserts on this key.
    CONSTRAINT uq_crm_payments_shadow_uetr UNIQUE (uetr)
);

CREATE INDEX IF NOT EXISTS idx_crm_payments_shadow_status
    ON crm_payments_shadow (status);
CREATE INDEX IF NOT EXISTS idx_crm_payments_shadow_projected_at
    ON crm_payments_shadow (projected_at DESC);

-- ---------------------------------------------------------------------------
-- (2) Canonical backfill provenance. sync_status already exists on the
--     canonical transactions table; ensure it is present (idempotent) and
--     index backfilled rows for audit ('BACKFILL:%').
-- ---------------------------------------------------------------------------

ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS sync_status TEXT;

CREATE INDEX IF NOT EXISTS idx_txn_sync_status_backfill
    ON transactions (uetr)
    WHERE sync_status LIKE 'BACKFILL:%';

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
    '20260720_payments_convergence_backfill',
    'crm_payments_shadow (dry-run CRM projection target) + transactions backfill provenance audit index'
)
ON CONFLICT (migration_id) DO NOTHING;

COMMIT;
