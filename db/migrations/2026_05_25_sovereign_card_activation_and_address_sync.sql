-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- =====================================================================
-- 2026-05-25 — Sovereign-stack card activation + CRM address sync
-- =====================================================================
-- Adds the storage required by the CRM Portal endpoint
-- `POST /api/cards/activate-all` (services/crm-portal/app.py).
--
-- Two surfaces are migrated:
--
--   crm_cards         — CRM beneficiary card view; gains `billing_*`
--                       columns mirrored from the cardholder's CRM record
--                       (crm_payroll_employees.physical_address, falling
--                        back to crm_beneficiaries.registered_address +
--                        registered_city + registered_postcode +
--                        registered_country).
--
--   crm_card_loads    — KoreOne PHYSICAL + VIRTUAL pair ledger; gains
--                       `delivery_*` columns mirrored from
--                       crm_payroll_employees.physical_address for the
--                       matching employee_id.
--
-- Both tables additionally gain activation provenance columns
-- (activated_at, activated_by, sovereign_stack_ref,
--  sovereign_lick_signature, address_source, address_synced_at) so every
-- card row records the sovereign envelope under which it was activated.
--
-- Idempotent — every ALTER uses `ADD COLUMN IF NOT EXISTS` so the
-- migration is safe to re-run and matches the in-app DDL in
-- services/crm-portal/app.py NEW_SCHEMA_EXTENSIONS.
-- =====================================================================

BEGIN;

-- ── crm_card_loads ── KoreOne PHYSICAL + VIRTUAL pair ledger ──────────
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_address TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_city TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_postcode TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS delivery_country TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS address_source TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS address_synced_at TIMESTAMPTZ;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS activated_at TIMESTAMPTZ;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS activated_by TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS sovereign_stack_ref TEXT;
ALTER TABLE crm_card_loads ADD COLUMN IF NOT EXISTS sovereign_lick_signature TEXT;

CREATE INDEX IF NOT EXISTS crm_card_loads_activated_at_idx
    ON crm_card_loads (activated_at);
CREATE INDEX IF NOT EXISTS crm_card_loads_sovereign_stack_ref_idx
    ON crm_card_loads (sovereign_stack_ref);

-- ── crm_cards ── CRM beneficiary card view ────────────────────────────
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_address TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_city TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_postcode TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS billing_country TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS address_source TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS address_synced_at TIMESTAMPTZ;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS activated_at TIMESTAMPTZ;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS activated_by TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS sovereign_stack_ref TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS sovereign_lick_signature TEXT;

-- Sovereign-rail card credentials (NOT real scheme PAN/CVV -- internal
-- KoreNet rail only).  Allows crm_cards to carry an issued card_number,
-- card_cvv, card_expiry_mmyy tuple alongside the existing last_four /
-- expiry_month / expiry_year surface fields.
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_number TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_cvv TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_expiry_mmyy TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_bin TEXT;
ALTER TABLE crm_cards ADD COLUMN IF NOT EXISTS card_issued_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS crm_cards_activated_at_idx
    ON crm_cards (activated_at);
CREATE INDEX IF NOT EXISTS crm_cards_sovereign_stack_ref_idx
    ON crm_cards (sovereign_stack_ref);
CREATE INDEX IF NOT EXISTS crm_cards_card_bin_idx
    ON crm_cards (card_bin);

COMMIT;
