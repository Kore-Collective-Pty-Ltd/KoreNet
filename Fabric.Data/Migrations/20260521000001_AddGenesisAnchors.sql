-- Migration: AddGenesisAnchors
-- Created: 2026-05-21
-- Description: genesis_anchors + genesis_audit_logs for PostgresGenesisAnchorRepository / GovernanceStatusProvider
-- Required by: GenesisDb on korenet_fabric (ConnectionStrings__GenesisDb)

CREATE TABLE IF NOT EXISTS genesis_anchors (
    id              bigserial PRIMARY KEY,
    epoch_id        character varying(64)  NOT NULL,
    state           character varying(32)  NOT NULL,
    anchored_at_utc timestamp with time zone NOT NULL,
    anchor_json     text                   NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_genesis_anchors_epoch_id"
    ON genesis_anchors (epoch_id);

CREATE INDEX IF NOT EXISTS "IX_genesis_anchors_state_anchored_at"
    ON genesis_anchors (state, anchored_at_utc DESC);

CREATE TABLE IF NOT EXISTS genesis_audit_logs (
    id            bigserial PRIMARY KEY,
    epoch_id      character varying(64)  NOT NULL,
    timestamp_utc timestamp with time zone NOT NULL,
    entry_json    text                   NOT NULL
);

CREATE INDEX IF NOT EXISTS "IX_genesis_audit_logs_epoch_id"
    ON genesis_audit_logs (epoch_id);

CREATE INDEX IF NOT EXISTS "IX_genesis_audit_logs_timestamp_utc"
    ON genesis_audit_logs (timestamp_utc);

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260521000001_AddGenesisAnchors', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
