-- EternalDragon fold-in schema ensure (dbo + fabric). Idempotent; safe to run every startup.
-- Applied to KoreNetProd on 2026-11-22; kept embedded so rebuilt images self-heal.
SET NOCOUNT ON;
GO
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
GO
SET NOCOUNT ON;
GO

IF OBJECT_ID(N'fabric.Chronicles', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.Chronicles (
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
    ALTER TABLE fabric.Chronicles
        ADD CONSTRAINT PK_Chronicles PRIMARY KEY (EntryId);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Chronicles_CorrelationId' AND object_id = OBJECT_ID('fabric.Chronicles'))
    CREATE INDEX IX_Chronicles_CorrelationId ON fabric.Chronicles (CorrelationId);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Chronicles_EntryType' AND object_id = OBJECT_ID('fabric.Chronicles'))
    CREATE INDEX IX_Chronicles_EntryType ON fabric.Chronicles (EntryType);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Chronicles_RecordedAt' AND object_id = OBJECT_ID('fabric.Chronicles'))
    CREATE INDEX IX_Chronicles_RecordedAt ON fabric.Chronicles (RecordedAt);
GO

IF OBJECT_ID(N'fabric.Doctrines', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.Doctrines (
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
    ALTER TABLE fabric.Doctrines
        ADD CONSTRAINT PK_Doctrines PRIMARY KEY (DoctrineId);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Doctrines_DoctrineKey_Version' AND object_id = OBJECT_ID('fabric.Doctrines'))
    CREATE UNIQUE INDEX IX_Doctrines_DoctrineKey_Version ON fabric.Doctrines (DoctrineKey, [Version]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Doctrines_Status' AND object_id = OBJECT_ID('fabric.Doctrines'))
    CREATE INDEX IX_Doctrines_Status ON fabric.Doctrines ([Status]);
GO

IF OBJECT_ID(N'fabric.Custodians', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.Custodians (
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
    ALTER TABLE fabric.Custodians
        ADD CONSTRAINT PK_Custodians PRIMARY KEY (CustodianId);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Custodians_Role' AND object_id = OBJECT_ID('fabric.Custodians'))
    CREATE INDEX IX_Custodians_Role ON fabric.Custodians ([Role]);
GO
