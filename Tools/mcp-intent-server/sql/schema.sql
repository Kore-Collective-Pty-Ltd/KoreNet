-- KoreNet Intent — schema
-- Backing store for the Intent MCP server (goal/intent modelling).
-- Azure SQL / SQL Server (T-SQL).
--
-- GOVERNANCE: intent modelling only. No financial execution. A declared or
-- predicted intent is NEVER acted upon by this server. Every mutation emits an event.
--
-- Enhancements: #33 goal decomposition, #35 autonomous planning (modelling
-- only), #76 intent sensing, #77 human preference understanding, #79 context
-- gravity engine, #80 persistent mission awareness.
--
-- sqlcmd-compatible: apply with
--   sqlcmd -S <server> -d KoreNetProd -G -i schema.sql

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'intent_mesh')
    EXEC(N'CREATE SCHEMA intent_mesh');
GO

IF OBJECT_ID(N'intent_mesh.intents', N'U') IS NULL
CREATE TABLE intent_mesh.intents (
    intent_id          UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    subject            NVARCHAR(256) NOT NULL,            -- agent id or human principal
    goal               NVARCHAR(1024) NOT NULL,
    predicted_actions  NVARCHAR(MAX) NOT NULL DEFAULT N'[]'
                         CHECK (ISJSON(predicted_actions) = 1),
    confidence         FLOAT NOT NULL DEFAULT 0.5 CHECK (confidence >= 0 AND confidence <= 1),
    status             NVARCHAR(32) NOT NULL DEFAULT N'open'
                         CHECK (status IN ('open', 'fulfilled', 'abandoned', 'superseded')),
    context            NVARCHAR(MAX) NOT NULL DEFAULT N'{}'
                         CHECK (ISJSON(context) = 1),
    -- NO ACTION + INSTEAD OF DELETE trigger below: SQL Server rejects ON
    -- DELETE SET NULL on a self-reference (multiple cascade paths, error 1785).
    parent_id          UNIQUEIDENTIFIER NULL REFERENCES intent_mesh.intents(intent_id),
    correlation_id     NVARCHAR(256) NOT NULL,
    causation_id       NVARCHAR(256) NULL,
    created_at         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    resolved_at        DATETIME2 NULL,
    CONSTRAINT pk_intents PRIMARY KEY (intent_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_intents_subject' AND object_id = OBJECT_ID(N'intent_mesh.intents'))
    CREATE INDEX ix_intents_subject ON intent_mesh.intents (subject);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_intents_status' AND object_id = OBJECT_ID(N'intent_mesh.intents'))
    CREATE INDEX ix_intents_status  ON intent_mesh.intents (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_intents_parent' AND object_id = OBJECT_ID(N'intent_mesh.intents'))
    CREATE INDEX ix_intents_parent  ON intent_mesh.intents (parent_id);
-- NOTE: PG's ix_intents_goal ON (goal) is dropped: NVARCHAR(1024) exceeds the
-- 900-byte nonclustered index-key limit. Goal lookups go through GROUP BY.
GO

IF OBJECT_ID(N'intent_mesh.preferences', N'U') IS NULL
CREATE TABLE intent_mesh.preferences (
    subject      NVARCHAR(256) NOT NULL,
    pref_key     NVARCHAR(256) NOT NULL,
    pref_value   NVARCHAR(1024) NOT NULL,
    weight       FLOAT NOT NULL DEFAULT 1.0 CHECK (weight >= 0),
    updated_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    -- NONCLUSTERED PK: subject+pref_key (1024 bytes) exceeds the 900-byte
    -- clustered key limit; nonclustered keys allow 1700 bytes.
    CONSTRAINT pk_preferences PRIMARY KEY NONCLUSTERED (subject, pref_key)
);
GO

-- Emulates ON DELETE SET NULL for the self-referencing parent_id: null out
-- children, then delete the parents.
IF OBJECT_ID(N'intent_mesh.trg_intents_delete', N'TR') IS NOT NULL
    DROP TRIGGER intent_mesh.trg_intents_delete;
GO
CREATE TRIGGER intent_mesh.trg_intents_delete ON intent_mesh.intents
INSTEAD OF DELETE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE c SET parent_id = NULL
    FROM intent_mesh.intents c
    INNER JOIN deleted d ON c.parent_id = d.intent_id;
    DELETE p FROM intent_mesh.intents p
    INNER JOIN deleted d ON p.intent_id = d.intent_id;
END;
GO

-- touch_updated_at: keeps intents.updated_at current on UPDATE
-- (replaces the PG plpgsql BEFORE UPDATE trigger).
IF OBJECT_ID(N'intent_mesh.trg_intents_touch', N'TR') IS NOT NULL
    DROP TRIGGER intent_mesh.trg_intents_touch;
GO
CREATE TRIGGER intent_mesh.trg_intents_touch ON intent_mesh.intents
AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    -- Guard against self-recursion if RECURSIVE_TRIGGERS is enabled.
    IF TRIGGER_NESTLEVEL(OBJECT_ID(N'intent_mesh.trg_intents_touch')) > 1 RETURN;
    UPDATE i SET updated_at = SYSUTCDATETIME()
    FROM intent_mesh.intents i
    INNER JOIN inserted ins ON i.intent_id = ins.intent_id;
END;
GO
