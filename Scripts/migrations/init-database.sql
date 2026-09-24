-- KoreNet Ledger Database Initialization Script
-- This script creates the core tables with append-only enforcement for GenesisAnchors and ForensicEvents
-- Run this script against the target SQL Server database before deploying services

-- Create schema if not exists
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'ledger')
BEGIN
    EXEC('CREATE SCHEMA ledger')
END
GO

-- GenesisAnchors table - APPEND-ONLY, IMMUTABLE
-- No UPDATE or DELETE operations permitted
CREATE TABLE IF NOT EXISTS ledger.GenesisAnchors (
    Id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
    EpochId NVARCHAR(100) NOT NULL,
    GenesisHash NVARCHAR(128) NOT NULL,
    BankProfile NVARCHAR(50) NOT NULL,
    VaultId NVARCHAR(100) NULL,
    KoreId NVARCHAR(100) NULL,
    AnchorData NVARCHAR(MAX) NOT NULL,
    CreatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    CorrelationId NVARCHAR(100) NULL,
    CONSTRAINT UQ_GenesisAnchors_EpochId UNIQUE (EpochId)
);
GO

-- Create index on GenesisAnchors
CREATE INDEX IX_GenesisAnchors_BankProfile ON ledger.GenesisAnchors(BankProfile);
CREATE INDEX IX_GenesisAnchors_CreatedAtUtc ON ledger.GenesisAnchors(CreatedAtUtc);
GO

-- ForensicEvents table - APPEND-ONLY, IMMUTABLE
-- No UPDATE or DELETE operations permitted
CREATE TABLE IF NOT EXISTS ledger.ForensicEvents (
    Id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
    ForensicEventId NVARCHAR(100) NOT NULL,
    EventType NVARCHAR(50) NOT NULL,
    RelatedAlertId NVARCHAR(100) NULL,
    TransactionReference NVARCHAR(100) NULL,
    UETR NVARCHAR(50) NULL,
    InvestigationId NVARCHAR(100) NULL,
    EvidenceBundleId NVARCHAR(100) NULL,
    EvidenceBundlePath NVARCHAR(500) NULL,
    EvidenceBundleHash NVARCHAR(128) NULL,
    EventData NVARCHAR(MAX) NOT NULL,
    EpochId NVARCHAR(100) NULL,
    GenesisHash NVARCHAR(128) NULL,
    BankProfile NVARCHAR(50) NULL,
    CorrelationId NVARCHAR(100) NULL,
    CreatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    TamperProofHash NVARCHAR(128) NULL,
    BlockchainAnchorHash NVARCHAR(128) NULL,
    CONSTRAINT UQ_ForensicEvents_ForensicEventId UNIQUE (ForensicEventId)
);
GO

-- Create indexes on ForensicEvents
CREATE INDEX IX_ForensicEvents_RelatedAlertId ON ledger.ForensicEvents(RelatedAlertId);
CREATE INDEX IX_ForensicEvents_InvestigationId ON ledger.ForensicEvents(InvestigationId);
CREATE INDEX IX_ForensicEvents_CreatedAtUtc ON ledger.ForensicEvents(CreatedAtUtc);
CREATE INDEX IX_ForensicEvents_BankProfile ON ledger.ForensicEvents(BankProfile);
GO

-- LedgerAccounts table
CREATE TABLE IF NOT EXISTS ledger.LedgerAccounts (
    Id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
    AccountId NVARCHAR(100) NOT NULL,
    AccountName NVARCHAR(200) NOT NULL,
    AccountType NVARCHAR(50) NOT NULL,
    Currency NVARCHAR(10) NOT NULL,
    BankProfile NVARCHAR(50) NOT NULL,
    VaultId NVARCHAR(100) NULL,
    GLCode NVARCHAR(50) NULL,
    Status NVARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    CreatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_LedgerAccounts_AccountId UNIQUE (AccountId)
);
GO

-- LedgerEntries table
CREATE TABLE IF NOT EXISTS ledger.LedgerEntries (
    Id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
    EntryId NVARCHAR(100) NOT NULL,
    AccountId NVARCHAR(100) NOT NULL,
    TransactionReference NVARCHAR(100) NULL,
    UETR NVARCHAR(50) NULL,
    Amount DECIMAL(28, 8) NOT NULL,
    Currency NVARCHAR(10) NOT NULL,
    DebitCredit NVARCHAR(10) NOT NULL,
    BalanceAfter DECIMAL(28, 8) NULL,
    ValueDate DATE NOT NULL,
    PostingDate DATE NOT NULL,
    Narrative NVARCHAR(500) NULL,
    GLCode NVARCHAR(50) NULL,
    CounterpartyAccountId NVARCHAR(100) NULL,
    Status NVARCHAR(20) NOT NULL DEFAULT 'POSTED',
    EpochId NVARCHAR(100) NULL,
    GenesisHash NVARCHAR(128) NULL,
    BankProfile NVARCHAR(50) NULL,
    CorrelationId NVARCHAR(100) NULL,
    CreatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_LedgerEntries_EntryId UNIQUE (EntryId),
    CONSTRAINT FK_LedgerEntries_Account FOREIGN KEY (AccountId) REFERENCES ledger.LedgerAccounts(AccountId)
);
GO

