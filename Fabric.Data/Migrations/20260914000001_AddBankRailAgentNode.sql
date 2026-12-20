SET XACT_ABORT ON;
IF DB_NAME() <> N'korenet_fabric'
    THROW 51000, 'Wrong database for FNB evidence schema', 1;
IF (SELECT compatibility_level FROM sys.databases WHERE name = DB_NAME()) < 130
    THROW 51000, 'OPENJSON requires compatibility level 130 or higher', 1;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'railsync') IS NULL EXEC(N'CREATE SCHEMA railsync');
GO
IF OBJECT_ID(N'railsync.bank_agent_node', N'U') IS NULL
CREATE TABLE railsync.bank_agent_node (
    node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
    bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL,
    bank_name nvarchar(max) NOT NULL, bank_swift nvarchar(32),
    node_side nvarchar(32) NOT NULL CHECK (node_side IN ('KORENET', 'BANK_FACING')),
    environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL
        CHECK (environment IN ('production', 'qa', 'development')),
    region nvarchar(100) NOT NULL, tenant_id uniqueidentifier NOT NULL,
    cluster nvarchar(200), namespace nvarchar(200), protocol nvarchar(32) NOT NULL,
    api_version nvarchar(100) NOT NULL,
    capabilities nvarchar(max) NOT NULL DEFAULT N'[]' CHECK (ISJSON(capabilities)=1),
    schema_versions nvarchar(max) NOT NULL DEFAULT N'[]' CHECK (ISJSON(schema_versions)=1),
    endpoint_host nvarchar(max), credential_reference nvarchar(max), certificate_reference nvarchar(max),
    enabled bit NOT NULL DEFAULT 0, production_enabled bit NOT NULL DEFAULT 0,
    registered_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME(),
    last_heartbeat_at datetimeoffset(6), last_readiness_at datetimeoffset(6),
    last_sync_at datetimeoffset(6), last_reconciliation_at datetimeoffset(6)
);
IF OBJECT_ID(N'railsync.bank_node_readiness', N'U') IS NULL
CREATE TABLE railsync.bank_node_readiness (
    readiness_id uniqueidentifier NOT NULL PRIMARY KEY,
    node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL REFERENCES railsync.bank_agent_node(node_id),
    bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL,
    environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    state nvarchar(40) NOT NULL CHECK (state IN (
        'NOT_CONFIGURED', 'CONFIGURED', 'CREDENTIAL_PENDING', 'ENDPOINT_PENDING',
        'NETWORK_BLOCKED', 'AUTH_PENDING', 'NODE_REACHABLE', 'BANK_AGENT_REACHABLE',
        'VAULT_READY', 'LEDGER_READY', 'SERVICEBUS_READY', 'SYNC_READY',
        'PRODUCTION_READY', 'DEGRADED', 'FAILED')),
    checks nvarchar(max) NOT NULL CHECK (ISJSON(checks)=1),
    blocking_gaps nvarchar(max) NOT NULL DEFAULT N'[]' CHECK (ISJSON(blocking_gaps)=1),
    correlation_id uniqueidentifier NOT NULL,
    evaluated_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'railsync.bank_shadow_ledger', N'U') IS NULL
CREATE TABLE railsync.bank_shadow_ledger (
    shadow_id uniqueidentifier NOT NULL PRIMARY KEY,
    idempotency_key varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
    bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL,
    environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    source_node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL,
    destination_node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL,
    bank_transaction_id nvarchar(max), uetr nvarchar(100), end_to_end_id nvarchar(max), account_id nvarchar(max),
    value_date date, amount decimal(38,6) NOT NULL, currency char(3) NOT NULL,
    direction varchar(6) NOT NULL CHECK (direction IN ('DEBIT', 'CREDIT')),
    bank_state nvarchar(max), event_timestamp datetimeoffset(6) NOT NULL,
    received_timestamp datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME(),
    raw_payload_sha256 char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    canonical_sha256 char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    canonical_payload nvarchar(max) COLLATE Latin1_General_100_BIN2 NOT NULL CHECK (ISJSON(canonical_payload)=1),
    ledger_state varchar(32) NOT NULL DEFAULT 'OBSERVED'
        CHECK (ledger_state IN ('OBSERVED','CANONICALIZED','PUBLISHED','SYNCED','SYNC_FAILED','DEAD_LETTERED')),
    reconciliation_state varchar(32) NOT NULL DEFAULT 'UNRESOLVED'
        CHECK (reconciliation_state IN ('MATCHED','MISSING','DUPLICATE','AMOUNT_MISMATCH','CURRENCY_MISMATCH',
            'REFERENCE_MISMATCH','STATE_MISMATCH','TIMESTAMP_EXCEPTION','UNRESOLVED')),
    processing_attempts int NOT NULL DEFAULT 0 CHECK (processing_attempts >= 0),
    servicebus_message_id nvarchar(max), correlation_id uniqueidentifier NOT NULL,
    causation_id uniqueidentifier, schema_version nvarchar(100) NOT NULL,
    stream_id nvarchar(200) COLLATE Latin1_General_100_BIN2,
    sequence_number bigint CHECK (sequence_number > 0)
);
IF OBJECT_ID(N'railsync.bank_ledger_sync', N'U') IS NULL
CREATE TABLE railsync.bank_ledger_sync (
    sync_id uniqueidentifier NOT NULL PRIMARY KEY,
    shadow_id uniqueidentifier NOT NULL REFERENCES railsync.bank_shadow_ledger(shadow_id),
    idempotency_key varchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
    bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL,
    attempt int NOT NULL CHECK (attempt > 0),
    outcome varchar(32) NOT NULL CHECK (outcome IN ('POSTED','ALREADY_POSTED','REJECTED','RETRYABLE_FAILURE','DEAD_LETTERED')),
    primary_ledger_ref nvarchar(max), failure_code nvarchar(max), failure_detail nvarchar(max),
    correlation_id uniqueidentifier NOT NULL, causation_id uniqueidentifier,
    started_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME(), completed_at datetimeoffset(6),
    CONSTRAINT bank_ledger_sync_attempt_uq UNIQUE (shadow_id, attempt)
);
IF OBJECT_ID(N'railsync.bank_reconciliation', N'U') IS NULL
CREATE TABLE railsync.bank_reconciliation (
    reconciliation_id uniqueidentifier NOT NULL PRIMARY KEY,
    shadow_id uniqueidentifier REFERENCES railsync.bank_shadow_ledger(shadow_id),
    bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL,
    environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    verdict varchar(32) NOT NULL CHECK (verdict IN ('MATCHED','MISSING','DUPLICATE','AMOUNT_MISMATCH','CURRENCY_MISMATCH',
        'REFERENCE_MISMATCH','STATE_MISMATCH','TIMESTAMP_EXCEPTION','UNRESOLVED')),
    source_side nvarchar(max) COLLATE Latin1_General_100_BIN2 NOT NULL CHECK (ISJSON(source_side)=1),
    primary_side nvarchar(max) COLLATE Latin1_General_100_BIN2 CHECK (ISJSON(primary_side)=1),
    ull_side nvarchar(max) COLLATE Latin1_General_100_BIN2 CHECK (ISJSON(ull_side)=1),
    difference nvarchar(max) COLLATE Latin1_General_100_BIN2 CHECK (ISJSON(difference)=1),
    correlation_id uniqueidentifier NOT NULL,
    evaluated_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'railsync.bank_vault_binding', N'U') IS NULL
