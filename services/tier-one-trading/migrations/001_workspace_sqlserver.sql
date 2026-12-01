SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF SCHEMA_ID(N'tier_one') IS NULL
    EXEC(N'CREATE SCHEMA tier_one');

IF OBJECT_ID(N'tier_one.workspace_records', N'U') IS NULL
BEGIN
    CREATE TABLE tier_one.workspace_records (
        tenant_id uniqueidentifier NOT NULL,
        record_id uniqueidentifier NOT NULL,
        resource_type nvarchar(40) COLLATE Latin1_General_100_BIN2 NOT NULL,
        title nvarchar(400) NOT NULL,
        status nvarchar(30) COLLATE Latin1_General_100_BIN2 NOT NULL,
        data nvarchar(max) NOT NULL,
        version int NOT NULL,
        created_by nvarchar(max) NOT NULL,
        updated_by nvarchar(max) NOT NULL,
        created_at datetimeoffset(7) NOT NULL,
        updated_at datetimeoffset(7) NOT NULL,
        deleted_at datetimeoffset(7) NULL,
        CONSTRAINT PK_tier_one_workspace_records PRIMARY KEY (tenant_id, record_id),
        CONSTRAINT CK_tier_one_workspace_records_json CHECK (ISJSON(data) = 1),
        CONSTRAINT CK_tier_one_workspace_records_version CHECK (version > 0),
        CONSTRAINT CK_tier_one_workspace_records_status CHECK (
            status IN (N'DRAFT', N'ACTIVE', N'VALIDATED', N'REVIEW_REQUIRED', N'ARCHIVED', N'CANCELLED'))
    );
END;

IF OBJECT_ID(N'tier_one.workspace_events', N'U') IS NULL
BEGIN
    CREATE TABLE tier_one.workspace_events (
        tenant_id uniqueidentifier NOT NULL,
        event_id uniqueidentifier NOT NULL,
        record_id uniqueidentifier NOT NULL,
        version int NOT NULL,
        event_type nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL,
        correlation_id uniqueidentifier NOT NULL,
        causation_id uniqueidentifier NOT NULL,
        actor nvarchar(max) NOT NULL,
        idempotency_key nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL,
        occurred_at datetimeoffset(7) NOT NULL,
        payload nvarchar(max) NOT NULL,
        CONSTRAINT PK_tier_one_workspace_events PRIMARY KEY (tenant_id, event_id),
        CONSTRAINT UQ_tier_one_workspace_event_version UNIQUE (tenant_id, record_id, version),
        CONSTRAINT UQ_tier_one_workspace_event_key UNIQUE (tenant_id, idempotency_key),
        CONSTRAINT FK_tier_one_workspace_event_record FOREIGN KEY (tenant_id, record_id)
            REFERENCES tier_one.workspace_records (tenant_id, record_id),
        CONSTRAINT CK_tier_one_workspace_events_json CHECK (ISJSON(payload) = 1),
        CONSTRAINT CK_tier_one_workspace_events_version CHECK (version > 0)
    );
END;

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE object_id = OBJECT_ID(N'tier_one.workspace_records')
                 AND name = N'IX_tier_one_workspace_records_active')
    CREATE INDEX IX_tier_one_workspace_records_active
        ON tier_one.workspace_records (tenant_id, resource_type, updated_at DESC, record_id)
        WHERE deleted_at IS NULL;

COMMIT TRANSACTION;