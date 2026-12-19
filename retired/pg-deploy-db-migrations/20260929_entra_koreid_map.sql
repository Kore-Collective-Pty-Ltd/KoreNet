-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Entra OID -> KoreID identity mapping (OMEGAFINAL mandate §4)
--
-- Backs fn-entra-koreid-map / fn-entitlement-resolve: the bridge between a
-- validated Entra bearer token (app/entra_auth.py -> request.state.entra) and
-- the KoreID authority model. NEVER inferred from email domain — a row must
-- exist and be ACTIVE for a request to resolve a KoreID.
--
-- Idempotent: safe to re-run. Applied only via governed migration runbook —
-- identity state is gated like any other authority-affecting change.

CREATE TABLE IF NOT EXISTS public.entra_koreid_map (
    entra_oid        UUID        NOT NULL,
    tenant_id        UUID        NOT NULL,
    kore_id          TEXT        NOT NULL,          -- KID-<T>-<D>-<date>-<hex>
    entity           TEXT        NOT NULL,          -- org the identity belongs to
    organization_id  TEXT        NOT NULL,
    desk             TEXT,
    roles            TEXT[]      NOT NULL DEFAULT '{}',
    permissions      TEXT[]      NOT NULL DEFAULT '{}',
    jurisdictions    TEXT[]      NOT NULL DEFAULT '{}',
    data_boundaries  TEXT[]      NOT NULL DEFAULT '{}',
    tool_access      TEXT[]      NOT NULL DEFAULT '{}',
    agent_access     TEXT[]      NOT NULL DEFAULT '{}',
    status           TEXT        NOT NULL DEFAULT 'ACTIVE'
                     CHECK (status IN ('ACTIVE','SUSPENDED','REVOKED')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, entra_oid)
);

-- A KoreID must map to exactly one live Entra identity at a time.
CREATE UNIQUE INDEX IF NOT EXISTS idx_entra_koreid_map_koreid_active
    ON public.entra_koreid_map (kore_id)
    WHERE status = 'ACTIVE';

CREATE INDEX IF NOT EXISTS idx_entra_koreid_map_oid
    ON public.entra_koreid_map (entra_oid);
