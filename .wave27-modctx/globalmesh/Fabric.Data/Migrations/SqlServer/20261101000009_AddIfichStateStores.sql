-- Migration: AddIfichStateStores
-- Created: 2026-11-01
-- Description: Generic durable state store for IFICH.Module â€” replaces the
--   static ConcurrentDictionary state in all ten IFICH services (guarantees,
--   evidence registry, settlement finality, netting, capital, risk,
--   recognition, notarisation, legal replay, violations). Secondary lookups
--   (by KoreId / participant / sequence) go through IfichStateIndexes;
--   monotonic counters through IfichSequences.
-- Required by: EfIfichStateStore (IFICH.Module)

IF OBJECT_ID(N'dbo.IfichStateEntries', N'U') IS NULL
CREATE TABLE [dbo].[IfichStateEntries] (
    [StoreName] nvarchar(64) NOT NULL,
    [EntryKey] nvarchar(160) NOT NULL,
    [PayloadJson] nvarchar(max) NOT NULL DEFAULT '{}',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [UpdatedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_IfichStateEntries] PRIMARY KEY ([StoreName], [EntryKey])
);

IF OBJECT_ID(N'dbo.IfichStateIndexes', N'U') IS NULL
CREATE TABLE [dbo].[IfichStateIndexes] (
    [StoreName] nvarchar(64) NOT NULL,
    [IndexName] nvarchar(64) NOT NULL,
    [IndexValue] nvarchar(160) NOT NULL,
    [EntryKey] nvarchar(160) NOT NULL,
    CONSTRAINT [PK_IfichStateIndexes] PRIMARY KEY ([StoreName], [IndexName], [IndexValue], [EntryKey])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_IfichStateIndexes_Lookup' AND object_id = OBJECT_ID(N'dbo.IfichStateIndexes'))
CREATE INDEX [IX_IfichStateIndexes_Lookup] ON [dbo].[IfichStateIndexes] ([StoreName], [IndexName], [IndexValue]);

IF OBJECT_ID(N'dbo.IfichSequences', N'U') IS NULL
CREATE TABLE [dbo].[IfichSequences] (
    [SequenceName] nvarchar(64) NOT NULL,
    [Value] bigint NOT NULL DEFAULT 0,
    CONSTRAINT [PK_IfichSequences] PRIMARY KEY ([SequenceName])
);
