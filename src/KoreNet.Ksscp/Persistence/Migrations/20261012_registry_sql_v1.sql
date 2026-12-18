SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'ksscp') IS NULL EXEC(N'CREATE SCHEMA ksscp');
IF OBJECT_ID(N'ksscp.Registry',N'U') IS NULL
CREATE TABLE ksscp.Registry (
    tenant_id uniqueidentifier NOT NULL,
    registry varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    payload nvarchar(max) NOT NULL CHECK(ISJSON(payload)=1),
    version bigint NOT NULL CHECK(version>0),
    PRIMARY KEY(tenant_id,registry,id)
);
IF OBJECT_ID(N'ksscp.RegistryHistory',N'U') IS NULL
CREATE TABLE ksscp.RegistryHistory (
    tenant_id uniqueidentifier NOT NULL,
    registry varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
    version bigint NOT NULL,
    operation_id varchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    correlation_id nvarchar(256) NOT NULL,
    payload_hash char(64) NOT NULL,
    payload nvarchar(max) NOT NULL CHECK(ISJSON(payload)=1),
    recorded_at datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    PRIMARY KEY(tenant_id,registry,id,version),
    UNIQUE(tenant_id,registry,operation_id)
);
COMMIT TRANSACTION;