-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Migration: retain the RAW message content alongside its hash.
--
-- The evidence tables previously stored only raw_payload_hash, which proves a
-- message was not altered but does not let anyone read what the bank actually
-- sent. Reconciling a disputed credit needs the message text itself - the
-- :61: lines, the :72: narrative, the tag-108/121 block - not just a digest.
--
-- Nullable and additive: existing rows keep a NULL raw_payload, so nothing is
-- back-filled with content we do not genuinely hold.

ALTER TABLE settlement.inward_confirmations
    ADD COLUMN IF NOT EXISTS raw_payload text;

ALTER TABLE settlement.inward_statements
    ADD COLUMN IF NOT EXISTS raw_payload text;

ALTER TABLE settlement.inward_system_acks
    ADD COLUMN IF NOT EXISTS raw_payload text;

COMMENT ON COLUMN settlement.inward_confirmations.raw_payload IS
    'The inbound message exactly as received. Verbatim; never normalised.';
COMMENT ON COLUMN settlement.inward_statements.raw_payload IS
    'The inbound statement exactly as received. Verbatim; never normalised.';
COMMENT ON COLUMN settlement.inward_system_acks.raw_payload IS
    'The inbound network message exactly as received. Verbatim; never normalised.';
