SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF SCHEMA_ID(N'crm') IS NULL EXEC(N'CREATE SCHEMA crm');
IF OBJECT_ID(N'crm.auth_ephemera', N'U') IS NULL
BEGIN
    CREATE TABLE crm.auth_ephemera (
        scope_sha256 char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        kind varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        key_sha256 char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        payload_json nvarchar(max) NOT NULL,
        expires_at datetime2(7) NOT NULL,
        created_at datetime2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_crm_auth_ephemera PRIMARY KEY (scope_sha256, kind, key_sha256),
        CONSTRAINT CK_crm_auth_ephemera_kind CHECK (kind IN ('oauth-flow', 'login-ticket')),
        CONSTRAINT CK_crm_auth_ephemera_payload CHECK (ISJSON(payload_json) = 1 AND DATALENGTH(payload_json) <= 131072)
    );
    CREATE INDEX IX_crm_auth_ephemera_expiry ON crm.auth_ephemera (scope_sha256, expires_at);
END;

COMMIT TRANSACTION;