-- Block07 extinguishment ledger schema (SQL Server). Generated from Block07DbContext via
-- `dotnet ef dbcontext script`; EnsureCreated is a no-op on a non-empty shared database.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'block07') IS NULL EXEC(N'CREATE SCHEMA [block07];');
IF OBJECT_ID(N'block07.extinguishments', N'U') IS NULL
BEGIN
    EXEC(N'CREATE TABLE [block07].[extinguishments] (
        [RecordId] nvarchar(450) NOT NULL,
        [RequestId] nvarchar(max) NOT NULL,
        [ObligationId] nvarchar(450) NOT NULL,
        [ObligationHolder] nvarchar(max) NOT NULL,
        [ObligationDebtor] nvarchar(max) NOT NULL,
        [ExtinguishedAmount] decimal(38,18) NOT NULL,
        [Currency] nvarchar(max) NOT NULL,
        [ExtinguishmentMethod] nvarchar(max) NOT NULL,
        [SettlementProofRef] nvarchar(max) NULL,
        [TreatyRef] nvarchar(max) NULL,
        [AuditHash] nvarchar(450) NOT NULL,
        [CorrelationId] nvarchar(max) NOT NULL,
        [ExtinguishedAt] datetimeoffset NOT NULL,
        [SqlRef] nvarchar(max) NOT NULL,
        CONSTRAINT [PK_extinguishments] PRIMARY KEY ([RecordId])
    );
    CREATE INDEX [IX_extinguishments_AuditHash] ON [block07].[extinguishments] ([AuditHash]);
    CREATE INDEX [IX_extinguishments_ExtinguishedAt] ON [block07].[extinguishments] ([ExtinguishedAt]);
    CREATE INDEX [IX_extinguishments_ObligationId] ON [block07].[extinguishments] ([ObligationId]);');
END;
COMMIT TRANSACTION;
