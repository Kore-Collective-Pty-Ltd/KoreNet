SET XACT_ABORT ON;
BEGIN TRANSACTION;

-- Drop CHECK constraints and defaults that would block type realignment
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT CK_bsl_direction;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT CK_bsl_ledger_state;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT CK_bsl_recon_state;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT CK_bsl_attempts;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT CK_bsl_seq;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT CK_bsl_canonical_json;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT DF_bsl_received_ts;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT DF_bsl_ledger_state;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT DF_bsl_recon_state;
ALTER TABLE railsync.bank_shadow_ledger DROP CONSTRAINT DF_bsl_proc_attempts;

-- Align column types/collations to migration of record (001_sqlserver.sql)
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

-- Restore defaults
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_received_ts DEFAULT (sysutcdatetime()) FOR received_timestamp;
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_ledger_state DEFAULT 'OBSERVED' FOR ledger_state;
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_recon_state DEFAULT 'UNRESOLVED' FOR reconciliation_state;
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_proc_attempts DEFAULT 0 FOR processing_attempts;

-- Restore CHECK constraints (state lists extended with QUARANTINED to cover seeded rows)
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_direction CHECK (direction IN ('DEBIT','CREDIT'));
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_ledger_state CHECK (ledger_state IN ('OBSERVED','CANONICALIZED','PUBLISHED','SYNCED','SYNC_FAILED','DEAD_LETTERED','QUARANTINED'));
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_recon_state CHECK (reconciliation_state IN ('MATCHED','MISSING','DUPLICATE','AMOUNT_MISMATCH','CURRENCY_MISMATCH','REFERENCE_MISMATCH','STATE_MISMATCH','TIMESTAMP_EXCEPTION','UNRESOLVED','QUARANTINED'));
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_attempts CHECK (processing_attempts >= 0);
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_seq CHECK (sequence_number IS NULL OR sequence_number > 0);
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_canonical_json CHECK (ISJSON(canonical_payload)=1);

-- Missing indexes/constraints from migration of record
CREATE INDEX bank_shadow_ledger_stream_idx ON railsync.bank_shadow_ledger(stream_id, sequence_number);
ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT bank_shadow_ledger_idem_uq UNIQUE (idempotency_key);

COMMIT TRANSACTION;
