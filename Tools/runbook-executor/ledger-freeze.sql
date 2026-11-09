BEGIN TRANSACTION;

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'ledger_freeze')
    EXEC(N'CREATE SCHEMA ledger_freeze');
REVOKE ALL ON SCHEMA::ledger_freeze FROM public;

IF OBJECT_ID(N'ledger_freeze.mappings', N'U') IS NULL
CREATE TABLE ledger_freeze.mappings (
    mapping_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT pk_ledger_freeze_mappings PRIMARY KEY,
    revision BIGINT NOT NULL CHECK (revision > 0),
    state NVARCHAR(20) NOT NULL CHECK (state IN ('DRAFT','REVIEWED','ACTIVE','SUPERSEDED','REVOKED')),
    tenant_id UNIQUEIDENTIFIER NOT NULL,
    operational_registry NVARCHAR(128) NOT NULL CHECK (operational_registry = 'dbo.Vaults'),
    operational_vault_id NVARCHAR(100) NOT NULL,
    action NVARCHAR(20) NOT NULL CHECK (action IN ('RELEASE','CORRECT')),
    binding NVARCHAR(MAX) NOT NULL CHECK (ISJSON(binding) = 1),
    expires_at DATETIME2 NOT NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'one_active_vault_action' AND object_id = OBJECT_ID(N'ledger_freeze.mappings'))
CREATE UNIQUE INDEX one_active_vault_action ON ledger_freeze.mappings
    (operational_registry, operational_vault_id, action) WHERE state = 'ACTIVE';

IF OBJECT_ID(N'ledger_freeze.mapping_history', N'U') IS NULL
CREATE TABLE ledger_freeze.mapping_history (
    mapping_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT fk_lf_history_mappings REFERENCES ledger_freeze.mappings(mapping_id),
    revision BIGINT NOT NULL,
    state NVARCHAR(20) NOT NULL,
    binding NVARCHAR(MAX) NOT NULL CHECK (ISJSON(binding) = 1),
    authority_id NVARCHAR(256) NOT NULL,
    acceptance_receipt NVARCHAR(MAX) NOT NULL CHECK (ISJSON(acceptance_receipt) = 1),
    correlation_id UNIQUEIDENTIFIER NOT NULL,
    reason NVARCHAR(MAX) NOT NULL,
    recorded_at DATETIME2 NOT NULL CONSTRAINT df_lf_history_recorded DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_ledger_freeze_mapping_history PRIMARY KEY (mapping_id, revision)
);

IF OBJECT_ID(N'ledger_freeze.operations', N'U') IS NULL
CREATE TABLE ledger_freeze.operations (
    tenant_id UNIQUEIDENTIFIER NOT NULL,
    idempotency_sha256 CHAR(64) NOT NULL,
    parameters_sha256 CHAR(64) NOT NULL,
    correlation_id UNIQUEIDENTIFIER NOT NULL,
    action NVARCHAR(64) NOT NULL,
    result NVARCHAR(MAX) NOT NULL CHECK (ISJSON(result) = 1),
    recorded_at DATETIME2 NOT NULL CONSTRAINT df_lf_operations_recorded DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_ledger_freeze_operations PRIMARY KEY (tenant_id, idempotency_sha256)
);

IF OBJECT_ID(N'ledger_freeze.releases', N'U') IS NULL
CREATE TABLE ledger_freeze.releases (
    kore_id NVARCHAR(50) NOT NULL,
    operational_vault_id NVARCHAR(100) NOT NULL,
    freeze_version NVARCHAR(64) NOT NULL,
    mapping_id UNIQUEIDENTIFIER NOT NULL,
    mapping_revision BIGINT NOT NULL,
    tenant_id UNIQUEIDENTIFIER NOT NULL,
    idempotency_sha256 CHAR(64) NOT NULL,
    CONSTRAINT pk_ledger_freeze_releases PRIMARY KEY (kore_id, freeze_version, operational_vault_id),
    CONSTRAINT fk_lf_releases_operations FOREIGN KEY (tenant_id, idempotency_sha256)
        REFERENCES ledger_freeze.operations(tenant_id, idempotency_sha256)
);

IF OBJECT_ID(N'ledger_freeze.corrections', N'U') IS NULL
CREATE TABLE ledger_freeze.corrections (
    correction_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT pk_ledger_freeze_corrections PRIMARY KEY,
    tenant_id UNIQUEIDENTIFIER NOT NULL,
    idempotency_sha256 CHAR(64) NOT NULL,
    mapping_id UNIQUEIDENTIFIER NOT NULL,
    mapping_revision BIGINT NOT NULL,
    before_records NVARCHAR(MAX) NOT NULL CHECK (ISJSON(before_records) = 1),
    correction_evidence NVARCHAR(MAX) NOT NULL CHECK (ISJSON(correction_evidence) = 1),
    recorded_at DATETIME2 NOT NULL CONSTRAINT df_lf_corrections_recorded DEFAULT SYSUTCDATETIME(),
    CONSTRAINT fk_lf_corrections_operations FOREIGN KEY (tenant_id, idempotency_sha256)
        REFERENCES ledger_freeze.operations(tenant_id, idempotency_sha256)
);

