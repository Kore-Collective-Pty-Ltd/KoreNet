-- Migration: AddSentinelTimers
-- Created: 2026-11-29
-- Description: Durable SLA timer store for the Sentinel escalation module
--   (Sentinel.Escalation.Module). One row per persisted SLA/escalation timer;
--   rows survive restarts and are picked up by SentinelTimerService, which
--   polls the IX_SentinelTimers_Pending index for due, unprocessed,
--   uncancelled timers. In production the service was logging non-fatal
--   noise because the EF mapping (schema "sentinel", see
--   Fabric.Data/Data/Configuration/SentinelConfigurations.cs ->
--   SentinelTimerEntityConfiguration and Data/Models/SentinelEntities.cs ->
--   SentinelTimerEntity) pointed at [sentinel].[SentinelTimers], which was
--   never created in KoreNetProd. Column types match the EF Core SQL Server
--   model exactly so runtime queries align with the store schema.
--   Note: legacy dbo.SentinelTimers/dbo.SentinelCases tables exist from the
--   pre-fold-in module schema (see dc45-sql-schema-evidence.json); the EF
--   mapping targets the "sentinel" schema, so this migration creates the
--   table there. The FK to SentinelCases is only added when the parent
--   table already exists in the same schema; the service does not depend
--   on FK enforcement for correctness (it is EF-navigation metadata), so a
--   missing parent must not block timer recovery.
-- Required by: SentinelTimerService, SentinelWorkflowService
--   (Sentinel.Escalation.Module)

IF SCHEMA_ID(N'sentinel') IS NULL
EXEC(N'CREATE SCHEMA [sentinel]');

IF OBJECT_ID(N'sentinel.SentinelTimers', N'U') IS NULL
CREATE TABLE [sentinel].[SentinelTimers] (
    [Id] uniqueidentifier NOT NULL,
    [CaseId] uniqueidentifier NOT NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [TimerType] nvarchar(50) NOT NULL,
    [Tier] int NOT NULL,
    [DueAtUtc] datetimeoffset(7) NOT NULL,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [IsProcessed] bit NOT NULL,
    [ProcessedAtUtc] datetimeoffset(7) NULL,
    [IsCancelled] bit NOT NULL,
    [CancelledAtUtc] datetimeoffset(7) NULL,
    [CancellationReason] nvarchar(500) NULL,
    CONSTRAINT [PK_SentinelTimers] PRIMARY KEY ([Id])
);

-- Poll path: SentinelTimerService scans for due, unprocessed, uncancelled timers.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelTimers_Pending' AND object_id = OBJECT_ID(N'sentinel.SentinelTimers'))
CREATE INDEX [IX_SentinelTimers_Pending] ON [sentinel].[SentinelTimers] ([IsProcessed], [IsCancelled], [DueAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelTimers_CaseId' AND object_id = OBJECT_ID(N'sentinel.SentinelTimers'))
CREATE INDEX [IX_SentinelTimers_CaseId] ON [sentinel].[SentinelTimers] ([CaseId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelTimers_DueAtUtc' AND object_id = OBJECT_ID(N'sentinel.SentinelTimers'))
CREATE INDEX [IX_SentinelTimers_DueAtUtc] ON [sentinel].[SentinelTimers] ([DueAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SentinelTimers_KoreId' AND object_id = OBJECT_ID(N'sentinel.SentinelTimers'))
CREATE INDEX [IX_SentinelTimers_KoreId] ON [sentinel].[SentinelTimers] ([KoreId]);

-- EF model navigation: SentinelTimerEntity.Case -> SentinelCaseEntity (cascade).
-- Only enforce when the parent table is present in the sentinel schema; the
-- legacy pre-fold-in parent lives in dbo and must not be targeted here.
IF OBJECT_ID(N'sentinel.SentinelCases', N'U') IS NOT NULL
AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_SentinelTimers_SentinelCases_CaseId')
ALTER TABLE [sentinel].[SentinelTimers]
ADD CONSTRAINT [FK_SentinelTimers_SentinelCases_CaseId]
FOREIGN KEY ([CaseId]) REFERENCES [sentinel].[SentinelCases] ([Id]) ON DELETE CASCADE;
