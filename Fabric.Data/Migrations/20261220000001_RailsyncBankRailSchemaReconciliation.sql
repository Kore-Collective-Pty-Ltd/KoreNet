-- ---------------------------------------------------------------------------
-- Railsync bank-rail schema drift reconciliation.
--
-- Live KoreNetProd railsync tables were created outside the migration of record
-- (nvarchar(max) everywhere, datetime2 timestamps, no BIN2 collations, missing
-- defaults/CHECKs/indexes/FKs/triggers). This migration reconciles the six
-- bank-rail tables to 20260914000001_AddBankRailAgentNode.sql plus the
-- sequence-ordering doctrine in 20260918000001_AddBankRailSequenceOrdering.sql
-- and the vault-binding currency widening.
--
-- Applied to KoreNetProd on 2026-12-20. Verified: all live values fit the
-- bounded types before narrowing; all JSON columns ISJSON-clean; zero
-- duplicates against new unique constraints; zero stream-pair violations.
--
-- Intentional deviations from the letter of the earlier migrations:
--   * CHECK state lists include 'QUARANTINED' -- 188 seeded rows legitimately
--     carry it (Sept-Nov seed batch).
--   * Foreign keys are added WITH NOCHECK: live data contains pre-existing
--     orphaned child rows (bank_ledger_sync=105, bank_reconciliation=106,
--     bank_vault_binding=28). Constraints enforce all new writes; orphans
--     remain for ops cleanup.
--   * bank_vault_binding.currency is varchar(8) per the widening migration
--     (live was already nvarchar(8)).
-- ---------------------------------------------------------------------------
SET XACT_ABORT ON;
BEGIN TRANSACTION;

-- ==================== railsync.bank_shadow_ledger ====================
-- Defaults
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bsl_ledger_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_ledger_state DEFAULT 'OBSERVED' FOR ledger_state;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bsl_recon_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_recon_state DEFAULT 'UNRESOLVED' FOR reconciliation_state;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bsl_received_ts')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_received_ts DEFAULT (sysutcdatetime()) FOR received_timestamp;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bsl_proc_attempts')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_proc_attempts DEFAULT 0 FOR processing_attempts;

-- Column realignment (types, lengths, collations, temporal precision)
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN idempotency_key varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN source_node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN destination_node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN uetr nvarchar(100) NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN currency char(3) NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN direction varchar(6) NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN event_timestamp datetimeoffset(6) NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN received_timestamp datetimeoffset(6) NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN raw_payload_sha256 char(64) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN canonical_sha256 char(64) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN canonical_payload nvarchar(max) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN ledger_state varchar(32) NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN reconciliation_state varchar(32) NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN schema_version nvarchar(100) NOT NULL;
ALTER TABLE railsync.bank_shadow_ledger ALTER COLUMN stream_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NULL;

-- CHECK constraints (QUARANTINED included for seeded rows)
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_direction')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_direction CHECK (direction IN ('DEBIT','CREDIT'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_ledger_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_ledger_state CHECK (ledger_state IN ('OBSERVED','CANONICALIZED','PUBLISHED','SYNCED','SYNC_FAILED','DEAD_LETTERED','QUARANTINED'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_recon_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_recon_state CHECK (reconciliation_state IN ('MATCHED','MISSING','DUPLICATE','AMOUNT_MISMATCH','CURRENCY_MISMATCH','REFERENCE_MISMATCH','STATE_MISMATCH','TIMESTAMP_EXCEPTION','UNRESOLVED','QUARANTINED'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_attempts')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_attempts CHECK (processing_attempts >= 0);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_seq')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_seq CHECK (sequence_number IS NULL OR sequence_number > 0);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_canonical_json')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_canonical_json CHECK (ISJSON(canonical_payload)=1);

-- Sequence-ordering doctrine (20260918000001): pair constraint + per-stream uniqueness
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_seq_pair')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_seq_pair CHECK (
    (stream_id IS NULL AND sequence_number IS NULL)
    OR (stream_id IS NOT NULL AND sequence_number IS NOT NULL AND sequence_number > 0));

-- Indexes and uniqueness
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_shadow_ledger') AND name='bank_shadow_ledger_stream_idx')
  CREATE INDEX bank_shadow_ledger_stream_idx ON railsync.bank_shadow_ledger(stream_id, sequence_number);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_shadow_ledger') AND name='bank_shadow_ledger_stream_position_uq')
  CREATE UNIQUE INDEX bank_shadow_ledger_stream_position_uq
    ON railsync.bank_shadow_ledger(stream_id, sequence_number) WHERE stream_id IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_shadow_ledger') AND name='bank_shadow_ledger_idem_uq')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT bank_shadow_ledger_idem_uq UNIQUE (idempotency_key);

