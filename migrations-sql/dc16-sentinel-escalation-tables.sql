<<<<<<< origin/main
-- Sentinel escalation triad: ported from migrations-sql/sentinel-escalation-update.sql (PG) to T-SQL
-- Lands in dbo (EF ToTable is unqualified; SqlServer default schema)
GO
IF OBJECT_ID(N'dbo.SentinelCases', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.[SentinelCases] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [Uetr] nvarchar(36),
    [Bank] nvarchar(200) NOT NULL,
    [SwiftBic] nvarchar(11),
    [Channel] nvarchar(50) NOT NULL,
    [Amount] numeric(18,4) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ValueDate] date NOT NULL,
    [PostedAtUtc] datetimeoffset NOT NULL,
    [LedgerHashSha256] nvarchar(64) NOT NULL,
    [PostingReference] nvarchar(100),
    [AckStatus] nvarchar(max) NOT NULL,
    [AckTypesSeenJson] nvarchar(max) NOT NULL,
    [CurrentTier] int NOT NULL,
    [CurrentState] nvarchar(max) NOT NULL,
    [RiskFlagsJson] nvarchar(max) NOT NULL,
    [LastResponseClassification] nvarchar(max),
    [Materiality] nvarchar(max) NOT NULL,
    [TierEnteredAtUtc] datetimeoffset NOT NULL,
    [SlaDeadlineAtUtc] datetimeoffset NOT NULL,
    [SlaProfile] nvarchar(100),
    [NextAction] nvarchar(200) NOT NULL,
    [Owner] nvarchar(200),
    [EvidencePackUrisJson] nvarchar(max) NOT NULL,
    [AuditHashManifestUri] nvarchar(500),
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [UpdatedAtUtc] datetimeoffset NOT NULL,
    [ClosedAtUtc] datetimeoffset,
    [ClosureReason] nvarchar(500),
    [IsTerminal] bit NOT NULL,
    [LastEvidenceJson] nvarchar(max),
    CONSTRAINT [PK_SentinelCases] PRIMARY KEY ([Id])
    );
