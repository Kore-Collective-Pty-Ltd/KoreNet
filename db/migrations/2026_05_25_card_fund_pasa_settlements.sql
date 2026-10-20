-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- =====================================================================
-- 2026-05-25 — Card fund settlements via PASA universal-settlement rail
-- =====================================================================
-- Adds the storage required by the CRM Portal endpoint
-- `POST /api/cards/<id>/fund` (services/crm-portal/app.py).
--
-- A single funding instruction (one CRM card credit, one source-vault
-- debit) writes exactly one row into `crm_card_fund_settlements`. The
-- row captures:
--
--   * uetr                          — SWIFT-gpi style UUIDv4 (lowercase,
--                                     hyphenated, 36 chars) the receiver
--                                     and their bank can claim against.
--   * settlement_ref                — short-form settlement reference
--                                     (`STL-<yyyymmddhhmmss>-<8 hex>`).
--   * card_id, source_vault_id      — the credited card row (crm_cards)
--                                     and the debited vault row
--                                     (crm_vaults).
--   * amount, currency              — debit / credit amount; must match
--                                     between source vault and dest
--                                     card.
--   * pasa_rail_crossed             — TRUE only when PASA universal
--                                     settlement has crossed the node
--                                     desk. APO transitions cannot move
--                                     past DEPENDABLE until this is set
--                                     (see knowledge note
--                                     "settlement visibility / funds
--                                     must not be marked available
--                                     until PASA rails have crossed the
--                                     node desk").
--   * node_desk_status              — FINAL / PENDING / REJECTED.
--   * apo_state                     — terminal APO state of the row;
--                                     valid progression
--                                     VISIBLE → DEPENDABLE → AVAILABLE →
--                                     SPENDABLE.
--   * apo_visible_at,
--     apo_dependable_at,
--     apo_available_at,
--     apo_spendable_at              — per-transition timestamps.
--   * sovereign_stack_ref,
--     sovereign_lick_signature      — LICK envelope used to sign the
--                                     settlement payload, hex SHA-256.
--   * korechain_anchor              — first 16 hex chars of the SHA-256
--                                     anchor recorded on KoreChain (the
--                                     internal sovereign anchor; NOT an
--                                     Ethereum hash).
--   * correlation_id                — single UUID hex per endpoint call.
--
-- Idempotent — every CREATE / ALTER uses `IF NOT EXISTS`. Matches the
-- in-app DDL in services/crm-portal/app.py NEW_SCHEMA_EXTENSIONS.
-- =====================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS crm_card_fund_settlements (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    uetr                        TEXT UNIQUE NOT NULL,
    settlement_ref              TEXT UNIQUE NOT NULL,
    card_id                     UUID NOT NULL,
    source_vault_id             UUID NOT NULL,
    source_vault_ref            TEXT,
    amount                      NUMERIC(24,8) NOT NULL,
    currency                    TEXT NOT NULL,
    pasa_rail_crossed           BOOLEAN NOT NULL DEFAULT FALSE,
    pasa_crossing_timestamp     TIMESTAMPTZ,
    node_desk_status            TEXT NOT NULL DEFAULT 'PENDING',
    apo_state                   TEXT NOT NULL DEFAULT 'VISIBLE',
    apo_visible_at              TIMESTAMPTZ,
    apo_dependable_at           TIMESTAMPTZ,
    apo_available_at            TIMESTAMPTZ,
    apo_spendable_at            TIMESTAMPTZ,
    sovereign_stack_ref         TEXT,
    sovereign_lick_signature    TEXT,
    korechain_anchor            TEXT,
    correlation_id              TEXT,
    actor                       TEXT,
    notes                       TEXT,
    metadata                    JSONB DEFAULT '{}'::jsonb,
    created_at                  TIMESTAMPTZ DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_card_id_idx
    ON crm_card_fund_settlements (card_id);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_source_vault_id_idx
    ON crm_card_fund_settlements (source_vault_id);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_uetr_idx
    ON crm_card_fund_settlements (uetr);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_settlement_ref_idx
    ON crm_card_fund_settlements (settlement_ref);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_apo_state_idx
    ON crm_card_fund_settlements (apo_state);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_correlation_id_idx
    ON crm_card_fund_settlements (correlation_id);
CREATE INDEX IF NOT EXISTS crm_card_fund_settlements_created_at_idx
    ON crm_card_fund_settlements (created_at);

COMMIT;