IF OBJECT_ID(N'ledger_freeze.outbox', N'U') IS NULL
CREATE TABLE ledger_freeze.outbox (
    event_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT pk_ledger_freeze_outbox PRIMARY KEY,
    tenant_id UNIQUEIDENTIFIER NOT NULL,
    correlation_id UNIQUEIDENTIFIER NOT NULL,
    causation_id UNIQUEIDENTIFIER NOT NULL,
    event_type NVARCHAR(128) NOT NULL,
    payload NVARCHAR(MAX) NOT NULL CHECK (ISJSON(payload) = 1),
    timestamp_utc DATETIME2 NOT NULL CONSTRAINT df_lf_outbox_ts DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'ledger_freeze.outbox_delivery', N'U') IS NULL
CREATE TABLE ledger_freeze.outbox_delivery (
    event_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT fk_lf_delivery_outbox REFERENCES ledger_freeze.outbox(event_id),
    destination NVARCHAR(16) NOT NULL CHECK (destination IN ('EVENTBUS','TEAMS')),
    acknowledged_at DATETIME2 NOT NULL CONSTRAINT df_lf_delivery_ack DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_ledger_freeze_outbox_delivery PRIMARY KEY (event_id, destination)
);

-- Monotonic FreezeVersion on the frozen-KoreID ledger (sequence-backed identity)
IF NOT EXISTS (SELECT 1 FROM sys.sequences WHERE object_id = OBJECT_ID(N'ledger_freeze.freeze_version_seq'))
    EXEC(N'CREATE SEQUENCE ledger_freeze.freeze_version_seq AS BIGINT START WITH 1 INCREMENT BY 1');
IF COL_LENGTH(N'dbo.LedgerFrozenKoreIds', N'FreezeVersion') IS NULL
BEGIN
    ALTER TABLE dbo.LedgerFrozenKoreIds ADD FreezeVersion BIGINT NULL;
    WITH numbered AS (
        SELECT FreezeVersion, ROW_NUMBER() OVER (ORDER BY KoreId) AS rn
        FROM dbo.LedgerFrozenKoreIds)
    UPDATE numbered SET FreezeVersion = rn;
    ALTER TABLE dbo.LedgerFrozenKoreIds ALTER COLUMN FreezeVersion BIGINT NOT NULL;
    ALTER TABLE dbo.LedgerFrozenKoreIds ADD CONSTRAINT DF_LedgerFrozenKoreIds_FreezeVersion
        DEFAULT (NEXT VALUE FOR ledger_freeze.freeze_version_seq) FOR FreezeVersion;
    DECLARE @mx BIGINT;
    SELECT @mx = ISNULL(MAX(FreezeVersion), 0) FROM dbo.LedgerFrozenKoreIds;
    EXEC(N'ALTER SEQUENCE ledger_freeze.freeze_version_seq RESTART WITH ' + CONVERT(nvarchar(20), @mx + 1));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ledger_freeze_version' AND object_id = OBJECT_ID(N'dbo.LedgerFrozenKoreIds'))
    CREATE UNIQUE INDEX ledger_freeze_version ON dbo.LedgerFrozenKoreIds (FreezeVersion);

