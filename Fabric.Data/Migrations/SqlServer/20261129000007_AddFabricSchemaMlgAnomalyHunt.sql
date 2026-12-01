-- Migration: AddFabricSchemaMlgAnomalyHunt
-- Created: 2026-11-29
-- Description: MLG Anomaly Hunt consolidated schema (mlg.*) -
--   generated from the EF Core SQL Server model (dotnet ef dbcontext script)
--   so column types, nullability, precision, defaults, keys and indexes match the
--   runtime mapping exactly (Mlg* entities, FabricDbContext.MlgAnomalyHunt.cs / MlgAnomalyHuntConfigurations.cs.)
--   Every statement is additive and idempotent: IF OBJECT_ID / IF NOT EXISTS
--   guards make re-application a no-op, and pre-existing tables left behind by the
--   module-private migrations are never touched. Splitter-safe for
--   Scripts/_apply_module_ddl_sqlserver.py: no interior line ends with a semicolon.

IF SCHEMA_ID(N'mlg') IS NULL
EXEC(N'CREATE SCHEMA [mlg]');


IF OBJECT_ID(N'mlg.accounts', N'U') IS NULL
CREATE TABLE [mlg].[accounts] (
    [Id] bigint NOT NULL IDENTITY,
    [AccountId] nvarchar(64) NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [EntityName] nvarchar(200) NOT NULL,
    [AccountToken] nvarchar(64) NOT NULL,
    [AccountType] nvarchar(20) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [Status] nvarchar(20) NOT NULL,
    [SwiftCode] nvarchar(11) NULL,
    [RoutingNumber] nvarchar(50) NULL,
    [IBAN] nvarchar(34) NULL,
    [AccountHolderName] nvarchar(200) NULL,
    [AttorneyName] nvarchar(200) NULL,
    [IsIOLTA] bit NOT NULL,
    [IsTrustAccount] bit NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_accounts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg.correlations', N'U') IS NULL
CREATE TABLE [mlg].[correlations] (
    [Id] bigint NOT NULL IDENTITY,
    [CorrelationId] nvarchar(64) NOT NULL,
    [SourceTransactionId] bigint NOT NULL,
    [TargetTransactionId] bigint NOT NULL,
    [CorrelationType] nvarchar(30) NOT NULL,
    [ConfidenceScore] numeric(5,4) NOT NULL,
    [MatchExplanation] nvarchar(500) NULL,
    [MatchDetailsJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_correlations] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg.detection_runs', N'U') IS NULL
CREATE TABLE [mlg].[detection_runs] (
    [Id] bigint NOT NULL IDENTITY,
    [RunId] nvarchar(64) NOT NULL,
    [DetectorType] nvarchar(20) NOT NULL,
    [BankCodeFilter] nvarchar(20) NULL,
    [WindowStart] datetime2 NOT NULL,
    [WindowEnd] datetime2 NOT NULL,
    [Status] nvarchar(20) NOT NULL,
    [TransactionsAnalyzed] int NOT NULL,
    [CasesDetected] int NOT NULL,
    [TotalCasesDetected] int NOT NULL,
    [IOLTALimboCases] int NOT NULL,
    [SilentCreditRejectCases] int NOT NULL,
    [Severity5Count] int NOT NULL,
    [Severity4Count] int NOT NULL,
    [Severity3Count] int NOT NULL,
    [StartedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [RunConfigJson] nvarchar(max) NULL,
    [RunSummaryJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_detection_runs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg.ingestion_jobs', N'U') IS NULL
CREATE TABLE [mlg].[ingestion_jobs] (
    [Id] bigint NOT NULL IDENTITY,
    [JobId] nvarchar(64) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [SourceType] nvarchar(30) NOT NULL,
    [SourcePath] nvarchar(500) NOT NULL,
    [Status] nvarchar(20) NOT NULL,
    [RecordsProcessed] int NOT NULL,
    [RecordsFailed] int NOT NULL,
    [RecordsSkipped] int NOT NULL,
    [StartedAt] datetime2 NOT NULL,
    [CompletedAt] datetime2 NULL,
    [ErrorMessage] nvarchar(1000) NULL,
    [JobMetadataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_ingestion_jobs] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'mlg.transactions', N'U') IS NULL
CREATE TABLE [mlg].[transactions] (
    [Id] bigint NOT NULL IDENTITY,
    [TransactionId] nvarchar(64) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [AccountId] bigint NOT NULL,
    [Direction] nvarchar(10) NOT NULL,
    [Amount] numeric(18,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ValueDate] datetime2 NULL,
    [BookingDate] datetime2 NULL,
    [Narrative] nvarchar(500) NULL,
    [CounterpartyName] nvarchar(200) NULL,
    [CounterpartyAccount] nvarchar(64) NULL,
    [CounterpartySwift] nvarchar(11) NULL,
    [ReferenceIdsJson] nvarchar(max) NULL,
    [UETR] nvarchar(36) NULL,
    [IMAD] nvarchar(22) NULL,
    [OMAD] nvarchar(22) NULL,
    [ACHTraceNumber] nvarchar(15) NULL,
    [SEPAEndToEndId] nvarchar(35) NULL,
    [InternalTxnId] nvarchar(64) NULL,
    [MT103Reference] nvarchar(16) NULL,
    [PACS008MsgId] nvarchar(35) NULL,
    [TransactionStatus] nvarchar(50) NULL,
    [IsSettlementRelated] bit NOT NULL,
    [IsTenderRelated] bit NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_transactions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_transactions_accounts_AccountId] FOREIGN KEY ([AccountId]) REFERENCES [mlg].[accounts] ([Id]) ON DELETE NO ACTION
);

IF OBJECT_ID(N'mlg.cases', N'U') IS NULL
CREATE TABLE [mlg].[cases] (
    [Id] bigint NOT NULL IDENTITY,
    [CaseId] nvarchar(64) NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [BankName] nvarchar(100) NOT NULL,
    [AccountToken] nvarchar(64) NOT NULL,
    [Amount] numeric(18,2) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ScenarioType] nvarchar(20) NOT NULL,
    [Severity] int NOT NULL,
    [Status] nvarchar(30) NOT NULL,
    [TransactionId] bigint NULL,
    [UETR] nvarchar(36) NULL,
    [IMAD] nvarchar(22) NULL,
    [OMAD] nvarchar(22) NULL,
    [ACHTraceNumber] nvarchar(15) NULL,
    [MT103Reference] nvarchar(16) NULL,
    [ExplanationSummary] nvarchar(1000) NULL,
    [KeyIdentifiersJson] nvarchar(max) NULL,
    [MatchedConditionsJson] nvarchar(max) NULL,
    [UnmatchedConditionsJson] nvarchar(max) NULL,
    [TimelineJson] nvarchar(max) NULL,
    [CustodyEvidenceJson] nvarchar(max) NULL,
    [RejectionEvidenceJson] nvarchar(max) NULL,
    [MissingNoticeEvidenceJson] nvarchar(max) NULL,
    [BankAskJson] nvarchar(max) NULL,
    [DetectedAt] datetime2 NOT NULL,
    [ResolvedAt] datetime2 NULL,
    [ResolutionNotes] nvarchar(500) NULL,
    [CaseFolderPath] nvarchar(500) NULL,
    [CaseSummaryPdfPath] nvarchar(500) NULL,
    [EvidenceBundlePath] nvarchar(500) NULL,
    [LICKManifestSignaturesJson] nvarchar(max) NULL,
    [UVVerificationReportJson] nvarchar(max) NULL,
    [OmnivisionChainId] nvarchar(64) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_cases] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_cases_transactions_TransactionId] FOREIGN KEY ([TransactionId]) REFERENCES [mlg].[transactions] ([Id])
);

IF OBJECT_ID(N'mlg.credits', N'U') IS NULL
CREATE TABLE [mlg].[credits] (
    [Id] bigint NOT NULL IDENTITY,
    [CreditId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NOT NULL,
    [CreditTimeUtc] datetime2 NOT NULL,
    [CreditType] nvarchar(30) NOT NULL,
    [Source] nvarchar(50) NOT NULL,
    [RawPayloadHash] nvarchar(64) NOT NULL,
    [RawPayloadLocation] nvarchar(500) NULL,
    [CreditAmount] numeric(18,2) NULL,
    [Currency] nvarchar(3) NULL,
    [IsProvisional] bit NOT NULL,
    [IsSuspense] bit NOT NULL,
    [IsPosted] bit NOT NULL,
    [IsGpiReceived] bit NOT NULL,
    [CreditDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_credits] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_credits_transactions_TransactionId] FOREIGN KEY ([TransactionId]) REFERENCES [mlg].[transactions] ([Id])
);

IF OBJECT_ID(N'mlg.notifications', N'U') IS NULL
CREATE TABLE [mlg].[notifications] (
    [Id] bigint NOT NULL IDENTITY,
    [NotificationId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NULL,
    [AccountId] bigint NULL,
    [Channel] nvarchar(30) NOT NULL,
    [NotifyTimeUtc] datetime2 NOT NULL,
    [NotifyType] nvarchar(30) NOT NULL,
    [EvidencePointer] nvarchar(500) NULL,
    [MessageId] nvarchar(100) NULL,
    [Subject] nvarchar(200) NULL,
    [Sender] nvarchar(100) NULL,
    [Recipient] nvarchar(100) NULL,
    [IsVerified] bit NOT NULL,
    [NotificationDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_notifications] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_notifications_accounts_AccountId] FOREIGN KEY ([AccountId]) REFERENCES [mlg].[accounts] ([Id]),
    CONSTRAINT [FK_notifications_transactions_TransactionId] FOREIGN KEY ([TransactionId]) REFERENCES [mlg].[transactions] ([Id])
);

IF OBJECT_ID(N'mlg.rejections', N'U') IS NULL
CREATE TABLE [mlg].[rejections] (
    [Id] bigint NOT NULL IDENTITY,
    [RejectionId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NOT NULL,
    [RejectTimeUtc] datetime2 NOT NULL,
    [RejectCode] nvarchar(10) NULL,
    [RejectReason] nvarchar(500) NULL,
    [Source] nvarchar(50) NOT NULL,
    [RawPayloadHash] nvarchar(64) NOT NULL,
    [RawPayloadLocation] nvarchar(500) NULL,
    [RejectionType] nvarchar(30) NULL,
    [RejectionDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_rejections] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_rejections_transactions_TransactionId] FOREIGN KEY ([TransactionId]) REFERENCES [mlg].[transactions] ([Id])
);

IF OBJECT_ID(N'mlg.status_events', N'U') IS NULL
CREATE TABLE [mlg].[status_events] (
    [Id] bigint NOT NULL IDENTITY,
    [EventId] nvarchar(64) NOT NULL,
    [TransactionId] bigint NOT NULL,
    [Source] nvarchar(50) NOT NULL,
    [EventType] nvarchar(50) NOT NULL,
    [EventTimeUtc] datetime2 NOT NULL,
    [RawPayloadHash] nvarchar(64) NOT NULL,
    [RawPayloadLocation] nvarchar(500) NULL,
    [GpiStatus] nvarchar(100) NULL,
    [BankInternalStatus] nvarchar(100) NULL,
    [EventDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_status_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_status_events_transactions_TransactionId] FOREIGN KEY ([TransactionId]) REFERENCES [mlg].[transactions] ([Id])
);

IF OBJECT_ID(N'mlg.case_timeline_events', N'U') IS NULL
CREATE TABLE [mlg].[case_timeline_events] (
    [Id] bigint NOT NULL IDENTITY,
    [EventId] nvarchar(64) NOT NULL,
    [CaseId] bigint NOT NULL,
    [EventOrder] int NOT NULL,
    [EventTimeUtc] datetime2 NOT NULL,
    [EventType] nvarchar(50) NOT NULL,
    [Source] nvarchar(50) NOT NULL,
    [Description] nvarchar(500) NULL,
    [SourceHash] nvarchar(64) NULL,
    [EventDataJson] nvarchar(max) NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_case_timeline_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_case_timeline_events_cases_CaseId] FOREIGN KEY ([CaseId]) REFERENCES [mlg].[cases] ([Id])
);

