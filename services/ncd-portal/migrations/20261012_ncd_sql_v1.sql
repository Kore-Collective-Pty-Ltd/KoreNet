SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'ncd') IS NULL EXEC(N'CREATE SCHEMA ncd');
IF OBJECT_ID(N'ncd.Documents',N'U') IS NULL
CREATE TABLE ncd.Documents (
    TenantId uniqueidentifier NOT NULL,
    Collection varchar(32) NOT NULL,
    RecordId nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    Payload nvarchar(max) NOT NULL CHECK(ISJSON(Payload)=1),
    Version bigint NOT NULL CHECK(Version>0),
    Position int NOT NULL DEFAULT 0,
    PRIMARY KEY(TenantId,Collection,RecordId)
);
IF OBJECT_ID(N'ncd.Identifiers',N'U') IS NULL
CREATE TABLE ncd.Identifiers (
    TenantId uniqueidentifier NOT NULL,
    Kind varchar(32) NOT NULL,
    Value nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    RecordId nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    PRIMARY KEY(TenantId,Kind,Value)
);
IF OBJECT_ID(N'ncd.Revisions',N'U') IS NULL
CREATE TABLE ncd.Revisions (
    TenantId uniqueidentifier NOT NULL,
    Collection varchar(32) NOT NULL,
    RecordId nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    RevisionId varchar(128) NOT NULL,
    Version bigint NOT NULL,
    Operation varchar(32) NOT NULL,
    Actor nvarchar(256) NOT NULL,
    PreviousPayload nvarchar(max),
    Payload nvarchar(max) NOT NULL CHECK(ISJSON(Payload)=1),
    CorrelationId nvarchar(256) NOT NULL,
    RecordedAt datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    PRIMARY KEY(TenantId,Collection,RecordId,Version),
    UNIQUE(TenantId,RevisionId)
);
IF OBJECT_ID(N'ncd.EventOutbox',N'U') IS NULL
CREATE TABLE ncd.EventOutbox (
    message_id uniqueidentifier NOT NULL PRIMARY KEY,
    tenant_id uniqueidentifier NOT NULL,
    payload nvarchar(max) NOT NULL CHECK(ISJSON(payload)=1),
    status varchar(16) NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','LEASED','DISPATCHED','DEAD')),
    attempts int NOT NULL DEFAULT 0,
    available_at datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    lease_until datetimeoffset(7), lease_token uniqueidentifier,
    last_error_type varchar(128),
    created_at datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    dispatched_at datetimeoffset(7)
);
IF OBJECT_ID(N'ncd.EventInbox',N'U') IS NULL
CREATE TABLE ncd.EventInbox (
    tenant_id uniqueidentifier NOT NULL, consumer_id varchar(128) NOT NULL,
    message_id uniqueidentifier NOT NULL, payload_sha256 char(64) NOT NULL,
    received_at datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    PRIMARY KEY(tenant_id,consumer_id,message_id)
);
COMMIT TRANSACTION;