-- Serialization + immutability enforcement (AFTER triggers; DML changes roll back on THROW).
-- TRUNCATE on these tables requires ALTER permission, which the application role is denied,
-- and is additionally barred by schema-level REVOKE below.
IF OBJECT_ID(N'dbo.ledger_entry_writer_lock', N'TR') IS NULL
EXEC(N'CREATE TRIGGER dbo.ledger_entry_writer_lock ON dbo.ShadowLedgerEntries AFTER INSERT, UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    IF (SELECT transaction_isolation_level FROM sys.dm_exec_sessions WHERE session_id = @@SPID) <> 2
        THROW 55000, ''Ledger writer requires read committed isolation'', 1;
    DECLARE @rc INT;
    EXEC @rc = sp_getapplock @Resource = ''ledger_freeze_writer'', @LockMode = ''Exclusive'',
        @LockOwner = ''Transaction'', @LockTimeout = 5000;
    IF @rc < 0 THROW 55000, ''Ledger writer serialization lock unavailable'', 1;
END');

IF OBJECT_ID(N'dbo.ledger_entry_freeze_guard', N'TR') IS NULL
EXEC(N'CREATE TRIGGER dbo.ledger_entry_freeze_guard ON dbo.ShadowLedgerEntries AFTER INSERT, UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted)
        THROW 55000, ''Ledger history is append-only; use approved correction evidence'', 1;
    IF EXISTS (SELECT 1 FROM inserted i
        WHERE EXISTS (
            SELECT 1 FROM dbo.LedgerFrozenKoreIds frozen
            WHERE frozen.KoreId = i.KoreId
              AND NOT EXISTS (
                  SELECT 1 FROM ledger_freeze.releases released
                  WHERE released.kore_id = frozen.KoreId
                    AND released.freeze_version = CONVERT(nvarchar(64), frozen.FreezeVersion)
                    AND released.operational_vault_id = i.VaultId
              )
        ))
        THROW 55000, ''KoreID is frozen'', 1;
END');

IF OBJECT_ID(N'dbo.freeze_writer_lock', N'TR') IS NULL
EXEC(N'CREATE TRIGGER dbo.freeze_writer_lock ON dbo.LedgerFrozenKoreIds AFTER INSERT, UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    IF (SELECT transaction_isolation_level FROM sys.dm_exec_sessions WHERE session_id = @@SPID) <> 2
        THROW 55000, ''Ledger writer requires read committed isolation'', 1;
    DECLARE @rc INT;
    EXEC @rc = sp_getapplock @Resource = ''ledger_freeze_writer'', @LockMode = ''Exclusive'',
        @LockOwner = ''Transaction'', @LockTimeout = 5000;
    IF @rc < 0 THROW 55000, ''Ledger writer serialization lock unavailable'', 1;
END');

IF OBJECT_ID(N'dbo.freeze_preserve_history', N'TR') IS NULL
EXEC(N'CREATE TRIGGER dbo.freeze_preserve_history ON dbo.LedgerFrozenKoreIds AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    THROW 55000, ''Immutable ledger control history'', 1;
END');

IF OBJECT_ID(N'ledger_freeze.mapping_writer_lock', N'TR') IS NULL
EXEC(N'CREATE TRIGGER ledger_freeze.mapping_writer_lock ON ledger_freeze.mappings AFTER INSERT, UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    IF (SELECT transaction_isolation_level FROM sys.dm_exec_sessions WHERE session_id = @@SPID) <> 2
        THROW 55000, ''Ledger writer requires read committed isolation'', 1;
    DECLARE @rc INT;
    EXEC @rc = sp_getapplock @Resource = ''ledger_freeze_writer'', @LockMode = ''Exclusive'',
        @LockOwner = ''Transaction'', @LockTimeout = 5000;
    IF @rc < 0 THROW 55000, ''Ledger writer serialization lock unavailable'', 1;
END');

IF OBJECT_ID(N'ledger_freeze.mapping_history_immutable', N'TR') IS NULL
EXEC(N'CREATE TRIGGER ledger_freeze.mapping_history_immutable ON ledger_freeze.mapping_history AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    THROW 55000, ''Immutable ledger control history'', 1;
END');

IF OBJECT_ID(N'ledger_freeze.operations_immutable', N'TR') IS NULL
EXEC(N'CREATE TRIGGER ledger_freeze.operations_immutable ON ledger_freeze.operations AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    THROW 55000, ''Immutable ledger control history'', 1;
END');

IF OBJECT_ID(N'ledger_freeze.releases_immutable', N'TR') IS NULL
EXEC(N'CREATE TRIGGER ledger_freeze.releases_immutable ON ledger_freeze.releases AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    THROW 55000, ''Immutable ledger control history'', 1;
END');

IF OBJECT_ID(N'ledger_freeze.corrections_immutable', N'TR') IS NULL
EXEC(N'CREATE TRIGGER ledger_freeze.corrections_immutable ON ledger_freeze.corrections AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    THROW 55000, ''Immutable ledger control history'', 1;
END');

IF OBJECT_ID(N'ledger_freeze.outbox_immutable', N'TR') IS NULL
EXEC(N'CREATE TRIGGER ledger_freeze.outbox_immutable ON ledger_freeze.outbox AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    THROW 55000, ''Immutable ledger control history'', 1;
END');

IF OBJECT_ID(N'ledger_freeze.delivery_immutable', N'TR') IS NULL
EXEC(N'CREATE TRIGGER ledger_freeze.delivery_immutable ON ledger_freeze.outbox_delivery AFTER UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    THROW 55000, ''Immutable ledger control history'', 1;
END');

REVOKE ALL ON SCHEMA::ledger_freeze FROM public;

COMMIT TRANSACTION;
