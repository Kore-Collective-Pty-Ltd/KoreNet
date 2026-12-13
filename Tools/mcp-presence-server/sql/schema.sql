-- 156_presence.sql — KoreNet Presence (Tools/mcp-presence-server).
--
-- The tables already exist on Azure SQL as brain_presence_mesh.presence/events
-- (010_consolidated.sql, columns copied verbatim from PostgreSQL with no
-- defaults, identity or indexes). This migration evolves them, idempotently,
-- to the semantics the server relies on. Safe to re-run. Not applied by the
-- porting change — apply through the governed migration path.
--
-- GOVERNANCE: awareness state only. No financial execution. Presence rows are
-- upserted; the event log is append-only. Every mutation emits an event.
--
-- Port notes:
--   * events.event_id was bigserial. An IDENTITY cannot be added to an
--     existing column, so a SEQUENCE starting after MAX(event_id) backs a
--     DEFAULT constraint (NEXT VALUE FOR) — inserts omit event_id as before.
--   * state / consciousness / event_type / events.agent_id are narrowed from
--     NVARCHAR(MAX) so they can carry CHECKs and indexes. The ALTERs fail
--     loudly (no truncation) if existing data is longer.
--   * presence.agent_id keeps the 010_consolidated.sql PRIMARY KEY definition
--     (NVARCHAR(450), database default collation); changing its collation
--     would require rebuilding the key, so it is left as-is.
--   * jsonb -> NVARCHAR(MAX) JSON with ISJSON checks.
--   * The PostgreSQL BEFORE UPDATE touch trigger is NOT recreated: the server
--     uses OUTPUT without INTO, which SQL Server forbids on tables with enabled
--     triggers (Msg 334). Every UPDATE issued by the server sets updated_at.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'brain_presence_mesh')
    EXEC('CREATE SCHEMA [brain_presence_mesh]');
GO

-- Same shape as 010_consolidated.sql when that file has not been applied; the
-- evolution steps below then apply uniformly.
IF OBJECT_ID(N'brain_presence_mesh.presence', 'U') IS NULL
CREATE TABLE [brain_presence_mesh].[presence] (
    [agent_id] nvarchar(450) NOT NULL,
    [state] nvarchar(max) NOT NULL,
    [activity] nvarchar(max) NOT NULL,
    [attention_target] nvarchar(max) NULL,
    [consciousness] nvarchar(max) NOT NULL,
    [context] nvarchar(max) NOT NULL,
    [mission] nvarchar(max) NULL,
    [last_beat_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_presence] PRIMARY KEY ([agent_id])
);
GO

IF OBJECT_ID(N'brain_presence_mesh.events', 'U') IS NULL
CREATE TABLE [brain_presence_mesh].[events] (
    [event_id] bigint NOT NULL,
    [agent_id] nvarchar(max) NULL,
    [event_type] nvarchar(max) NOT NULL,
    [detail] nvarchar(max) NOT NULL,
    [correlation_id] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_events] PRIMARY KEY ([event_id])
);
GO

-- ---------------------------------------------------------------------------
-- Column narrowing (required for CHECKs / indexes)
-- ---------------------------------------------------------------------------
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND name = 'state' AND max_length = -1)
    ALTER TABLE [brain_presence_mesh].[presence] ALTER COLUMN [state] NVARCHAR(16) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND name = 'consciousness' AND max_length = -1)
    ALTER TABLE [brain_presence_mesh].[presence] ALTER COLUMN [consciousness] NVARCHAR(16) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_presence_mesh.events') AND name = 'agent_id' AND max_length = -1)
    ALTER TABLE [brain_presence_mesh].[events] ALTER COLUMN [agent_id] NVARCHAR(450) NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_presence_mesh.events') AND name = 'event_type' AND max_length = -1)
    ALTER TABLE [brain_presence_mesh].[events] ALTER COLUMN [event_type] NVARCHAR(32) NOT NULL;
GO

