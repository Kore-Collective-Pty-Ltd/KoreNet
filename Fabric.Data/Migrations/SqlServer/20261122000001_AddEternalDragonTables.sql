-- Proposed fix for EternalDragon.Module SqlException Error 208.
-- DO NOT run against production without owner approval (gated DB change).
--
-- Root cause: the EternalDragon fold-in entities (ChronicleEntry, DoctrineDocument,
-- ContinuityCustodian) are mapped on FabricDbContext to unqualified table names
-- [Chronicles] / [Doctrines] / [Custodians] (live pod logs show `FROM [Chronicles]`,
-- `Invalid object name 'Chronicles'`). The schema was never created in the database
-- behind secret `eternal-dragon-db` (key ETERNAL_DRAGON_DB_CONNECTION_STRING, consumed
-- as KORENET_SQL_CONNECTION_STRING). The EF migration
-- 20261031001258_ModuleFoldInWave1.cs that contains this DDL is NOT compiled into any
-- assembly (Fabric.Data.csproj sets EnableDefaultCompileItems=false and does not include
-- Migrations/**), so Database.MigrateAsync() can never apply it.
--
-- This script is idempotent and targets the schema the currently deployed image
-- queries (unqualified -> dbo). If/when the image is rebuilt with
-- model.HasDefaultSchema("fabric") (commit 642df05d34, 2026-11-07), these tables must
-- exist under [fabric] instead — reconcile before redeploying.

SET NOCOUNT ON;
GO

IF OBJECT_ID(N'dbo.Chronicles', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Chronicles (
        EntryId               uniqueidentifier   NOT NULL,
        CorrelationId         uniqueidentifier   NOT NULL,
        EntryType             nvarchar(64)       NOT NULL,
        [Source]              nvarchar(128)      NOT NULL,
        PayloadJson           nvarchar(max)      NOT NULL,
        HmacSha256Signature   nvarchar(512)      NOT NULL,
        CustodianSignature    nvarchar(1024)     NOT NULL,
        CustodianId           nvarchar(64)       NOT NULL,
        RecordedAt            datetimeoffset     NOT NULL,
        SupersededBy          uniqueidentifier   NULL,
        SupersessionReason    nvarchar(512)      NULL,
        SupersededAt          datetimeoffset     NULL,
        IsActive              AS CASE WHEN [SupersededBy] IS NULL THEN CONVERT(bit,1) ELSE CONVERT(bit,0) END PERSISTED
    );
    ALTER TABLE dbo.Chronicles
        ADD CONSTRAINT PK_Chronicles PRIMARY KEY (EntryId);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Chronicles_CorrelationId' AND object_id = OBJECT_ID('dbo.Chronicles'))
    CREATE INDEX IX_Chronicles_CorrelationId ON dbo.Chronicles (CorrelationId);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Chronicles_EntryType' AND object_id = OBJECT_ID('dbo.Chronicles'))
    CREATE INDEX IX_Chronicles_EntryType ON dbo.Chronicles (EntryType);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Chronicles_RecordedAt' AND object_id = OBJECT_ID('dbo.Chronicles'))
    CREATE INDEX IX_Chronicles_RecordedAt ON dbo.Chronicles (RecordedAt);
GO

IF OBJECT_ID(N'dbo.Doctrines', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Doctrines (
        DoctrineId               uniqueidentifier   NOT NULL,
        DoctrineKey              nvarchar(128)      NOT NULL,
        [Version]                int                NOT NULL,
        Title                    nvarchar(256)      NOT NULL,
        [Scope]                  nvarchar(64)       NOT NULL,
        CanonicalJson            nvarchar(max)      NOT NULL,
        Sha256Hash               nvarchar(1024)     NOT NULL,
        RsaPssCustodianSignature nvarchar(2048)     NOT NULL,
        SigningCustodianId       nvarchar(64)       NOT NULL,
        RatifiedAt               datetimeoffset     NOT NULL,
        ExpiresAt                datetimeoffset     NULL,
        PreviousVersionId        uniqueidentifier   NULL,
        [Status]                 nvarchar(32)       NOT NULL
    );
    ALTER TABLE dbo.Doctrines
        ADD CONSTRAINT PK_Doctrines PRIMARY KEY (DoctrineId);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Doctrines_DoctrineKey_Version' AND object_id = OBJECT_ID('dbo.Doctrines'))
    CREATE UNIQUE INDEX IX_Doctrines_DoctrineKey_Version ON dbo.Doctrines (DoctrineKey, [Version]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Doctrines_Status' AND object_id = OBJECT_ID('dbo.Doctrines'))
    CREATE INDEX IX_Doctrines_Status ON dbo.Doctrines ([Status]);
GO

IF OBJECT_ID(N'dbo.Custodians', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Custodians (
        CustodianId             uniqueidentifier   NOT NULL,
        [Name]                  nvarchar(256)      NOT NULL,
        [Role]                  nvarchar(64)       NOT NULL,
        Jurisdiction            nvarchar(128)      NOT NULL,
        PublicKeyPem            nvarchar(max)      NOT NULL,
        CertificateThumbprint   nvarchar(512)      NOT NULL,
        RegisteredAt            datetimeoffset     NOT NULL,
        RevokedAt               datetimeoffset     NULL,
        RevocationReason        nvarchar(512)      NULL
    );
    ALTER TABLE dbo.Custodians
        ADD CONSTRAINT PK_Custodians PRIMARY KEY (CustodianId);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Custodians_Role' AND object_id = OBJECT_ID('dbo.Custodians'))
    CREATE INDEX IX_Custodians_Role ON dbo.Custodians ([Role]);
GO
