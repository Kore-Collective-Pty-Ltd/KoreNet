-- Migration: AddSentinelCasesAndEvents
-- Created: 2026-11-29
-- Description: Follow-up to 20261129000001_AddSentinelTimers. That migration
--   created sentinel.SentinelTimers but its FK to sentinel.SentinelCases was
--   conditional because the parent table did not yet exist in the sentinel
--   schema. This migration creates the missing parent/audit tables
--   (sentinel.SentinelCases, sentinel.SentinelEscalationEvents) matching the
--   EF schemas in Fabric.Data/Data/Configuration/SentinelConfigurations.cs and
--   Fabric.Data/Data/Models/SentinelEntities.cs, then completes the deferred
--   SentinelTimers foreign key (table is empty, verified, so the FK validates
--   cleanly). Enum columns stored as strings per HasConversion<string>();
--   nvarchar(64) used so indexed enum columns (CurrentState, Materiality)
--   remain valid index keys.
-- Required by: SentinelEscalationEntities (SentinelCaseEntity,
--   SentinelEscalationEventEntity, SentinelTimerEntity)

IF OBJECT_ID(N'sentinel.SentinelCases', N'U') IS NULL
CREATE TABLE [sentinel].[SentinelCases] (
    [Id] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [Uetr] nvarchar(36) NULL,
    [Bank] nvarchar(200) NOT NULL,
    [SwiftBic] nvarchar(11) NULL,
    [Channel] nvarchar(50) NOT NULL,
    [Amount] decimal(18,4) NOT NULL,
    [Currency] nvarchar(3) NOT NULL,
    [ValueDate] date NOT NULL,
    [PostedAtUtc] datetimeoffset(7) NOT NULL,
    [LedgerHashSha256] nvarchar(64) NOT NULL,
    [PostingReference] nvarchar(100) NULL,
    [AckStatus] nvarchar(64) NOT NULL,
    [AckTypesSeenJson] nvarchar(max) NOT NULL,
    [CurrentTier] int NOT NULL,
    [CurrentState] nvarchar(64) NOT NULL,
    [RiskFlagsJson] nvarchar(max) NOT NULL,
    [LastResponseClassification] nvarchar(64) NULL,
    [Materiality] nvarchar(64) NOT NULL,
    [TierEnteredAtUtc] datetimeoffset(7) NOT NULL,
    [SlaDeadlineAtUtc] datetimeoffset(7) NOT NULL,
    [SlaProfile] nvarchar(100) NULL,
    [NextAction] nvarchar(200) NOT NULL,
    [Owner] nvarchar(200) NULL,
    [EvidencePackUrisJson] nvarchar(max) NOT NULL,
    [AuditHashManifestUri] nvarchar(500) NULL,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [UpdatedAtUtc] datetimeoffset(7) NOT NULL,
    [ClosedAtUtc] datetimeoffset(7) NULL,
    [ClosureReason] nvarchar(500) NULL,
    [IsTerminal] bit NOT NULL,
    [LastEvidenceJson] nvarchar(max) NULL,
    CONSTRAINT [PK_SentinelCases] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sentinel.SentinelEscalationEvents', N'U') IS NULL
CREATE TABLE [sentinel].[SentinelEscalationEvents] (
    [Id] uniqueidentifier NOT NULL,
    [EventId] nvarchar(100) NOT NULL,
    [CaseId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [CorrelationId] nvarchar(100) NOT NULL,
    [RequestId] nvarchar(100) NOT NULL,
    [TimestampUtc] datetimeoffset(7) NOT NULL,
    [Tier] int NULL,
    [PreviousState] nvarchar(64) NULL,
    [NewState] nvarchar(64) NULL,
    [Action] nvarchar(100) NOT NULL,
    [Outcome] nvarchar(100) NOT NULL,
    [Reason] nvarchar(500) NULL,
    [ActorType] nvarchar(64) NOT NULL,
    [ActorEmail] nvarchar(200) NULL,
    [HumanGateRequired] bit NOT NULL,
    [HumanGateAcknowledged] bit NOT NULL,
    [HumanGateAcknowledger] nvarchar(200) NULL,
    [ArtifactUri] nvarchar(500) NULL,
    [ArtifactHash] nvarchar(64) NULL,
    [HashManifestUri] nvarchar(500) NULL,
    [EvidenceJson] nvarchar(max) NULL,
    [RequestPayloadJson] nvarchar(max) NULL,
    [Severity] nvarchar(20) NULL,
    [IsDryRun] bit NOT NULL,
    CONSTRAINT [PK_SentinelEscalationEvents] PRIMARY KEY ([Id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_KoreId' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE UNIQUE INDEX [IX_SentinelCases_KoreId] ON [sentinel].[SentinelCases] ([KoreId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_Tier' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_Tier] ON [sentinel].[SentinelCases] ([CurrentTier]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_State' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_State] ON [sentinel].[SentinelCases] ([CurrentState]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_SlaDeadlineAtUtc' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_SlaDeadlineAtUtc] ON [sentinel].[SentinelCases] ([SlaDeadlineAtUtc]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_Bank' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_Bank] ON [sentinel].[SentinelCases] ([Bank]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_Currency' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_Currency] ON [sentinel].[SentinelCases] ([Currency]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_Materiality' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_Materiality] ON [sentinel].[SentinelCases] ([Materiality]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_State_Tier_SlaDeadline' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_State_Tier_SlaDeadline] ON [sentinel].[SentinelCases] ([CurrentState], [CurrentTier], [SlaDeadlineAtUtc]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_Bank_State_Tier' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_Bank_State_Tier] ON [sentinel].[SentinelCases] ([Bank], [CurrentState], [CurrentTier]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_CorrelationId' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_CorrelationId] ON [sentinel].[SentinelCases] ([CorrelationId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelCases_IsTerminal' AND object_id = OBJECT_ID(N'sentinel.SentinelCases'))
CREATE INDEX [IX_SentinelCases_IsTerminal] ON [sentinel].[SentinelCases] ([IsTerminal]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelEscalationEvents_EventId' AND object_id = OBJECT_ID(N'sentinel.SentinelEscalationEvents'))
CREATE UNIQUE INDEX [IX_SentinelEscalationEvents_EventId] ON [sentinel].[SentinelEscalationEvents] ([EventId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelEscalationEvents_KoreId' AND object_id = OBJECT_ID(N'sentinel.SentinelEscalationEvents'))
CREATE INDEX [IX_SentinelEscalationEvents_KoreId] ON [sentinel].[SentinelEscalationEvents] ([KoreId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelEscalationEvents_CaseId' AND object_id = OBJECT_ID(N'sentinel.SentinelEscalationEvents'))
CREATE INDEX [IX_SentinelEscalationEvents_CaseId] ON [sentinel].[SentinelEscalationEvents] ([CaseId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelEscalationEvents_TimestampUtc' AND object_id = OBJECT_ID(N'sentinel.SentinelEscalationEvents'))
CREATE INDEX [IX_SentinelEscalationEvents_TimestampUtc] ON [sentinel].[SentinelEscalationEvents] ([TimestampUtc]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelEscalationEvents_CorrelationId' AND object_id = OBJECT_ID(N'sentinel.SentinelEscalationEvents'))
CREATE INDEX [IX_SentinelEscalationEvents_CorrelationId] ON [sentinel].[SentinelEscalationEvents] ([CorrelationId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelEscalationEvents_RequestId' AND object_id = OBJECT_ID(N'sentinel.SentinelEscalationEvents'))
CREATE INDEX [IX_SentinelEscalationEvents_RequestId] ON [sentinel].[SentinelEscalationEvents] ([RequestId]);

IF OBJECT_ID(N'sentinel.SentinelEscalationEvents', N'U') IS NOT NULL
   AND OBJECT_ID(N'sentinel.SentinelCases', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_SentinelEscalationEvents_SentinelCases_CaseId')
ALTER TABLE [sentinel].[SentinelEscalationEvents] WITH CHECK
    ADD CONSTRAINT [FK_SentinelEscalationEvents_SentinelCases_CaseId]
    FOREIGN KEY ([CaseId]) REFERENCES [sentinel].[SentinelCases] ([Id]) ON DELETE CASCADE;

IF OBJECT_ID(N'sentinel.SentinelTimers', N'U') IS NOT NULL
   AND OBJECT_ID(N'sentinel.SentinelCases', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_SentinelTimers_SentinelCases_CaseId')
ALTER TABLE [sentinel].[SentinelTimers] WITH CHECK
    ADD CONSTRAINT [FK_SentinelTimers_SentinelCases_CaseId]
    FOREIGN KEY ([CaseId]) REFERENCES [sentinel].[SentinelCases] ([Id]) ON DELETE CASCADE;
