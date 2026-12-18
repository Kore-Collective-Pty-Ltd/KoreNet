BEGIN TRANSACTION;
-- Executor persistence on Azure SQL (KoreNetProd). Converge script: creates
-- the schema fresh OR tightens the DC10-consolidated variant (nvarchar(max)
-- columns, PKs only) to the hardened target state. Idempotent.
IF SCHEMA_ID(N'executor_persistence') IS NULL EXEC(N'CREATE SCHEMA executor_persistence');
IF OBJECT_ID(N'executor_persistence.schema_version', N'U') IS NULL
    CREATE TABLE executor_persistence.schema_version (
        singleton bit NOT NULL CONSTRAINT pk_executor_schema_version PRIMARY KEY DEFAULT 1,
        version int NOT NULL CONSTRAINT ck_executor_schema_version CHECK (version = 1),
        CONSTRAINT ck_executor_schema_version_singleton CHECK (singleton = 1)
    );
IF NOT EXISTS (SELECT 1 FROM executor_persistence.schema_version WHERE singleton = 1)
    INSERT INTO executor_persistence.schema_version (singleton, version) VALUES (1, 1);

IF OBJECT_ID(N'executor_persistence.runs', N'U') IS NULL
    CREATE TABLE executor_persistence.runs (
        tenant_id uniqueidentifier NOT NULL,
        correlation_id uniqueidentifier NOT NULL,
        runbook_id nvarchar(200) NOT NULL,
        idempotency_key_sha256 varchar(64) NOT NULL,
        parameters_sha256 varchar(64) NOT NULL,
        authority_id nvarchar(256) NOT NULL,
        acceptance_receipt nvarchar(max) NOT NULL,
        phase varchar(20) NOT NULL DEFAULT 'DISPATCHING',
        result nvarchar(max),
        result_sha256 varchar(64),
        created_at datetime2 NOT NULL DEFAULT sysutcdatetime(),
        recorded_at datetime2,
        CONSTRAINT pk_executor_runs PRIMARY KEY (tenant_id, correlation_id)
    );

-- Tighten DC10-era nvarchar(max) columns so the dedup surface is enforceable.
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='runs' AND c.name='runbook_id' AND c.max_length=-1)
    ALTER TABLE executor_persistence.runs ALTER COLUMN runbook_id nvarchar(200) NOT NULL;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='runs' AND c.name='idempotency_key_sha256' AND c.max_length=-1)
    ALTER TABLE executor_persistence.runs ALTER COLUMN idempotency_key_sha256 varchar(64) NOT NULL;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='runs' AND c.name='parameters_sha256' AND c.max_length=-1)
    ALTER TABLE executor_persistence.runs ALTER COLUMN parameters_sha256 varchar(64) NOT NULL;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='runs' AND c.name='authority_id' AND c.max_length=-1)
    ALTER TABLE executor_persistence.runs ALTER COLUMN authority_id nvarchar(256) NOT NULL;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='runs' AND c.name='phase' AND c.max_length=-1)
    ALTER TABLE executor_persistence.runs ALTER COLUMN phase varchar(20) NOT NULL;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='runs' AND c.name='result_sha256' AND c.max_length=-1)
    ALTER TABLE executor_persistence.runs ALTER COLUMN result_sha256 varchar(64) NULL;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='uq_executor_runs_idem'
               AND object_id = OBJECT_ID(N'executor_persistence.runs'))
    ALTER TABLE executor_persistence.runs ADD CONSTRAINT uq_executor_runs_idem
        UNIQUE (tenant_id, runbook_id, idempotency_key_sha256);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='ck_executor_runs_phase')
    ALTER TABLE executor_persistence.runs ADD CONSTRAINT ck_executor_runs_phase CHECK (
        (phase = 'DISPATCHING' AND recorded_at IS NULL AND result IS NULL AND result_sha256 IS NULL)
        OR (phase <> 'DISPATCHING' AND recorded_at IS NOT NULL AND result IS NOT NULL AND result_sha256 IS NOT NULL));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='ck_executor_runs_phase_list')
    ALTER TABLE executor_persistence.runs ADD CONSTRAINT ck_executor_runs_phase_list
        CHECK (phase IN ('DISPATCHING', 'ACCEPTED', 'COMPLETED', 'FAILED', 'UNKNOWN'));

IF OBJECT_ID(N'executor_persistence.artifacts', N'U') IS NULL
    CREATE TABLE executor_persistence.artifacts (
        tenant_id uniqueidentifier NOT NULL,
        correlation_id uniqueidentifier NOT NULL,
        name nvarchar(512) NOT NULL CHECK (len(name) BETWEEN 1 AND 512),
        content_sha256 varchar(64) NOT NULL,
        content varbinary(max) NOT NULL,
        recorded_at datetime2 NOT NULL DEFAULT sysutcdatetime(),
        CONSTRAINT pk_executor_artifacts PRIMARY KEY (tenant_id, correlation_id, name),
        CONSTRAINT fk_executor_artifacts_run FOREIGN KEY (tenant_id, correlation_id)
            REFERENCES executor_persistence.runs (tenant_id, correlation_id)
    );

