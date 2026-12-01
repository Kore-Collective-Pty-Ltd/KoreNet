SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'pcf') IS NULL EXEC(N'CREATE SCHEMA pcf');
IF OBJECT_ID(N'pcf.StateRecords', N'U') IS NULL
CREATE TABLE pcf.StateRecords (
    TenantId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    Domain varchar(32) NOT NULL CHECK (Domain IN ('TRANSACTION_TWIN','CASE_STATE')),
    RecordId nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    Version bigint NOT NULL CHECK (Version > 0),
    Payload nvarchar(max) NOT NULL CHECK (ISJSON(Payload)=1),
    PRIMARY KEY (TenantId,Domain,RecordId)
);
IF OBJECT_ID(N'pcf.StateHistory', N'U') IS NULL
CREATE TABLE pcf.StateHistory (
    TenantId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    Domain varchar(32) NOT NULL,
    RecordId nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    Version bigint NOT NULL,
    OperationId varchar(128) NOT NULL,
    CorrelationId nvarchar(256) NOT NULL,
    PayloadHash char(64) NOT NULL,
    Payload nvarchar(max) NOT NULL CHECK (ISJSON(Payload)=1),
    RecordedAt datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    PRIMARY KEY (TenantId,Domain,RecordId,Version),
    UNIQUE (TenantId,Domain,OperationId)
);
COMMIT TRANSACTION;