IF OBJECT_ID(N'mlg.evidence_artifacts', N'U') IS NULL
CREATE TABLE [mlg].[evidence_artifacts] (
    [Id] bigint NOT NULL IDENTITY,
    [ArtifactId] nvarchar(64) NOT NULL,
    [CaseId] bigint NOT NULL,
    [ArtifactType] nvarchar(50) NOT NULL,
    [Hash] nvarchar(64) NOT NULL,
    [StoragePointer] nvarchar(500) NOT NULL,
    [LICKSignaturesJson] nvarchar(max) NULL,
    [UVVerificationsJson] nvarchar(max) NULL,
    [OmnivisionTraceId] nvarchar(64) NULL,
    [BlockchainAnchorHash] nvarchar(64) NULL,
    [BlockchainAnchorTxId] nvarchar(200) NULL,
    [CreatedAt] datetime2 NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    CONSTRAINT [PK_evidence_artifacts] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_evidence_artifacts_cases_CaseId] FOREIGN KEY ([CaseId]) REFERENCES [mlg].[cases] ([Id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_AccountId' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE UNIQUE INDEX [IX_accounts_AccountId] ON [mlg].[accounts] ([AccountId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_AccountToken' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_AccountToken] ON [mlg].[accounts] ([AccountToken]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_AccountType' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_AccountType] ON [mlg].[accounts] ([AccountType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_BankCode' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_BankCode] ON [mlg].[accounts] ([BankCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_BankCode_AccountType' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_BankCode_AccountType] ON [mlg].[accounts] ([BankCode], [AccountType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_EntityName' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_EntityName] ON [mlg].[accounts] ([EntityName]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_IsIOLTA' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_IsIOLTA] ON [mlg].[accounts] ([IsIOLTA]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_IsIOLTA_IsTrustAccount' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_IsIOLTA_IsTrustAccount] ON [mlg].[accounts] ([IsIOLTA], [IsTrustAccount]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accounts_IsTrustAccount' AND object_id = OBJECT_ID(N'mlg.accounts'))
CREATE INDEX [IX_accounts_IsTrustAccount] ON [mlg].[accounts] ([IsTrustAccount]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_case_timeline_events_CaseId' AND object_id = OBJECT_ID(N'mlg.case_timeline_events'))
CREATE INDEX [IX_case_timeline_events_CaseId] ON [mlg].[case_timeline_events] ([CaseId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_case_timeline_events_CaseId_EventOrder' AND object_id = OBJECT_ID(N'mlg.case_timeline_events'))
CREATE INDEX [IX_case_timeline_events_CaseId_EventOrder] ON [mlg].[case_timeline_events] ([CaseId], [EventOrder]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_case_timeline_events_EventId' AND object_id = OBJECT_ID(N'mlg.case_timeline_events'))
CREATE UNIQUE INDEX [IX_case_timeline_events_EventId] ON [mlg].[case_timeline_events] ([EventId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_case_timeline_events_EventOrder' AND object_id = OBJECT_ID(N'mlg.case_timeline_events'))
CREATE INDEX [IX_case_timeline_events_EventOrder] ON [mlg].[case_timeline_events] ([EventOrder]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_case_timeline_events_EventTimeUtc' AND object_id = OBJECT_ID(N'mlg.case_timeline_events'))
CREATE INDEX [IX_case_timeline_events_EventTimeUtc] ON [mlg].[case_timeline_events] ([EventTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_case_timeline_events_EventType' AND object_id = OBJECT_ID(N'mlg.case_timeline_events'))
CREATE INDEX [IX_case_timeline_events_EventType] ON [mlg].[case_timeline_events] ([EventType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_case_timeline_events_Source' AND object_id = OBJECT_ID(N'mlg.case_timeline_events'))
CREATE INDEX [IX_case_timeline_events_Source] ON [mlg].[case_timeline_events] ([Source]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_AccountToken' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_AccountToken] ON [mlg].[cases] ([AccountToken]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_ACHTraceNumber' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_ACHTraceNumber] ON [mlg].[cases] ([ACHTraceNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_BankCode' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_BankCode] ON [mlg].[cases] ([BankCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_BankCode_Severity' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_BankCode_Severity] ON [mlg].[cases] ([BankCode], [Severity]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_BankName' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_BankName] ON [mlg].[cases] ([BankName]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_CaseId' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE UNIQUE INDEX [IX_cases_CaseId] ON [mlg].[cases] ([CaseId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_DetectedAt' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_DetectedAt] ON [mlg].[cases] ([DetectedAt]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_MT103Reference' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_MT103Reference] ON [mlg].[cases] ([MT103Reference]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_OmnivisionChainId' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_OmnivisionChainId] ON [mlg].[cases] ([OmnivisionChainId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_ScenarioType' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_ScenarioType] ON [mlg].[cases] ([ScenarioType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_ScenarioType_Severity' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_ScenarioType_Severity] ON [mlg].[cases] ([ScenarioType], [Severity]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_Severity' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_Severity] ON [mlg].[cases] ([Severity]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_Status' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_Status] ON [mlg].[cases] ([Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_Status_DetectedAt' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_Status_DetectedAt] ON [mlg].[cases] ([Status], [DetectedAt]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_TransactionId' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_TransactionId] ON [mlg].[cases] ([TransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_cases_UETR' AND object_id = OBJECT_ID(N'mlg.cases'))
CREATE INDEX [IX_cases_UETR] ON [mlg].[cases] ([UETR]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_correlations_ConfidenceScore' AND object_id = OBJECT_ID(N'mlg.correlations'))
CREATE INDEX [IX_correlations_ConfidenceScore] ON [mlg].[correlations] ([ConfidenceScore]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_correlations_CorrelationId' AND object_id = OBJECT_ID(N'mlg.correlations'))
CREATE UNIQUE INDEX [IX_correlations_CorrelationId] ON [mlg].[correlations] ([CorrelationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_correlations_CorrelationType' AND object_id = OBJECT_ID(N'mlg.correlations'))
CREATE INDEX [IX_correlations_CorrelationType] ON [mlg].[correlations] ([CorrelationType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_correlations_SourceTransactionId' AND object_id = OBJECT_ID(N'mlg.correlations'))
CREATE INDEX [IX_correlations_SourceTransactionId] ON [mlg].[correlations] ([SourceTransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_correlations_SourceTransactionId_TargetTransactionId' AND object_id = OBJECT_ID(N'mlg.correlations'))
CREATE UNIQUE INDEX [IX_correlations_SourceTransactionId_TargetTransactionId] ON [mlg].[correlations] ([SourceTransactionId], [TargetTransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_correlations_TargetTransactionId' AND object_id = OBJECT_ID(N'mlg.correlations'))
CREATE INDEX [IX_correlations_TargetTransactionId] ON [mlg].[correlations] ([TargetTransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_CreditId' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE UNIQUE INDEX [IX_credits_CreditId] ON [mlg].[credits] ([CreditId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_CreditTimeUtc' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_CreditTimeUtc] ON [mlg].[credits] ([CreditTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_CreditType' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_CreditType] ON [mlg].[credits] ([CreditType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_CreditType_CreditTimeUtc' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_CreditType_CreditTimeUtc] ON [mlg].[credits] ([CreditType], [CreditTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_IsGpiReceived' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_IsGpiReceived] ON [mlg].[credits] ([IsGpiReceived]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_IsPosted' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_IsPosted] ON [mlg].[credits] ([IsPosted]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_IsProvisional' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_IsProvisional] ON [mlg].[credits] ([IsProvisional]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_IsSuspense' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_IsSuspense] ON [mlg].[credits] ([IsSuspense]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_RawPayloadHash' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_RawPayloadHash] ON [mlg].[credits] ([RawPayloadHash]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_Source' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_Source] ON [mlg].[credits] ([Source]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_TransactionId' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_TransactionId] ON [mlg].[credits] ([TransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_credits_TransactionId_CreditTimeUtc' AND object_id = OBJECT_ID(N'mlg.credits'))
CREATE INDEX [IX_credits_TransactionId_CreditTimeUtc] ON [mlg].[credits] ([TransactionId], [CreditTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_detection_runs_DetectorType' AND object_id = OBJECT_ID(N'mlg.detection_runs'))
CREATE INDEX [IX_detection_runs_DetectorType] ON [mlg].[detection_runs] ([DetectorType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_detection_runs_DetectorType_Status' AND object_id = OBJECT_ID(N'mlg.detection_runs'))
CREATE INDEX [IX_detection_runs_DetectorType_Status] ON [mlg].[detection_runs] ([DetectorType], [Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_detection_runs_RunId' AND object_id = OBJECT_ID(N'mlg.detection_runs'))
CREATE UNIQUE INDEX [IX_detection_runs_RunId] ON [mlg].[detection_runs] ([RunId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_detection_runs_StartedAt' AND object_id = OBJECT_ID(N'mlg.detection_runs'))
CREATE INDEX [IX_detection_runs_StartedAt] ON [mlg].[detection_runs] ([StartedAt]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_detection_runs_Status' AND object_id = OBJECT_ID(N'mlg.detection_runs'))
CREATE INDEX [IX_detection_runs_Status] ON [mlg].[detection_runs] ([Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_artifacts_ArtifactId' AND object_id = OBJECT_ID(N'mlg.evidence_artifacts'))
CREATE UNIQUE INDEX [IX_evidence_artifacts_ArtifactId] ON [mlg].[evidence_artifacts] ([ArtifactId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_artifacts_ArtifactType' AND object_id = OBJECT_ID(N'mlg.evidence_artifacts'))
CREATE INDEX [IX_evidence_artifacts_ArtifactType] ON [mlg].[evidence_artifacts] ([ArtifactType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_artifacts_BlockchainAnchorHash' AND object_id = OBJECT_ID(N'mlg.evidence_artifacts'))
CREATE INDEX [IX_evidence_artifacts_BlockchainAnchorHash] ON [mlg].[evidence_artifacts] ([BlockchainAnchorHash]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_artifacts_CaseId' AND object_id = OBJECT_ID(N'mlg.evidence_artifacts'))
CREATE INDEX [IX_evidence_artifacts_CaseId] ON [mlg].[evidence_artifacts] ([CaseId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_artifacts_CaseId_ArtifactType' AND object_id = OBJECT_ID(N'mlg.evidence_artifacts'))
CREATE INDEX [IX_evidence_artifacts_CaseId_ArtifactType] ON [mlg].[evidence_artifacts] ([CaseId], [ArtifactType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_artifacts_Hash' AND object_id = OBJECT_ID(N'mlg.evidence_artifacts'))
CREATE INDEX [IX_evidence_artifacts_Hash] ON [mlg].[evidence_artifacts] ([Hash]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_evidence_artifacts_OmnivisionTraceId' AND object_id = OBJECT_ID(N'mlg.evidence_artifacts'))
CREATE INDEX [IX_evidence_artifacts_OmnivisionTraceId] ON [mlg].[evidence_artifacts] ([OmnivisionTraceId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ingestion_jobs_BankCode' AND object_id = OBJECT_ID(N'mlg.ingestion_jobs'))
CREATE INDEX [IX_ingestion_jobs_BankCode] ON [mlg].[ingestion_jobs] ([BankCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ingestion_jobs_BankCode_Status' AND object_id = OBJECT_ID(N'mlg.ingestion_jobs'))
CREATE INDEX [IX_ingestion_jobs_BankCode_Status] ON [mlg].[ingestion_jobs] ([BankCode], [Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ingestion_jobs_JobId' AND object_id = OBJECT_ID(N'mlg.ingestion_jobs'))
CREATE UNIQUE INDEX [IX_ingestion_jobs_JobId] ON [mlg].[ingestion_jobs] ([JobId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ingestion_jobs_SourceType' AND object_id = OBJECT_ID(N'mlg.ingestion_jobs'))
CREATE INDEX [IX_ingestion_jobs_SourceType] ON [mlg].[ingestion_jobs] ([SourceType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ingestion_jobs_StartedAt' AND object_id = OBJECT_ID(N'mlg.ingestion_jobs'))
CREATE INDEX [IX_ingestion_jobs_StartedAt] ON [mlg].[ingestion_jobs] ([StartedAt]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ingestion_jobs_Status' AND object_id = OBJECT_ID(N'mlg.ingestion_jobs'))
CREATE INDEX [IX_ingestion_jobs_Status] ON [mlg].[ingestion_jobs] ([Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_AccountId' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_AccountId] ON [mlg].[notifications] ([AccountId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_Channel' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_Channel] ON [mlg].[notifications] ([Channel]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_Channel_NotifyTimeUtc' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_Channel_NotifyTimeUtc] ON [mlg].[notifications] ([Channel], [NotifyTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_IsVerified' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_IsVerified] ON [mlg].[notifications] ([IsVerified]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_NotificationId' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE UNIQUE INDEX [IX_notifications_NotificationId] ON [mlg].[notifications] ([NotificationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_NotifyTimeUtc' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_NotifyTimeUtc] ON [mlg].[notifications] ([NotifyTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_NotifyType' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_NotifyType] ON [mlg].[notifications] ([NotifyType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_TransactionId' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_TransactionId] ON [mlg].[notifications] ([TransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_notifications_TransactionId_NotifyType' AND object_id = OBJECT_ID(N'mlg.notifications'))
CREATE INDEX [IX_notifications_TransactionId_NotifyType] ON [mlg].[notifications] ([TransactionId], [NotifyType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_RawPayloadHash' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE INDEX [IX_rejections_RawPayloadHash] ON [mlg].[rejections] ([RawPayloadHash]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_RejectCode' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE INDEX [IX_rejections_RejectCode] ON [mlg].[rejections] ([RejectCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_RejectionId' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE UNIQUE INDEX [IX_rejections_RejectionId] ON [mlg].[rejections] ([RejectionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_RejectionType' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE INDEX [IX_rejections_RejectionType] ON [mlg].[rejections] ([RejectionType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_RejectTimeUtc' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE INDEX [IX_rejections_RejectTimeUtc] ON [mlg].[rejections] ([RejectTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_Source' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE INDEX [IX_rejections_Source] ON [mlg].[rejections] ([Source]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_TransactionId' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE INDEX [IX_rejections_TransactionId] ON [mlg].[rejections] ([TransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rejections_TransactionId_RejectTimeUtc' AND object_id = OBJECT_ID(N'mlg.rejections'))
CREATE INDEX [IX_rejections_TransactionId_RejectTimeUtc] ON [mlg].[rejections] ([TransactionId], [RejectTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_EventId' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE UNIQUE INDEX [IX_status_events_EventId] ON [mlg].[status_events] ([EventId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_EventTimeUtc' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE INDEX [IX_status_events_EventTimeUtc] ON [mlg].[status_events] ([EventTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_EventType' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE INDEX [IX_status_events_EventType] ON [mlg].[status_events] ([EventType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_RawPayloadHash' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE INDEX [IX_status_events_RawPayloadHash] ON [mlg].[status_events] ([RawPayloadHash]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_Source' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE INDEX [IX_status_events_Source] ON [mlg].[status_events] ([Source]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_Source_EventType' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE INDEX [IX_status_events_Source_EventType] ON [mlg].[status_events] ([Source], [EventType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_TransactionId' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE INDEX [IX_status_events_TransactionId] ON [mlg].[status_events] ([TransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_status_events_TransactionId_EventTimeUtc' AND object_id = OBJECT_ID(N'mlg.status_events'))
CREATE INDEX [IX_status_events_TransactionId_EventTimeUtc] ON [mlg].[status_events] ([TransactionId], [EventTimeUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_AccountId' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_AccountId] ON [mlg].[transactions] ([AccountId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_AccountId_Direction' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_AccountId_Direction] ON [mlg].[transactions] ([AccountId], [Direction]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_ACHTraceNumber' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_ACHTraceNumber] ON [mlg].[transactions] ([ACHTraceNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_Amount_Currency_ValueDate' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_Amount_Currency_ValueDate] ON [mlg].[transactions] ([Amount], [Currency], [ValueDate]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_BankCode' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_BankCode] ON [mlg].[transactions] ([BankCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_BankCode_ValueDate' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_BankCode_ValueDate] ON [mlg].[transactions] ([BankCode], [ValueDate]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_BookingDate' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_BookingDate] ON [mlg].[transactions] ([BookingDate]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_Direction' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_Direction] ON [mlg].[transactions] ([Direction]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_IMAD' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_IMAD] ON [mlg].[transactions] ([IMAD]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_InternalTxnId' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_InternalTxnId] ON [mlg].[transactions] ([InternalTxnId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_IsSettlementRelated' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_IsSettlementRelated] ON [mlg].[transactions] ([IsSettlementRelated]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_IsTenderRelated' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_IsTenderRelated] ON [mlg].[transactions] ([IsTenderRelated]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_MT103Reference' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_MT103Reference] ON [mlg].[transactions] ([MT103Reference]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_OMAD' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_OMAD] ON [mlg].[transactions] ([OMAD]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_PACS008MsgId' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_PACS008MsgId] ON [mlg].[transactions] ([PACS008MsgId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_SEPAEndToEndId' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_SEPAEndToEndId] ON [mlg].[transactions] ([SEPAEndToEndId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_TransactionId' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE UNIQUE INDEX [IX_transactions_TransactionId] ON [mlg].[transactions] ([TransactionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_TransactionStatus' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_TransactionStatus] ON [mlg].[transactions] ([TransactionStatus]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_UETR' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_UETR] ON [mlg].[transactions] ([UETR]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_transactions_ValueDate' AND object_id = OBJECT_ID(N'mlg.transactions'))
CREATE INDEX [IX_transactions_ValueDate] ON [mlg].[transactions] ([ValueDate]);
