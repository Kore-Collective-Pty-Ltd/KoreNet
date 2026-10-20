-- Migration: AddRecognitionStores
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.Recognition â€” shared recognition
--   epoch, vaultâ†’GL ledger mappings, generated ops posting instructions and
--   MT-equivalent narratives. Replaces process-local mapping state in
--   LedgerMappingEngine and captures generated artifacts that were previously
--   returned without retention.
-- Required by: EfLedgerMappingEngine, EfOpsPostingInstructionGenerator,
--   EfMtEquivalentNarrativeGenerator

IF OBJECT_ID(N'dbo.RecognitionEpochs', N'U') IS NULL
CREATE TABLE [dbo].[RecognitionEpochs] (
    [EpochKey] nvarchar(32) NOT NULL,
    [EpochId] nvarchar(64) NOT NULL,
    [GenesisHash] nvarchar(128) NOT NULL,
    [EpochTimestampUtc] datetimeoffset(7) NOT NULL,
    [EpochSequence] integer NOT NULL DEFAULT 0,
    [EpochState] nvarchar(32) NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT [PK_RecognitionEpochs] PRIMARY KEY ([EpochKey])
);

IF OBJECT_ID(N'dbo.RecognitionLedgerMappings', N'U') IS NULL
CREATE TABLE [dbo].[RecognitionLedgerMappings] (
    [MappingId] nvarchar(64) NOT NULL,
    [EpochId] nvarchar(64) NOT NULL,
    [GenesisHash] nvarchar(128) NOT NULL,
    [VaultId] nvarchar(128) NOT NULL,
    [VaultName] nvarchar(256) NOT NULL DEFAULT '',
    [VaultType] nvarchar(64) NOT NULL DEFAULT '',
    [BankAccountId] nvarchar(128) NOT NULL DEFAULT '',
    [BankAccountNumber] nvarchar(64) NOT NULL DEFAULT '',
    [BankAccountName] nvarchar(256) NOT NULL DEFAULT '',
    [BankCode] nvarchar(32) NOT NULL DEFAULT '',
    [BankBic] nvarchar(16) NOT NULL DEFAULT '',
    [BankCountry] nvarchar(8) NOT NULL DEFAULT '',
    [GeneralLedgerCode] nvarchar(32) NOT NULL DEFAULT '',
    [GeneralLedgerName] nvarchar(256) NOT NULL DEFAULT '',
    [GeneralLedgerCategory] nvarchar(32) NOT NULL DEFAULT '',
    [Currency] nvarchar(8) NOT NULL DEFAULT '',
    [MappingStatus] nvarchar(16) NOT NULL DEFAULT 'ACTIVE',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [LastSyncAtUtc] datetimeoffset(7),
    [SyncStatus] nvarchar(16) NOT NULL DEFAULT 'PENDING',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_RecognitionLedgerMappings] PRIMARY KEY ([MappingId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionLedgerMappings_VaultId' AND object_id = OBJECT_ID(N'dbo.RecognitionLedgerMappings'))
CREATE INDEX [IX_RecognitionLedgerMappings_VaultId] ON [dbo].[RecognitionLedgerMappings] ([VaultId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionLedgerMappings_BankAccountId' AND object_id = OBJECT_ID(N'dbo.RecognitionLedgerMappings'))
CREATE INDEX [IX_RecognitionLedgerMappings_BankAccountId] ON [dbo].[RecognitionLedgerMappings] ([BankAccountId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionLedgerMappings_GeneralLedgerCode' AND object_id = OBJECT_ID(N'dbo.RecognitionLedgerMappings'))
CREATE INDEX [IX_RecognitionLedgerMappings_GeneralLedgerCode] ON [dbo].[RecognitionLedgerMappings] ([GeneralLedgerCode]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionLedgerMappings_MappingStatus' AND object_id = OBJECT_ID(N'dbo.RecognitionLedgerMappings'))
CREATE INDEX [IX_RecognitionLedgerMappings_MappingStatus] ON [dbo].[RecognitionLedgerMappings] ([MappingStatus]);

IF OBJECT_ID(N'dbo.RecognitionOpsInstructions', N'U') IS NULL
CREATE TABLE [dbo].[RecognitionOpsInstructions] (
    [InstructionId] nvarchar(80) NOT NULL,
    [EpochId] nvarchar(64) NOT NULL,
    [GenesisHash] nvarchar(128) NOT NULL,
    [OperationType] nvarchar(64) NOT NULL DEFAULT '',
    [SourceLedger] nvarchar(64) NOT NULL DEFAULT '',
    [TargetLedger] nvarchar(64) NOT NULL DEFAULT '',
    [SourceAccount] nvarchar(128) NOT NULL DEFAULT '',
    [TargetAccount] nvarchar(128) NOT NULL DEFAULT '',
    [Amount] decimal(18,8) NOT NULL DEFAULT 0,
    [CurrencyCode] nvarchar(8) NOT NULL DEFAULT '',
    [ValueDate] nvarchar(16) NOT NULL DEFAULT '',
    [ExecutionPath] nvarchar(64) NOT NULL DEFAULT '',
    [ExecutionFlag] nvarchar(64) NOT NULL DEFAULT '',
    [Priority] nvarchar(16) NOT NULL DEFAULT 'NORMAL',
    [Status] nvarchar(16) NOT NULL DEFAULT 'PENDING',
    [ReferenceLine] nvarchar(256) NOT NULL DEFAULT '',
    [NarrativeLine1] nvarchar(max) NOT NULL DEFAULT '',
    [NarrativeLine2] nvarchar(max) NOT NULL DEFAULT '',
    [NarrativeLine3] nvarchar(max) NOT NULL DEFAULT '',
    [NarrativeLine4] nvarchar(max) NOT NULL DEFAULT '',
    [TechnicianNotes] nvarchar(max) NOT NULL DEFAULT '',
    [RequiredApprovalsJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [CompletedApprovalsJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [ExecutedAtUtc] datetimeoffset(7),
    [ExecutedBy] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_RecognitionOpsInstructions] PRIMARY KEY ([InstructionId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionOpsInstructions_Status' AND object_id = OBJECT_ID(N'dbo.RecognitionOpsInstructions'))
CREATE INDEX [IX_RecognitionOpsInstructions_Status] ON [dbo].[RecognitionOpsInstructions] ([Status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionOpsInstructions_EpochId' AND object_id = OBJECT_ID(N'dbo.RecognitionOpsInstructions'))
CREATE INDEX [IX_RecognitionOpsInstructions_EpochId] ON [dbo].[RecognitionOpsInstructions] ([EpochId]);

IF OBJECT_ID(N'dbo.RecognitionMtNarratives', N'U') IS NULL
CREATE TABLE [dbo].[RecognitionMtNarratives] (
    [NarrativeId] nvarchar(80) NOT NULL,
    [EpochId] nvarchar(64) NOT NULL,
    [GenesisHash] nvarchar(128) NOT NULL,
    [MessageType] nvarchar(16) NOT NULL DEFAULT '',
    [TransactionReference] nvarchar(64) NOT NULL DEFAULT '',
    [RelatedReference] nvarchar(64) NOT NULL DEFAULT '',
    [SenderIdentifier] nvarchar(64) NOT NULL DEFAULT '',
    [ReceiverIdentifier] nvarchar(64) NOT NULL DEFAULT '',
    [ValueDate] nvarchar(16) NOT NULL DEFAULT '',
    [CurrencyCode] nvarchar(8) NOT NULL DEFAULT '',
    [Amount] decimal(18,8) NOT NULL DEFAULT 0,
    [OrderingParty] nvarchar(max) NOT NULL DEFAULT '',
    [OrderingPartyAccount] nvarchar(64) NOT NULL DEFAULT '',
    [BeneficiaryParty] nvarchar(max) NOT NULL DEFAULT '',
    [BeneficiaryAccount] nvarchar(64) NOT NULL DEFAULT '',
    [IntermediaryIdentifier] nvarchar(64) NOT NULL DEFAULT '',
    [AccountWithInstitution] nvarchar(128) NOT NULL DEFAULT '',
    [NarrativeLinesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [ChargeIndicator] nvarchar(16) NOT NULL DEFAULT '',
    [SenderToReceiverInfo] nvarchar(max) NOT NULL DEFAULT '',
    [RegulatoryReporting] nvarchar(max) NOT NULL DEFAULT '',
    [MessageContent] nvarchar(max) NOT NULL DEFAULT '',
    [GeneratedAtUtc] datetimeoffset(7) NOT NULL,
    [FieldsJson] nvarchar(max) NOT NULL DEFAULT '{}',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_RecognitionMtNarratives] PRIMARY KEY ([NarrativeId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionMtNarratives_TransactionReference' AND object_id = OBJECT_ID(N'dbo.RecognitionMtNarratives'))
CREATE INDEX [IX_RecognitionMtNarratives_TransactionReference] ON [dbo].[RecognitionMtNarratives] ([TransactionReference]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_RecognitionMtNarratives_MessageType' AND object_id = OBJECT_ID(N'dbo.RecognitionMtNarratives'))
CREATE INDEX [IX_RecognitionMtNarratives_MessageType] ON [dbo].[RecognitionMtNarratives] ([MessageType]);