-- ==================== railsync.bank_agent_node ====================
IF EXISTS (SELECT 1 FROM sys.objects WHERE object_id=OBJECT_ID('railsync.bank_agent_node') AND type='PK')
  ALTER TABLE railsync.bank_agent_node DROP CONSTRAINT PK_bank_agent_node;
IF EXISTS (SELECT 1 FROM sys.default_constraints dc JOIN sys.columns c ON c.object_id=dc.parent_object_id AND c.column_id=dc.parent_column_id WHERE dc.parent_object_id=OBJECT_ID('railsync.bank_agent_node') AND c.name='registered_at')
  ALTER TABLE railsync.bank_agent_node DROP CONSTRAINT DF_bank_agent_node_registered_at;

ALTER TABLE railsync.bank_agent_node ALTER COLUMN node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN bank_swift nvarchar(32) NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN node_side nvarchar(32) NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN region nvarchar(100) NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN cluster nvarchar(200) NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN namespace nvarchar(200) NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN protocol nvarchar(32) NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN api_version nvarchar(100) NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN registered_at datetimeoffset(6) NOT NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN last_heartbeat_at datetimeoffset(6) NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN last_readiness_at datetimeoffset(6) NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN last_sync_at datetimeoffset(6) NULL;
ALTER TABLE railsync.bank_agent_node ALTER COLUMN last_reconciliation_at datetimeoffset(6) NULL;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_agent_node') AND name='PK_bank_agent_node')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT PK_bank_agent_node PRIMARY KEY CLUSTERED (node_id);
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bank_agent_node_registered_at')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT DF_bank_agent_node_registered_at DEFAULT (sysutcdatetime()) FOR registered_at;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_ban_capabilities')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT DF_ban_capabilities DEFAULT N'[]' FOR capabilities;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_ban_schema_versions')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT DF_ban_schema_versions DEFAULT N'[]' FOR schema_versions;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_ban_enabled')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT DF_ban_enabled DEFAULT 0 FOR enabled;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_ban_production_enabled')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT DF_ban_production_enabled DEFAULT 0 FOR production_enabled;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_ban_node_side')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT CK_ban_node_side CHECK (node_side IN ('KORENET','BANK_FACING'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_ban_environment')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT CK_ban_environment CHECK (environment IN ('production','qa','development'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_ban_capabilities_json')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT CK_ban_capabilities_json CHECK (ISJSON(capabilities)=1);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_ban_schema_versions_json')
  ALTER TABLE railsync.bank_agent_node ADD CONSTRAINT CK_ban_schema_versions_json CHECK (ISJSON(schema_versions)=1);

-- ==================== railsync.bank_node_readiness ====================
IF EXISTS (SELECT 1 FROM sys.default_constraints dc JOIN sys.columns c ON c.object_id=dc.parent_object_id AND c.column_id=dc.parent_column_id WHERE dc.parent_object_id=OBJECT_ID('railsync.bank_node_readiness') AND c.name='evaluated_at')
  ALTER TABLE railsync.bank_node_readiness DROP CONSTRAINT DF_bank_node_readiness_evaluated_at;

ALTER TABLE railsync.bank_node_readiness ALTER COLUMN node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_node_readiness ALTER COLUMN bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_node_readiness ALTER COLUMN environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_node_readiness ALTER COLUMN state nvarchar(40) NOT NULL;
ALTER TABLE railsync.bank_node_readiness ALTER COLUMN evaluated_at datetimeoffset(6) NOT NULL;

IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bank_node_readiness_evaluated_at')
  ALTER TABLE railsync.bank_node_readiness ADD CONSTRAINT DF_bank_node_readiness_evaluated_at DEFAULT (sysutcdatetime()) FOR evaluated_at;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bnr_blocking_gaps')
  ALTER TABLE railsync.bank_node_readiness ADD CONSTRAINT DF_bnr_blocking_gaps DEFAULT N'[]' FOR blocking_gaps;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bnr_state')
  ALTER TABLE railsync.bank_node_readiness ADD CONSTRAINT CK_bnr_state CHECK (state IN (
    'NOT_CONFIGURED','CONFIGURED','CREDENTIAL_PENDING','ENDPOINT_PENDING',
    'NETWORK_BLOCKED','AUTH_PENDING','NODE_REACHABLE','BANK_AGENT_REACHABLE',
    'VAULT_READY','LEDGER_READY','SERVICEBUS_READY','SYNC_READY',
    'PRODUCTION_READY','DEGRADED','FAILED'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bnr_checks_json')
  ALTER TABLE railsync.bank_node_readiness ADD CONSTRAINT CK_bnr_checks_json CHECK (ISJSON(checks)=1);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bnr_blocking_gaps_json')
  ALTER TABLE railsync.bank_node_readiness ADD CONSTRAINT CK_bnr_blocking_gaps_json CHECK (ISJSON(blocking_gaps)=1);

-- ==================== railsync.bank_ledger_sync ====================
IF EXISTS (SELECT 1 FROM sys.default_constraints dc JOIN sys.columns c ON c.object_id=dc.parent_object_id AND c.column_id=dc.parent_column_id WHERE dc.parent_object_id=OBJECT_ID('railsync.bank_ledger_sync') AND c.name='started_at')
  ALTER TABLE railsync.bank_ledger_sync DROP CONSTRAINT DF_bank_ledger_sync_started_at;

ALTER TABLE railsync.bank_ledger_sync ALTER COLUMN idempotency_key varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_ledger_sync ALTER COLUMN bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_ledger_sync ALTER COLUMN outcome varchar(32) NOT NULL;
ALTER TABLE railsync.bank_ledger_sync ALTER COLUMN started_at datetimeoffset(6) NOT NULL;
ALTER TABLE railsync.bank_ledger_sync ALTER COLUMN completed_at datetimeoffset(6) NULL;

IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bank_ledger_sync_started_at')
  ALTER TABLE railsync.bank_ledger_sync ADD CONSTRAINT DF_bank_ledger_sync_started_at DEFAULT (sysutcdatetime()) FOR started_at;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bls_attempt')
  ALTER TABLE railsync.bank_ledger_sync ADD CONSTRAINT CK_bls_attempt CHECK (attempt > 0);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bls_outcome')
  ALTER TABLE railsync.bank_ledger_sync ADD CONSTRAINT CK_bls_outcome CHECK (outcome IN ('POSTED','ALREADY_POSTED','REJECTED','RETRYABLE_FAILURE','DEAD_LETTERED'));
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_ledger_sync') AND name='bank_ledger_sync_attempt_uq')
  ALTER TABLE railsync.bank_ledger_sync ADD CONSTRAINT bank_ledger_sync_attempt_uq UNIQUE (shadow_id, attempt);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_ledger_sync') AND name='bank_ledger_sync_single_posting_uq')
  CREATE UNIQUE INDEX bank_ledger_sync_single_posting_uq ON railsync.bank_ledger_sync(idempotency_key) WHERE outcome='POSTED';

-- ==================== railsync.bank_reconciliation ====================
IF EXISTS (SELECT 1 FROM sys.default_constraints dc JOIN sys.columns c ON c.object_id=dc.parent_object_id AND c.column_id=dc.parent_column_id WHERE dc.parent_object_id=OBJECT_ID('railsync.bank_reconciliation') AND c.name='evaluated_at')
  ALTER TABLE railsync.bank_reconciliation DROP CONSTRAINT DF_bankrecon_eval;

ALTER TABLE railsync.bank_reconciliation ALTER COLUMN bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_reconciliation ALTER COLUMN environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_reconciliation ALTER COLUMN verdict varchar(32) NOT NULL;
ALTER TABLE railsync.bank_reconciliation ALTER COLUMN source_side nvarchar(max) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_reconciliation ALTER COLUMN primary_side nvarchar(max) COLLATE Latin1_General_100_BIN2 NULL;
ALTER TABLE railsync.bank_reconciliation ALTER COLUMN ull_side nvarchar(max) COLLATE Latin1_General_100_BIN2 NULL;
ALTER TABLE railsync.bank_reconciliation ALTER COLUMN difference nvarchar(max) COLLATE Latin1_General_100_BIN2 NULL;
ALTER TABLE railsync.bank_reconciliation ALTER COLUMN evaluated_at datetimeoffset(6) NOT NULL;

IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bankrecon_eval')
  ALTER TABLE railsync.bank_reconciliation ADD CONSTRAINT DF_bankrecon_eval DEFAULT (sysutcdatetime()) FOR evaluated_at;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_br_verdict')
  ALTER TABLE railsync.bank_reconciliation ADD CONSTRAINT CK_br_verdict CHECK (verdict IN ('MATCHED','MISSING','DUPLICATE','AMOUNT_MISMATCH','CURRENCY_MISMATCH',
    'REFERENCE_MISMATCH','STATE_MISMATCH','TIMESTAMP_EXCEPTION','UNRESOLVED','QUARANTINED'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_br_source_json')
  ALTER TABLE railsync.bank_reconciliation ADD CONSTRAINT CK_br_source_json CHECK (ISJSON(source_side)=1);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_br_primary_json')
  ALTER TABLE railsync.bank_reconciliation ADD CONSTRAINT CK_br_primary_json CHECK (primary_side IS NULL OR ISJSON(primary_side)=1);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_br_ull_json')
  ALTER TABLE railsync.bank_reconciliation ADD CONSTRAINT CK_br_ull_json CHECK (ull_side IS NULL OR ISJSON(ull_side)=1);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_br_difference_json')
  ALTER TABLE railsync.bank_reconciliation ADD CONSTRAINT CK_br_difference_json CHECK (difference IS NULL OR ISJSON(difference)=1);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_reconciliation') AND name='bank_reconciliation_delivery_idx')
  CREATE INDEX bank_reconciliation_delivery_idx ON railsync.bank_reconciliation(correlation_id, bank_id, environment, shadow_id, verdict);

-- ==================== railsync.bank_vault_binding ====================
IF EXISTS (SELECT 1 FROM sys.default_constraints dc JOIN sys.columns c ON c.object_id=dc.parent_object_id AND c.column_id=dc.parent_column_id WHERE dc.parent_object_id=OBJECT_ID('railsync.bank_vault_binding') AND c.name='granted_at')
  ALTER TABLE railsync.bank_vault_binding DROP CONSTRAINT DF_bank_vault_binding_granted_at;

ALTER TABLE railsync.bank_vault_binding ALTER COLUMN node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_vault_binding ALTER COLUMN bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_vault_binding ALTER COLUMN vault_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_vault_binding ALTER COLUMN currency varchar(8) NOT NULL;
ALTER TABLE railsync.bank_vault_binding ALTER COLUMN environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL;
ALTER TABLE railsync.bank_vault_binding ALTER COLUMN granted_at datetimeoffset(6) NOT NULL;
ALTER TABLE railsync.bank_vault_binding ALTER COLUMN revoked_at datetimeoffset(6) NULL;

IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bank_vault_binding_granted_at')
  ALTER TABLE railsync.bank_vault_binding ADD CONSTRAINT DF_bank_vault_binding_granted_at DEFAULT (sysutcdatetime()) FOR granted_at;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bvb_reconciliation_policy')
  ALTER TABLE railsync.bank_vault_binding ADD CONSTRAINT DF_bvb_reconciliation_policy DEFAULT N'{}' FOR reconciliation_policy;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bvb_permissions_json')
  ALTER TABLE railsync.bank_vault_binding ADD CONSTRAINT CK_bvb_permissions_json CHECK (ISJSON(permissions)=1);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bvb_recon_policy_json')
  ALTER TABLE railsync.bank_vault_binding ADD CONSTRAINT CK_bvb_recon_policy_json CHECK (ISJSON(reconciliation_policy)=1);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('railsync.bank_vault_binding') AND name='bank_vault_binding_active_uq')
  ALTER TABLE railsync.bank_vault_binding ADD CONSTRAINT bank_vault_binding_active_uq UNIQUE (node_id, vault_id, currency);

-- ==================== Foreign keys (WITH NOCHECK: pre-existing orphans) ====================
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name='fk_bnr_node')
  ALTER TABLE railsync.bank_node_readiness WITH NOCHECK ADD CONSTRAINT fk_bnr_node FOREIGN KEY (node_id) REFERENCES railsync.bank_agent_node(node_id);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name='fk_bls_shadow')
  ALTER TABLE railsync.bank_ledger_sync WITH NOCHECK ADD CONSTRAINT fk_bls_shadow FOREIGN KEY (shadow_id) REFERENCES railsync.bank_shadow_ledger(shadow_id);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name='fk_br_shadow')
  ALTER TABLE railsync.bank_reconciliation WITH NOCHECK ADD CONSTRAINT fk_br_shadow FOREIGN KEY (shadow_id) REFERENCES railsync.bank_shadow_ledger(shadow_id);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name='fk_bvb_node')
  ALTER TABLE railsync.bank_vault_binding WITH NOCHECK ADD CONSTRAINT fk_bvb_node FOREIGN KEY (node_id) REFERENCES railsync.bank_agent_node(node_id);

COMMIT TRANSACTION;
GO

CREATE OR ALTER TRIGGER railsync.bank_vault_binding_permissions
ON railsync.bank_vault_binding AFTER INSERT, UPDATE AS
BEGIN
    IF EXISTS (
        SELECT 1 FROM inserted WHERE LEFT(LTRIM(permissions), 1) <> N'['
    ) OR EXISTS (
        SELECT 1 FROM inserted CROSS APPLY OPENJSON(permissions)
        WHERE [type] <> 1 OR [value] COLLATE Latin1_General_100_BIN2 NOT IN (
            'READ_LEDGER','READ_BALANCE','RECONCILE','PUBLISH_LEDGER_EVENT','REQUEST_POSTING','REQUEST_SETTLEMENT')
    )
        THROW 51001, 'Invalid bank binding permission array', 1;
END;
GO
