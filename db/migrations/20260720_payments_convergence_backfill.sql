-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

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
--         Existing canonical duplicates are preserved. A separate UETR claim registry,
--         seeded from DISTINCT existing values, provides DB-enforced uniqueness for
--         future population runs without mutating canonical payment rows.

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

-- Remove the NUMERIC typmod so PostgreSQL cannot round input before CHECK runs.
-- Existing numeric values retain their exact stored representation.
ALTER TABLE IF EXISTS transactions
    ALTER COLUMN amount TYPE NUMERIC USING amount::NUMERIC;
ALTER TABLE IF EXISTS crm_payments_shadow
    ALTER COLUMN amount TYPE NUMERIC USING amount::NUMERIC;

-- NOT VALID preserves deployability when legacy rows need remediation, while
-- PostgreSQL still enforces the constraint for every new or updated row.
DO $$
BEGIN
    IF to_regclass('public.transactions') IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM pg_constraint
           WHERE conrelid = 'public.transactions'::regclass
             AND conname = 'chk_transactions_amount_finite_exact'
       ) THEN
        ALTER TABLE public.transactions
            ADD CONSTRAINT chk_transactions_amount_finite_exact
            CHECK (
                amount IS NULL OR (
                    amount::TEXT NOT IN ('NaN', 'Infinity', '-Infinity')
                    AND SCALE(amount) <= 4
                    AND ABS(amount) < 100000000000000000000
                )
            ) NOT VALID;
    END IF;
END
$$;

DO $$
BEGIN
    IF to_regclass('public.crm_payments_shadow') IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM pg_constraint
           WHERE conrelid = 'public.crm_payments_shadow'::regclass
             AND conname = 'chk_crm_payments_shadow_amount_finite_exact'
       ) THEN
        ALTER TABLE public.crm_payments_shadow
            ADD CONSTRAINT chk_crm_payments_shadow_amount_finite_exact
            CHECK (
                amount IS NULL OR (
                    amount::TEXT NOT IN ('NaN', 'Infinity', '-Infinity')
                    AND SCALE(amount) <= 4
                    AND ABS(amount) < 10000000000000000000000000000000000
                )
            ) NOT VALID;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_txn_sync_status_backfill
    ON transactions (uetr)
    WHERE sync_status LIKE 'BACKFILL:%';

-- ---------------------------------------------------------------------------
-- (3) Concurrency-safe population claims. The primary key serializes concurrent
--     executors. DISTINCT safely absorbs any existing duplicate UETRs.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.payment_uetr_registry (
    uetr        TEXT PRIMARY KEY,
    claimed_by  TEXT NOT NULL,
    claimed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.payment_uetr_registry (uetr, claimed_by)
SELECT DISTINCT uetr, 'existing-canonical'
FROM public.transactions
WHERE uetr IS NOT NULL AND uetr <> ''
ON CONFLICT (uetr) DO NOTHING;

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
    'crm_payments_shadow + backfill provenance + concurrency-safe UETR claim registry'
)
ON CONFLICT (migration_id) DO NOTHING;

COMMIT;
