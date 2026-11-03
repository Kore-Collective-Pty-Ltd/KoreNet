BEGIN TRANSACTION;
DECLARE @lockResult INT;
EXEC @lockResult = sp_getapplock
    @Resource = 'executor-persistence-schema',
    @LockMode = 'Exclusive',
    @LockOwner = 'Transaction',
    @LockTimeout = 10000;
IF @lockResult < 0 THROW 51000, 'executor-persistence-schema applock unavailable', 1;
IF SCHEMA_ID(N'executor_persistence') IS NULL
    EXEC(N'CREATE SCHEMA executor_persistence');
REVOKE SELECT, INSERT, UPDATE, DELETE ON SCHEMA::executor_persistence TO public;
IF OBJECT_ID(N'executor_persistence.schema_version', N'U') IS NULL
CREATE TABLE executor_persistence.schema_version (
    singleton bit NOT NULL PRIMARY KEY DEFAULT 1 CHECK (singleton = 1),
    version int NOT NULL CHECK (version = 1)
);
IF NOT EXISTS (SELECT 1 FROM executor_persistence.schema_version)
    INSERT INTO executor_persistence.schema_version (singleton, version) VALUES (1, 1);
IF OBJECT_ID(N'executor_persistence.migrations', N'U') IS NULL
CREATE TABLE executor_persistence.migrations (
    migration_id nvarchar(200) NOT NULL PRIMARY KEY,
    sha256 char(64) NOT NULL CHECK (LEN(sha256) = 64 AND sha256 NOT LIKE '%[^0-9a-f]%'),
    applied_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'executor_persistence.runs', N'U') IS NULL
