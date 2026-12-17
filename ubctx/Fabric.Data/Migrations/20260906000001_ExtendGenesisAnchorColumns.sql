-- Migration: ExtendGenesisAnchorColumns
-- Created: 2026-09-06
-- Description: Adds the GenesisAnchorEntity / GenesisAuditLogEntity columns that were
--              never created by 20260521000001_AddGenesisAnchors. Without them the EF
--              path (Common.Fabric GenesisAnchorRepository) cannot insert at all, which
--              is why genesis_anchors and genesis_audit_logs are both empty.
-- Required by: GenesisDb on korenet_fabric (ConnectionStrings__GenesisDb)
--
-- Additive only. anchor_json / entry_json are preserved unchanged so the working
-- PostgresGenesisAnchorRepository (src/KoreNet.Genesis) keeps functioning; the EF
-- entity maps CanonicalJson/Details onto those same columns rather than duplicating.

ALTER TABLE genesis_anchors
    ADD COLUMN IF NOT EXISTS genesis_hash             character varying(128) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS merkle_root              character varying(128) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS ruleset_checksum         character varying(128) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS created_at_utc           timestamp with time zone NOT NULL DEFAULT now(),
    ADD COLUMN IF NOT EXISTS created_by               character varying(256) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS kore_id_count            integer                NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS vault_count              integer                NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS total_opening_balance    numeric(28,8)          NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS opening_balance_currency character varying(8)   NOT NULL DEFAULT 'USD',
    ADD COLUMN IF NOT EXISTS previous_epoch_id        character varying(64)  NULL,
    ADD COLUMN IF NOT EXISTS previous_genesis_hash    character varying(128) NULL,
    ADD COLUMN IF NOT EXISTS lick_signature           character varying(512) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS lick_timestamp           character varying(32)  NOT NULL DEFAULT '';

-- anchor_json is NOT NULL with no default; the EF entity supplies it via CanonicalJson,
-- but a default keeps raw INSERTs that omit it from failing closed on a NOT NULL violation.
ALTER TABLE genesis_anchors
    ALTER COLUMN anchor_json SET DEFAULT '{}';

CREATE INDEX IF NOT EXISTS "IX_genesis_anchors_genesis_hash"
    ON genesis_anchors (genesis_hash);

CREATE INDEX IF NOT EXISTS "IX_genesis_anchors_previous_epoch_id"
    ON genesis_anchors (previous_epoch_id);

ALTER TABLE genesis_audit_logs
    ADD COLUMN IF NOT EXISTS audit_id            character varying(64)  NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS operation_type      character varying(64)  NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS operator_id         character varying(256) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS hash                character varying(128) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS previous_audit_hash character varying(128) NULL;

ALTER TABLE genesis_audit_logs
    ALTER COLUMN entry_json SET DEFAULT '{}';

CREATE INDEX IF NOT EXISTS "IX_genesis_audit_logs_audit_id"
    ON genesis_audit_logs (audit_id);

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260906000001_ExtendGenesisAnchorColumns', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
