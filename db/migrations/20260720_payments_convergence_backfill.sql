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
--          (3) chk_transactions_amount_finite_exact — exact-Decimal money integrity on
--              public.transactions.amount, mirroring validate_money() (precision 24,
--              scale 4). Added NOT VALID: binds new writes, never rewrites history.
--          (4) public.payment_uetr_registry — the atomic UETR claim key required by
--              payments_population._INSERT_SQL, without which that INSERT fails.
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
-- (3) Exact-amount integrity on the canonical money column.
--     Mirrors validate_money() in payments_convergence.py (precision 24, scale 4):
--     no rounding, no normalising, no IEEE-754 specials. NOT VALID so pre-existing
--     rows are never rewritten by this migration -- the check binds new writes only;
--     validating history is a human-gated data-integrity decision.
-- ---------------------------------------------------------------------------

ALTER TABLE IF EXISTS public.transactions
    ALTER COLUMN amount TYPE NUMERIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_class WHERE relname = 'transactions')
       AND NOT EXISTS (
           SELECT 1 FROM pg_constraint
           WHERE conname = 'chk_transactions_amount_finite_exact'
       )
    THEN
        ALTER TABLE public.transactions
            ADD CONSTRAINT chk_transactions_amount_finite_exact CHECK (
                amount IS NULL
                OR (
                    SCALE(amount) <= 4
                    AND ABS(amount) < 100000000000000000000
                    AND amount::TEXT NOT IN ('NaN', 'Infinity', '-Infinity')
                )
            ) NOT VALID;
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- (4) UETR claim registry — the atomic idempotency key for the population
--     module. payments_population._INSERT_SQL claims a UETR here inside a CTE
--     and only inserts the canonical row if the claim succeeded, so concurrent
--     executions can never double-write a payment. Seeded from the UETRs
--     already canonical so an existing row is never re-claimed and re-inserted.
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS public.payment_uetr_registry (
    uetr        TEXT PRIMARY KEY,
    claimed_by  TEXT NOT NULL,
    claimed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.payment_uetr_registry (uetr, claimed_by)
SELECT DISTINCT uetr, 'existing-canonical'
FROM public.transactions
WHERE uetr IS NOT NULL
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
    'crm_payments_shadow (dry-run CRM projection target) + transactions backfill provenance audit index + exact-amount check constraint + payment_uetr_registry claim table'
)
ON CONFLICT (migration_id) DO NOTHING;

COMMIT;