CREATE TABLE executor_persistence.runs (
    tenant_id uniqueidentifier NOT NULL,
    correlation_id uniqueidentifier NOT NULL,
    runbook_id nvarchar(200) NOT NULL,
    idempotency_key_sha256 char(64) NOT NULL CHECK (LEN(idempotency_key_sha256) = 64 AND idempotency_key_sha256 NOT LIKE '%[^0-9a-f]%'),
    parameters_sha256 char(64) NOT NULL CHECK (LEN(parameters_sha256) = 64 AND parameters_sha256 NOT LIKE '%[^0-9a-f]%'),
    authority_id nvarchar(256) NOT NULL,
    acceptance_receipt nvarchar(max) NOT NULL CHECK (ISJSON(acceptance_receipt) = 1),
    phase nvarchar(16) NOT NULL DEFAULT 'DISPATCHING' CHECK (phase IN ('DISPATCHING', 'ACCEPTED', 'COMPLETED', 'FAILED', 'UNKNOWN')),
    result nvarchar(max) NULL CHECK (result IS NULL OR ISJSON(result) = 1),
    result_sha256 char(64) NULL CHECK (result_sha256 IS NULL OR (LEN(result_sha256) = 64 AND result_sha256 NOT LIKE '%[^0-9a-f]%')),
    created_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME(),
    recorded_at datetimeoffset NULL,
    CONSTRAINT PK_executor_persistence_runs PRIMARY KEY NONCLUSTERED (tenant_id, correlation_id),
    CONSTRAINT UQ_executor_persistence_runs_idem UNIQUE NONCLUSTERED (tenant_id, runbook_id, idempotency_key_sha256),
    CHECK ((phase = 'DISPATCHING' AND recorded_at IS NULL AND result IS NULL AND result_sha256 IS NULL)
        OR (phase <> 'DISPATCHING' AND recorded_at IS NOT NULL AND result IS NOT NULL AND result_sha256 IS NOT NULL))
);
IF OBJECT_ID(N'executor_persistence.artifacts', N'U') IS NULL
CREATE TABLE executor_persistence.artifacts (
    tenant_id uniqueidentifier NOT NULL,
    correlation_id uniqueidentifier NOT NULL,
    name nvarchar(512) NOT NULL CHECK (LEN(name) BETWEEN 1 AND 512),
    content_sha256 char(64) NOT NULL CHECK (LEN(content_sha256) = 64 AND content_sha256 NOT LIKE '%[^0-9a-f]%'),
    content varbinary(max) NOT NULL CHECK (DATALENGTH(content) <= 67108864),
    recorded_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_executor_persistence_artifacts PRIMARY KEY NONCLUSTERED (tenant_id, correlation_id, name),
    CONSTRAINT FK_executor_persistence_artifacts_runs FOREIGN KEY (tenant_id, correlation_id)
        REFERENCES executor_persistence.runs (tenant_id, correlation_id)
);
IF OBJECT_ID(N'executor_persistence.operation_claims', N'U') IS NULL
CREATE TABLE executor_persistence.operation_claims (
    tenant_id uniqueidentifier NOT NULL,
    correlation_id uniqueidentifier NOT NULL,
    runbook_id nvarchar(200) NOT NULL,
    reference_sha256 char(64) NOT NULL CHECK (LEN(reference_sha256) = 64 AND reference_sha256 NOT LIKE '%[^0-9a-f]%'),
    idempotency_id uniqueidentifier NOT NULL,
    payload_sha256 char(64) NOT NULL CHECK (LEN(payload_sha256) = 64 AND payload_sha256 NOT LIKE '%[^0-9a-f]%'),
    binding_sha256 char(64) NOT NULL CHECK (LEN(binding_sha256) = 64 AND binding_sha256 NOT LIKE '%[^0-9a-f]%'),
    recorded_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_executor_persistence_operation_claims PRIMARY KEY NONCLUSTERED (tenant_id, runbook_id, reference_sha256),
    CONSTRAINT UQ_executor_persistence_operation_claims_idem UNIQUE NONCLUSTERED (tenant_id, runbook_id, idempotency_id),
    CONSTRAINT FK_executor_persistence_operation_claims_runs FOREIGN KEY (tenant_id, correlation_id)
        REFERENCES executor_persistence.runs (tenant_id, correlation_id)
);
IF OBJECT_ID(N'executor_persistence.evidence_exports', N'U') IS NULL
CREATE TABLE executor_persistence.evidence_exports (
    tenant_id uniqueidentifier NOT NULL,
    bundle_sha256 char(64) NOT NULL CHECK (LEN(bundle_sha256) = 64 AND bundle_sha256 NOT LIKE '%[^0-9a-f]%'),
    deployment_uid uniqueidentifier NOT NULL,
    export_correlation_id uniqueidentifier NOT NULL,
    exported_at datetimeoffset NOT NULL,
    raw_bundle varbinary(max) NOT NULL CHECK (DATALENGTH(raw_bundle) <= 402653184),
    imported_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_executor_persistence_evidence_exports PRIMARY KEY NONCLUSTERED (tenant_id, bundle_sha256)
);
IF OBJECT_ID(N'executor_persistence.historical_evidence', N'U') IS NULL
CREATE TABLE executor_persistence.historical_evidence (
    tenant_id uniqueidentifier NOT NULL,
    bundle_sha256 char(64) NOT NULL,
    deployment_uid uniqueidentifier NOT NULL,
    pod_uid uniqueidentifier NOT NULL,
    source_path nvarchar(512) NOT NULL,
    content_sha256 char(64) NOT NULL CHECK (LEN(content_sha256) = 64 AND content_sha256 NOT LIKE '%[^0-9a-f]%'),
    content varbinary(max) NOT NULL CHECK (DATALENGTH(content) <= 67108864),
    CONSTRAINT PK_executor_persistence_historical_evidence PRIMARY KEY NONCLUSTERED (tenant_id, bundle_sha256, pod_uid, source_path),
    CONSTRAINT FK_executor_persistence_historical_evidence_exports FOREIGN KEY (tenant_id, bundle_sha256)
        REFERENCES executor_persistence.evidence_exports (tenant_id, bundle_sha256)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'historical_evidence_source_lookup'
    AND object_id = OBJECT_ID(N'executor_persistence.historical_evidence'))
CREATE NONCLUSTERED INDEX historical_evidence_source_lookup
    ON executor_persistence.historical_evidence (tenant_id, deployment_uid, source_path);
COMMIT TRANSACTION;