IF OBJECT_ID(N'executor_persistence.operation_claims', N'U') IS NULL
    CREATE TABLE executor_persistence.operation_claims (
        tenant_id uniqueidentifier NOT NULL,
        correlation_id uniqueidentifier NOT NULL,
        runbook_id nvarchar(200) NOT NULL,
        reference_sha256 varchar(64) NOT NULL,
        idempotency_id uniqueidentifier NOT NULL,
        payload_sha256 varchar(64) NOT NULL,
        binding_sha256 varchar(64) NOT NULL,
        recorded_at datetime2 NOT NULL DEFAULT sysutcdatetime(),
        CONSTRAINT pk_executor_operation_claims PRIMARY KEY (tenant_id, runbook_id, reference_sha256),
        CONSTRAINT fk_executor_operation_claims_run FOREIGN KEY (tenant_id, correlation_id)
            REFERENCES executor_persistence.runs (tenant_id, correlation_id)
    );

-- operation_claims PK covers runbook_id + reference_sha256, so it must be
-- dropped before those columns can be narrowed, then re-added.
IF EXISTS (SELECT 1 FROM sys.key_constraints WHERE name='PK_operation_claims'
           AND parent_object_id = OBJECT_ID(N'executor_persistence.operation_claims'))
    ALTER TABLE executor_persistence.operation_claims DROP CONSTRAINT PK_operation_claims;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='operation_claims' AND c.name='runbook_id' AND c.max_length=-1)
    ALTER TABLE executor_persistence.operation_claims ALTER COLUMN runbook_id nvarchar(200) NOT NULL;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='operation_claims' AND c.name='reference_sha256' AND (c.max_length=-1 OR c.max_length>64))
    ALTER TABLE executor_persistence.operation_claims ALTER COLUMN reference_sha256 varchar(64) NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.key_constraints WHERE name='pk_executor_operation_claims'
               AND parent_object_id = OBJECT_ID(N'executor_persistence.operation_claims'))
    ALTER TABLE executor_persistence.operation_claims ADD CONSTRAINT pk_executor_operation_claims
        PRIMARY KEY (tenant_id, runbook_id, reference_sha256);
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='operation_claims' AND c.name='payload_sha256' AND c.max_length=-1)
    ALTER TABLE executor_persistence.operation_claims ALTER COLUMN payload_sha256 varchar(64) NOT NULL;
IF EXISTS (SELECT 1 FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id
           JOIN sys.schemas s ON s.schema_id=t.schema_id
           WHERE s.name='executor_persistence' AND t.name='operation_claims' AND c.name='binding_sha256' AND c.max_length=-1)
    ALTER TABLE executor_persistence.operation_claims ALTER COLUMN binding_sha256 varchar(64) NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='uq_executor_operation_claims_idem'
               AND object_id = OBJECT_ID(N'executor_persistence.operation_claims'))
    ALTER TABLE executor_persistence.operation_claims ADD CONSTRAINT uq_executor_operation_claims_idem
        UNIQUE (tenant_id, runbook_id, idempotency_id);

IF OBJECT_ID(N'executor_persistence.evidence_exports', N'U') IS NULL
    CREATE TABLE executor_persistence.evidence_exports (
        tenant_id uniqueidentifier NOT NULL,
        bundle_sha256 varchar(64) NOT NULL CHECK (len(bundle_sha256) = 64 AND bundle_sha256 NOT LIKE '%[^0-9a-f]%'),
        deployment_uid uniqueidentifier NOT NULL,
        export_correlation_id uniqueidentifier NOT NULL,
        exported_at datetime2 NOT NULL,
        raw_bundle varbinary(max) NOT NULL CHECK (datalength(raw_bundle) <= 402653184),
        imported_at datetime2 NOT NULL DEFAULT sysutcdatetime(),
        CONSTRAINT pk_executor_evidence_exports PRIMARY KEY (tenant_id, bundle_sha256)
    );
IF OBJECT_ID(N'executor_persistence.historical_evidence', N'U') IS NULL
    CREATE TABLE executor_persistence.historical_evidence (
        tenant_id uniqueidentifier NOT NULL,
        bundle_sha256 varchar(64) NOT NULL,
        deployment_uid uniqueidentifier NOT NULL,
        pod_uid uniqueidentifier NOT NULL,
        source_path nvarchar(400) NOT NULL,
        content_sha256 varchar(64) NOT NULL CHECK (len(content_sha256) = 64 AND content_sha256 NOT LIKE '%[^0-9a-f]%'),
        content varbinary(max) NOT NULL CHECK (datalength(content) <= 67108864),
        CONSTRAINT pk_executor_historical_evidence PRIMARY KEY (tenant_id, bundle_sha256, pod_uid, source_path),
        CONSTRAINT fk_executor_historical_evidence_export FOREIGN KEY (tenant_id, bundle_sha256)
            REFERENCES executor_persistence.evidence_exports (tenant_id, bundle_sha256)
    );
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='historical_evidence_source_lookup'
               AND object_id = OBJECT_ID(N'executor_persistence.historical_evidence'))
    CREATE INDEX historical_evidence_source_lookup
        ON executor_persistence.historical_evidence (tenant_id, deployment_uid, source_path);
COMMIT TRANSACTION;