CREATE TABLE railsync.bank_vault_binding (
    binding_id uniqueidentifier NOT NULL PRIMARY KEY,
    node_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL REFERENCES railsync.bank_agent_node(node_id),
    bank_id nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL,
    vault_id nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL,
    account_context nvarchar(max), currency char(3) NOT NULL,
    environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
    ledger_reference nvarchar(max) NOT NULL, shadow_reference nvarchar(max) NOT NULL,
    settlement_context nvarchar(max), permissions nvarchar(max) NOT NULL CHECK (ISJSON(permissions)=1),
    reconciliation_policy nvarchar(max) NOT NULL DEFAULT N'{}' CHECK (ISJSON(reconciliation_policy)=1),
    granted_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME(), revoked_at datetimeoffset(6),
    CONSTRAINT bank_vault_binding_active_uq UNIQUE (node_id, vault_id, currency)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'railsync.bank_ledger_sync') AND name=N'bank_ledger_sync_single_posting_uq')
CREATE UNIQUE INDEX bank_ledger_sync_single_posting_uq ON railsync.bank_ledger_sync(idempotency_key) WHERE outcome='POSTED';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'railsync.bank_shadow_ledger') AND name=N'bank_shadow_ledger_stream_idx')
CREATE INDEX bank_shadow_ledger_stream_idx ON railsync.bank_shadow_ledger(stream_id, sequence_number);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'railsync.bank_reconciliation') AND name=N'bank_reconciliation_delivery_idx')
CREATE INDEX bank_reconciliation_delivery_idx ON railsync.bank_reconciliation(correlation_id, bank_id, environment, shadow_id, verdict);
GO
CREATE OR ALTER TRIGGER railsync.bank_shadow_ledger_immutable
ON railsync.bank_shadow_ledger AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted) AND NOT EXISTS (SELECT 1 FROM inserted)
        THROW 51001, 'Bank observations cannot be deleted', 1;
    IF UPDATE(shadow_id) OR UPDATE(idempotency_key) OR UPDATE(bank_id) OR UPDATE(environment)
       OR UPDATE(source_node_id) OR UPDATE(destination_node_id) OR UPDATE(bank_transaction_id)
       OR UPDATE(uetr) OR UPDATE(end_to_end_id) OR UPDATE(account_id) OR UPDATE(value_date)
       OR UPDATE(amount) OR UPDATE(currency) OR UPDATE(direction) OR UPDATE(bank_state)
       OR UPDATE(event_timestamp) OR UPDATE(received_timestamp) OR UPDATE(raw_payload_sha256)
       OR UPDATE(canonical_sha256) OR UPDATE(canonical_payload) OR UPDATE(correlation_id)
       OR UPDATE(causation_id) OR UPDATE(schema_version) OR UPDATE(stream_id) OR UPDATE(sequence_number)
        THROW 51001, 'Bank observation evidence is immutable', 1;
END;
GO
CREATE OR ALTER TRIGGER railsync.bank_ledger_sync_immutable
ON railsync.bank_ledger_sync AFTER UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Sync attempt evidence is append-only', 1;
END;
GO
CREATE OR ALTER TRIGGER railsync.bank_reconciliation_immutable
ON railsync.bank_reconciliation AFTER UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Reconciliation evidence is append-only', 1;
END;
GO
CREATE OR ALTER TRIGGER railsync.bank_node_readiness_immutable
ON railsync.bank_node_readiness AFTER UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Readiness evidence is append-only', 1;
END;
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
COMMIT TRANSACTION;