END
GO
IF OBJECT_ID(N'dbo.SentinelEscalationEvents', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.[SentinelEscalationEvents] (
    [Id] uniqueidentifier NOT NULL,
    [EventId] nvarchar(100) NOT NULL,
    [CaseId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [RequestId] nvarchar(100) NOT NULL,
    [TimestampUtc] datetimeoffset NOT NULL,
    [Tier] int,
    [PreviousState] nvarchar(max),
    [NewState] nvarchar(max),
    [Action] nvarchar(100) NOT NULL,
    [Outcome] nvarchar(100) NOT NULL,
    [Reason] nvarchar(500),
    [ActorType] nvarchar(max) NOT NULL,
    [ActorEmail] nvarchar(200),
    [HumanGateRequired] bit NOT NULL,
    [HumanGateAcknowledged] bit NOT NULL,
    [HumanGateAcknowledger] nvarchar(200),
    [ArtifactUri] nvarchar(500),
    [ArtifactHash] nvarchar(64),
    [HashManifestUri] nvarchar(500),
    [EvidenceJson] nvarchar(max),
    [RequestPayloadJson] nvarchar(max),
    [Severity] nvarchar(20),
    [IsDryRun] bit NOT NULL,
    CONSTRAINT [PK_SentinelEscalationEvents] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_SentinelEscalationEvents_SentinelCases_CaseId] FOREIGN KEY ([CaseId]) REFERENCES [SentinelCases] ([Id]) ON DELETE CASCADE
    );
END
GO
IF OBJECT_ID(N'dbo.SentinelTimers', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.[SentinelTimers] (
    [Id] uniqueidentifier NOT NULL,
    [CaseId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [TimerType] nvarchar(50) NOT NULL,
    [Tier] int NOT NULL,
    [DueAtUtc] datetimeoffset NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [IsProcessed] bit NOT NULL,
    [ProcessedAtUtc] datetimeoffset,
    [IsCancelled] bit NOT NULL,
    [CancelledAtUtc] datetimeoffset,
    [CancellationReason] nvarchar(500),
    CONSTRAINT [PK_SentinelTimers] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_SentinelTimers_SentinelCases_CaseId] FOREIGN KEY ([CaseId]) REFERENCES [SentinelCases] ([Id]) ON DELETE CASCADE
    );
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Bank' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Bank] ON dbo.[SentinelCases] ([Bank]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Bank_State_Tier' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Bank_State_Tier] ON dbo.[SentinelCases] ([Bank], [CurrentState], [CurrentTier]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_CorrelationId' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_CorrelationId] ON dbo.[SentinelCases] ([CorrelationId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Currency' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Currency] ON dbo.[SentinelCases] ([Currency]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_IsTerminal' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_IsTerminal] ON dbo.[SentinelCases] ([IsTerminal]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_KoreId' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE UNIQUE INDEX [IX_SentinelCases_KoreId] ON dbo.[SentinelCases] ([KoreId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Materiality' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Materiality] ON dbo.[SentinelCases] ([Materiality]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_SlaDeadlineAtUtc' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_SlaDeadlineAtUtc] ON dbo.[SentinelCases] ([SlaDeadlineAtUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_State' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_State] ON dbo.[SentinelCases] ([CurrentState]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_State_Tier_SlaDeadline' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_State_Tier_SlaDeadline] ON dbo.[SentinelCases] ([CurrentState], [CurrentTier], [SlaDeadlineAtUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Tier' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Tier] ON dbo.[SentinelCases] ([CurrentTier]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_CaseId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_CaseId] ON dbo.[SentinelEscalationEvents] ([CaseId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_CorrelationId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_CorrelationId] ON dbo.[SentinelEscalationEvents] ([CorrelationId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_EventId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE UNIQUE INDEX [IX_SentinelEscalationEvents_EventId] ON dbo.[SentinelEscalationEvents] ([EventId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_KoreId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_KoreId] ON dbo.[SentinelEscalationEvents] ([KoreId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_RequestId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_RequestId] ON dbo.[SentinelEscalationEvents] ([RequestId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_TimestampUtc' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_TimestampUtc] ON dbo.[SentinelEscalationEvents] ([TimestampUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_CaseId' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_CaseId] ON dbo.[SentinelTimers] ([CaseId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_DueAtUtc' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_DueAtUtc] ON dbo.[SentinelTimers] ([DueAtUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_KoreId' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_KoreId] ON dbo.[SentinelTimers] ([KoreId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_Pending' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_Pending] ON dbo.[SentinelTimers] ([IsProcessed], [IsCancelled], [DueAtUtc]);
GO
=======
-- Sentinel escalation triad: ported from migrations-sql/sentinel-escalation-update.sql (PG) to T-SQL
-- Lands in dbo (EF ToTable is unqualified; SqlServer default schema)
GO
IF OBJECT_ID(N'dbo.SentinelCases', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.[SentinelCases] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [Uetr] nvarchar(36),
    [Bank] nvarchar(200) NOT NULL,
    [SwiftBic] nvarchar(11),
    [Channel] nvarchar(50) NOT NULL,
    [Amount] numeric(18,4) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ValueDate] date NOT NULL,
    [PostedAtUtc] datetimeoffset NOT NULL,
    [LedgerHashSha256] nvarchar(64) NOT NULL,
    [PostingReference] nvarchar(100),
    [AckStatus] nvarchar(max) NOT NULL,
    [AckTypesSeenJson] nvarchar(max) NOT NULL,
    [CurrentTier] int NOT NULL,
    [CurrentState] nvarchar(max) NOT NULL,
    [RiskFlagsJson] nvarchar(max) NOT NULL,
    [LastResponseClassification] nvarchar(max),
    [Materiality] nvarchar(max) NOT NULL,
    [TierEnteredAtUtc] datetimeoffset NOT NULL,
    [SlaDeadlineAtUtc] datetimeoffset NOT NULL,
    [SlaProfile] nvarchar(100),
    [NextAction] nvarchar(200) NOT NULL,
    [Owner] nvarchar(200),
    [EvidencePackUrisJson] nvarchar(max) NOT NULL,
    [AuditHashManifestUri] nvarchar(500),
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [UpdatedAtUtc] datetimeoffset NOT NULL,
    [ClosedAtUtc] datetimeoffset,
    [ClosureReason] nvarchar(500),
    [IsTerminal] bit NOT NULL,
    [LastEvidenceJson] nvarchar(max),
    CONSTRAINT [PK_SentinelCases] PRIMARY KEY ([Id])
    );
END
GO
IF OBJECT_ID(N'dbo.SentinelEscalationEvents', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.[SentinelEscalationEvents] (
    [Id] uniqueidentifier NOT NULL,
    [EventId] nvarchar(100) NOT NULL,
    [CaseId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [RequestId] nvarchar(100) NOT NULL,
    [TimestampUtc] datetimeoffset NOT NULL,
    [Tier] int,
    [PreviousState] nvarchar(max),
    [NewState] nvarchar(max),
    [Action] nvarchar(100) NOT NULL,
    [Outcome] nvarchar(100) NOT NULL,
    [Reason] nvarchar(500),
    [ActorType] nvarchar(max) NOT NULL,
    [ActorEmail] nvarchar(200),
    [HumanGateRequired] bit NOT NULL,
    [HumanGateAcknowledged] bit NOT NULL,
    [HumanGateAcknowledger] nvarchar(200),
    [ArtifactUri] nvarchar(500),
    [ArtifactHash] nvarchar(64),
    [HashManifestUri] nvarchar(500),
    [EvidenceJson] nvarchar(max),
    [RequestPayloadJson] nvarchar(max),
    [Severity] nvarchar(20),
    [IsDryRun] bit NOT NULL,
    CONSTRAINT [PK_SentinelEscalationEvents] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_SentinelEscalationEvents_SentinelCases_CaseId] FOREIGN KEY ([CaseId]) REFERENCES [SentinelCases] ([Id]) ON DELETE CASCADE
    );
END
GO
IF OBJECT_ID(N'dbo.SentinelTimers', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.[SentinelTimers] (
    [Id] uniqueidentifier NOT NULL,
    [CaseId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [TimerType] nvarchar(50) NOT NULL,
    [Tier] int NOT NULL,
    [DueAtUtc] datetimeoffset NOT NULL,
    [CreatedAtUtc] datetimeoffset NOT NULL,
    [IsProcessed] bit NOT NULL,
    [ProcessedAtUtc] datetimeoffset,
    [IsCancelled] bit NOT NULL,
    [CancelledAtUtc] datetimeoffset,
    [CancellationReason] nvarchar(500),
    CONSTRAINT [PK_SentinelTimers] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_SentinelTimers_SentinelCases_CaseId] FOREIGN KEY ([CaseId]) REFERENCES [SentinelCases] ([Id]) ON DELETE CASCADE
    );
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Bank' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Bank] ON dbo.[SentinelCases] ([Bank]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Bank_State_Tier' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Bank_State_Tier] ON dbo.[SentinelCases] ([Bank], [CurrentState], [CurrentTier]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_CorrelationId' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_CorrelationId] ON dbo.[SentinelCases] ([CorrelationId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Currency' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Currency] ON dbo.[SentinelCases] ([Currency]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_IsTerminal' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_IsTerminal] ON dbo.[SentinelCases] ([IsTerminal]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_KoreId' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE UNIQUE INDEX [IX_SentinelCases_KoreId] ON dbo.[SentinelCases] ([KoreId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Materiality' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Materiality] ON dbo.[SentinelCases] ([Materiality]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_SlaDeadlineAtUtc' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_SlaDeadlineAtUtc] ON dbo.[SentinelCases] ([SlaDeadlineAtUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_State' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_State] ON dbo.[SentinelCases] ([CurrentState]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_State_Tier_SlaDeadline' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_State_Tier_SlaDeadline] ON dbo.[SentinelCases] ([CurrentState], [CurrentTier], [SlaDeadlineAtUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelCases_Tier' AND object_id = OBJECT_ID('dbo.SentinelCases'))
    CREATE INDEX [IX_SentinelCases_Tier] ON dbo.[SentinelCases] ([CurrentTier]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_CaseId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_CaseId] ON dbo.[SentinelEscalationEvents] ([CaseId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_CorrelationId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_CorrelationId] ON dbo.[SentinelEscalationEvents] ([CorrelationId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_EventId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE UNIQUE INDEX [IX_SentinelEscalationEvents_EventId] ON dbo.[SentinelEscalationEvents] ([EventId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_KoreId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_KoreId] ON dbo.[SentinelEscalationEvents] ([KoreId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_RequestId' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_RequestId] ON dbo.[SentinelEscalationEvents] ([RequestId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelEscalationEvents_TimestampUtc' AND object_id = OBJECT_ID('dbo.SentinelEscalationEvents'))
    CREATE INDEX [IX_SentinelEscalationEvents_TimestampUtc] ON dbo.[SentinelEscalationEvents] ([TimestampUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_CaseId' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_CaseId] ON dbo.[SentinelTimers] ([CaseId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_DueAtUtc' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_DueAtUtc] ON dbo.[SentinelTimers] ([DueAtUtc]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_KoreId' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_KoreId] ON dbo.[SentinelTimers] ([KoreId]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_SentinelTimers_Pending' AND object_id = OBJECT_ID('dbo.SentinelTimers'))
    CREATE INDEX [IX_SentinelTimers_Pending] ON dbo.[SentinelTimers] ([IsProcessed], [IsCancelled], [DueAtUtc]);
GO
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
-- Index-key type fixes applied after initial create:
GO
ALTER TABLE dbo.SentinelCases ALTER COLUMN CurrentState nvarchar(50) NOT NULL
GO
ALTER TABLE dbo.SentinelCases ALTER COLUMN Materiality nvarchar(50) NOT NULL
GO