-- Create indexes on LedgerEntries
CREATE INDEX IX_LedgerEntries_AccountId ON ledger.LedgerEntries(AccountId);
CREATE INDEX IX_LedgerEntries_TransactionReference ON ledger.LedgerEntries(TransactionReference);
CREATE INDEX IX_LedgerEntries_UETR ON ledger.LedgerEntries(UETR);
CREATE INDEX IX_LedgerEntries_PostingDate ON ledger.LedgerEntries(PostingDate);
CREATE INDEX IX_LedgerEntries_BankProfile ON ledger.LedgerEntries(BankProfile);
GO

-- AccountBalances table
CREATE TABLE IF NOT EXISTS ledger.AccountBalances (
    Id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
    AccountId NVARCHAR(100) NOT NULL,
    Currency NVARCHAR(10) NOT NULL,
    AvailableBalance DECIMAL(28, 8) NOT NULL DEFAULT 0,
    PendingBalance DECIMAL(28, 8) NOT NULL DEFAULT 0,
    HoldBalance DECIMAL(28, 8) NOT NULL DEFAULT 0,
    TotalBalance DECIMAL(28, 8) NOT NULL DEFAULT 0,
    LastUpdatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_AccountBalances_AccountId UNIQUE (AccountId),
    CONSTRAINT FK_AccountBalances_Account FOREIGN KEY (AccountId) REFERENCES ledger.LedgerAccounts(AccountId)
);
GO

-- LiquidityStates table
CREATE TABLE IF NOT EXISTS ledger.LiquidityStates (
    Id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
    StateId NVARCHAR(100) NOT NULL,
    VaultId NVARCHAR(100) NOT NULL,
    Currency NVARCHAR(10) NOT NULL,
    TotalLiquidity DECIMAL(28, 8) NOT NULL DEFAULT 0,
    AvailableLiquidity DECIMAL(28, 8) NOT NULL DEFAULT 0,
    ReservedLiquidity DECIMAL(28, 8) NOT NULL DEFAULT 0,
    BankProfile NVARCHAR(50) NULL,
    LastUpdatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_LiquidityStates_StateId UNIQUE (StateId)
);
GO

-- EvidenceBundles table
CREATE TABLE IF NOT EXISTS ledger.EvidenceBundles (
    Id UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
    BundleId NVARCHAR(100) NOT NULL,
    ForensicEventId NVARCHAR(100) NULL,
    AlertId NVARCHAR(100) NULL,
    BundlePath NVARCHAR(500) NOT NULL,
    BundleHash NVARCHAR(128) NOT NULL,
    SizeBytes BIGINT NOT NULL,
    FileCount INT NOT NULL DEFAULT 0,
    BankProfile NVARCHAR(50) NULL,
    EpochId NVARCHAR(100) NULL,
    GenesisHash NVARCHAR(128) NULL,
    CreatedAtUtc DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    CONSTRAINT UQ_EvidenceBundles_BundleId UNIQUE (BundleId)
);
GO

-- =====================================================
-- APPEND-ONLY ENFORCEMENT TRIGGERS
-- These triggers prevent UPDATE and DELETE on immutable tables
-- =====================================================

-- Trigger to prevent UPDATE on GenesisAnchors
CREATE OR ALTER TRIGGER ledger.TR_GenesisAnchors_PreventUpdate
ON ledger.GenesisAnchors
INSTEAD OF UPDATE
AS
BEGIN
    RAISERROR('IMMUTABILITY VIOLATION: GenesisAnchors table is append-only. UPDATE operations are not permitted.', 16, 1);
    ROLLBACK TRANSACTION;
END;
GO

-- Trigger to prevent DELETE on GenesisAnchors
CREATE OR ALTER TRIGGER ledger.TR_GenesisAnchors_PreventDelete
ON ledger.GenesisAnchors
INSTEAD OF DELETE
AS
BEGIN
    RAISERROR('IMMUTABILITY VIOLATION: GenesisAnchors table is append-only. DELETE operations are not permitted.', 16, 1);
    ROLLBACK TRANSACTION;
END;
GO

-- Trigger to prevent UPDATE on ForensicEvents
CREATE OR ALTER TRIGGER ledger.TR_ForensicEvents_PreventUpdate
ON ledger.ForensicEvents
INSTEAD OF UPDATE
AS
BEGIN
    RAISERROR('IMMUTABILITY VIOLATION: ForensicEvents table is append-only. UPDATE operations are not permitted.', 16, 1);
    ROLLBACK TRANSACTION;
END;
GO

-- Trigger to prevent DELETE on ForensicEvents
CREATE OR ALTER TRIGGER ledger.TR_ForensicEvents_PreventDelete
ON ledger.ForensicEvents
INSTEAD OF DELETE
AS
BEGIN
    RAISERROR('IMMUTABILITY VIOLATION: ForensicEvents table is append-only. DELETE operations are not permitted.', 16, 1);
    ROLLBACK TRANSACTION;
END;
GO

-- Create EF Migrations History table
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = '__EFMigrationsHistory' AND schema_id = SCHEMA_ID('ledger'))
BEGIN
    CREATE TABLE ledger.__EFMigrationsHistory (
        MigrationId NVARCHAR(150) NOT NULL PRIMARY KEY,
        ProductVersion NVARCHAR(32) NOT NULL
    );
END
GO

PRINT 'KoreNet Ledger Database initialization complete.';
PRINT 'Append-only enforcement triggers created for GenesisAnchors and ForensicEvents tables.';
GO