-- ---------------------------------------------------------------------------
-- events.event_id: bigserial -> SEQUENCE-backed DEFAULT
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'brain_presence_mesh.events_event_id_seq', 'SO') IS NULL
BEGIN
    DECLARE @start BIGINT;
    SELECT @start = ISNULL(MAX([event_id]), 0) + 1 FROM [brain_presence_mesh].[events];
    DECLARE @ddl NVARCHAR(400) = N'CREATE SEQUENCE [brain_presence_mesh].[events_event_id_seq] AS BIGINT START WITH '
        + CONVERT(NVARCHAR(20), @start) + N' INCREMENT BY 1 NO CYCLE CACHE 50;';
    EXEC sys.sp_executesql @ddl;
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.events') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.events'), 'event_id', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[events] ADD CONSTRAINT [DF_presence_events_event_id] DEFAULT (NEXT VALUE FOR [brain_presence_mesh].[events_event_id_seq]) FOR [event_id];
GO

-- ---------------------------------------------------------------------------
-- Defaults
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.presence'), 'state', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[presence] ADD CONSTRAINT [DF_presence_presence_state] DEFAULT (N'online') FOR [state];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.presence'), 'activity', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[presence] ADD CONSTRAINT [DF_presence_presence_activity] DEFAULT (N'idle') FOR [activity];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.presence'), 'consciousness', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[presence] ADD CONSTRAINT [DF_presence_presence_consciousness] DEFAULT (N'aware') FOR [consciousness];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.presence'), 'context', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[presence] ADD CONSTRAINT [DF_presence_presence_context] DEFAULT (N'{}') FOR [context];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.presence'), 'last_beat_at', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[presence] ADD CONSTRAINT [DF_presence_presence_last_beat_at] DEFAULT (SYSUTCDATETIME()) FOR [last_beat_at];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.presence') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.presence'), 'updated_at', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[presence] ADD CONSTRAINT [DF_presence_presence_updated_at] DEFAULT (SYSUTCDATETIME()) FOR [updated_at];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.events') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.events'), 'detail', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[events] ADD CONSTRAINT [DF_presence_events_detail] DEFAULT (N'{}') FOR [detail];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_presence_mesh.events') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_presence_mesh.events'), 'created_at', 'ColumnId'))
    ALTER TABLE [brain_presence_mesh].[events] ADD CONSTRAINT [DF_presence_events_created_at] DEFAULT (SYSUTCDATETIME()) FOR [created_at];
GO

-- ---------------------------------------------------------------------------
-- Check constraints
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'brain_presence_mesh.CK_presence_presence_state', 'C') IS NULL
    ALTER TABLE [brain_presence_mesh].[presence] WITH CHECK ADD CONSTRAINT [CK_presence_presence_state] CHECK ([state] IN (N'online', N'away', N'busy', N'offline'));
IF OBJECT_ID(N'brain_presence_mesh.CK_presence_presence_consciousness', 'C') IS NULL
    ALTER TABLE [brain_presence_mesh].[presence] WITH CHECK ADD CONSTRAINT [CK_presence_presence_consciousness] CHECK ([consciousness] IN (N'aware', N'focused', N'reflective', N'dormant'));
IF OBJECT_ID(N'brain_presence_mesh.CK_presence_presence_context_json', 'C') IS NULL
    ALTER TABLE [brain_presence_mesh].[presence] WITH CHECK ADD CONSTRAINT [CK_presence_presence_context_json] CHECK (ISJSON([context]) = 1);
IF OBJECT_ID(N'brain_presence_mesh.CK_presence_events_detail_json', 'C') IS NULL
    ALTER TABLE [brain_presence_mesh].[events] WITH CHECK ADD CONSTRAINT [CK_presence_events_detail_json] CHECK (ISJSON([detail]) = 1);
GO

-- ---------------------------------------------------------------------------
-- Indexes
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_presence_presence_state' AND object_id = OBJECT_ID(N'brain_presence_mesh.presence'))
    CREATE INDEX [IX_presence_presence_state] ON [brain_presence_mesh].[presence] ([state]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_presence_presence_beat' AND object_id = OBJECT_ID(N'brain_presence_mesh.presence'))
    CREATE INDEX [IX_presence_presence_beat] ON [brain_presence_mesh].[presence] ([last_beat_at] DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_presence_events_agent' AND object_id = OBJECT_ID(N'brain_presence_mesh.events'))
    CREATE INDEX [IX_presence_events_agent] ON [brain_presence_mesh].[events] ([agent_id], [created_at] DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_presence_events_time' AND object_id = OBJECT_ID(N'brain_presence_mesh.events'))
    CREATE INDEX [IX_presence_events_time] ON [brain_presence_mesh].[events] ([created_at] DESC);
GO
