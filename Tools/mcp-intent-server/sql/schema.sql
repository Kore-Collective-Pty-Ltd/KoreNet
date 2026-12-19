-- 154_intent.sql — KoreNet Intent layer (Tools/mcp-intent-server).
--
-- Azure SQL port of the former PostgreSQL intent_mesh schema. Idempotent; safe
-- to re-run. Not applied by the porting change — apply through the governed
-- migration path.
--
-- GOVERNANCE: intent modelling only. No financial execution. A declared or
-- predicted intent is NEVER acted upon by the server. Every mutation emits an
-- event.
--
-- Port notes:
--   * Schema is brain_intent_mesh (brain-layer domain prefix used by
--     010_consolidated.sql); override at runtime with INTENT_SCHEMA.
--   * jsonb -> NVARCHAR(MAX) JSON with ISJSON checks.
--   * parent_id self-reference: SQL Server rejects ON DELETE SET NULL on a
--     self-referencing foreign key, so the FK is NO ACTION. The server never
--     deletes intents (they are resolved/superseded, not removed).
--   * subject / goal / pref_key use a case-sensitive collation to keep the
--     PostgreSQL equality, grouping (intent_predictNext) and PK semantics.
--   * The PostgreSQL BEFORE UPDATE touch trigger is NOT recreated: the server
--     uses OUTPUT without INTO, which SQL Server forbids on tables with enabled
--     triggers (Msg 334). Every UPDATE issued by the server sets updated_at.
--   * The goal-tree recursive CTE runs with OPTION (MAXRECURSION 16), matching
--     the tool's HARD_MAX_DEPTH.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'brain_intent_mesh')
    EXEC('CREATE SCHEMA [brain_intent_mesh]');
GO

IF OBJECT_ID(N'brain_intent_mesh.intents', 'U') IS NULL
CREATE TABLE [brain_intent_mesh].[intents] (
    [intent_id]         UNIQUEIDENTIFIER NOT NULL CONSTRAINT [DF_intent_intents_intent_id] DEFAULT (NEWID()),
    [subject]           NVARCHAR(256)  COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [goal]              NVARCHAR(1024) COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [predicted_actions] NVARCHAR(MAX)  NOT NULL CONSTRAINT [DF_intent_intents_predicted_actions] DEFAULT (N'[]'),
    [confidence]        FLOAT          NOT NULL CONSTRAINT [DF_intent_intents_confidence] DEFAULT (0.5),
    [status]            NVARCHAR(16)   NOT NULL CONSTRAINT [DF_intent_intents_status] DEFAULT (N'open'),
    [context]           NVARCHAR(MAX)  NOT NULL CONSTRAINT [DF_intent_intents_context] DEFAULT (N'{}'),
    [parent_id]         UNIQUEIDENTIFIER NULL,
    [correlation_id]    NVARCHAR(128)  NOT NULL,
    [causation_id]      NVARCHAR(256)  NULL,
    [created_at]        DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_intent_intents_created_at] DEFAULT (SYSDATETIMEOFFSET()),
    [updated_at]        DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_intent_intents_updated_at] DEFAULT (SYSDATETIMEOFFSET()),
    [resolved_at]       DATETIMEOFFSET(6) NULL,
    CONSTRAINT [PK_intent_intents] PRIMARY KEY ([intent_id]),
    CONSTRAINT [FK_intent_intents_parent] FOREIGN KEY ([parent_id]) REFERENCES [brain_intent_mesh].[intents] ([intent_id]),
    CONSTRAINT [CK_intent_intents_confidence] CHECK ([confidence] >= 0 AND [confidence] <= 1),
    CONSTRAINT [CK_intent_intents_status] CHECK ([status] IN (N'open', N'fulfilled', N'abandoned', N'superseded')),
    CONSTRAINT [CK_intent_intents_predicted_actions_json] CHECK (ISJSON([predicted_actions]) = 1),
    CONSTRAINT [CK_intent_intents_context_json] CHECK (ISJSON([context]) = 1)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_intent_intents_subject' AND object_id = OBJECT_ID(N'brain_intent_mesh.intents'))
    CREATE INDEX [IX_intent_intents_subject] ON [brain_intent_mesh].[intents] ([subject], [status], [created_at] DESC);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_intent_intents_status' AND object_id = OBJECT_ID(N'brain_intent_mesh.intents'))
    CREATE INDEX [IX_intent_intents_status] ON [brain_intent_mesh].[intents] ([status], [created_at] DESC);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_intent_intents_parent' AND object_id = OBJECT_ID(N'brain_intent_mesh.intents'))
    CREATE INDEX [IX_intent_intents_parent] ON [brain_intent_mesh].[intents] ([parent_id]);
GO

-- goal is NVARCHAR(1024) (> 1700-byte index key limit), so it is carried as an
-- included column rather than a key (ix_intents_goal in the former schema).
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_intent_intents_goal' AND object_id = OBJECT_ID(N'brain_intent_mesh.intents'))
    CREATE INDEX [IX_intent_intents_goal] ON [brain_intent_mesh].[intents] ([subject]) INCLUDE ([goal]);
GO

IF OBJECT_ID(N'brain_intent_mesh.preferences', 'U') IS NULL
CREATE TABLE [brain_intent_mesh].[preferences] (
    [subject]    NVARCHAR(256)  COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [pref_key]   NVARCHAR(256)  COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [pref_value] NVARCHAR(1024) NOT NULL,
    [weight]     FLOAT          NOT NULL CONSTRAINT [DF_intent_preferences_weight] DEFAULT (1.0),
    [updated_at] DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_intent_preferences_updated_at] DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT [PK_intent_preferences] PRIMARY KEY ([subject], [pref_key]),
    CONSTRAINT [CK_intent_preferences_weight] CHECK ([weight] >= 0)
);
GO
