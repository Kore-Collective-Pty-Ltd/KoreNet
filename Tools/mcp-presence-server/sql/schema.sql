-- KoreNet Presence — schema (Azure SQL / T-SQL)
-- Backing store for the Presence MCP server (real-time fleet awareness).
--
-- GOVERNANCE: awareness state only. No financial execution. Presence rows are
-- upserted; a rolling event log captures transitions. Every mutation emits an event.
--
-- Enhancements: #71 environmental awareness, #72 fleet presence graph,
-- #73 relationship intelligence, #74 real-time situational model,
-- #75 agent consciousness state, #78 attention manager, #80 mission awareness.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'presence_mesh')
    EXEC(N'CREATE SCHEMA presence_mesh');
GO

IF OBJECT_ID(N'presence_mesh.presence', N'U') IS NULL
CREATE TABLE presence_mesh.presence (
    agent_id           NVARCHAR(256) NOT NULL,
    state              NVARCHAR(32) NOT NULL DEFAULT 'online' CHECK (state IN ('online', 'away', 'busy', 'offline')),
    activity           NVARCHAR(128) NOT NULL DEFAULT 'idle',
    attention_target   NVARCHAR(512) NULL,
    consciousness      NVARCHAR(32) NOT NULL DEFAULT 'aware' CHECK (consciousness IN ('aware', 'focused', 'reflective', 'dormant')),
    context            NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    mission            NVARCHAR(512) NULL,
    last_beat_at       DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_presence PRIMARY KEY (agent_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_presence_state' AND object_id = OBJECT_ID(N'presence_mesh.presence'))
    CREATE INDEX ix_presence_state ON presence_mesh.presence (state);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_presence_beat' AND object_id = OBJECT_ID(N'presence_mesh.presence'))
    CREATE INDEX ix_presence_beat  ON presence_mesh.presence (last_beat_at DESC);
GO

-- Rolling transition/environment event log (append-only)
IF OBJECT_ID(N'presence_mesh.events', N'U') IS NULL
CREATE TABLE presence_mesh.events (
    event_id        BIGINT IDENTITY(1,1) NOT NULL,
    agent_id        NVARCHAR(256) NULL,
    event_type      NVARCHAR(64) NOT NULL,     -- HEARTBEAT | ATTENTION | ENVIRONMENT | STATE_CHANGE
    detail          NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    correlation_id  NVARCHAR(256) NOT NULL,
    created_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_presence_events PRIMARY KEY (event_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_presence_events_agent' AND object_id = OBJECT_ID(N'presence_mesh.events'))
    CREATE INDEX ix_presence_events_agent ON presence_mesh.events (agent_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_presence_events_time' AND object_id = OBJECT_ID(N'presence_mesh.events'))
    CREATE INDEX ix_presence_events_time  ON presence_mesh.events (created_at DESC);
GO

-- updated_at touch trigger (replaces the plpgsql BEFORE UPDATE function)
IF OBJECT_ID(N'presence_mesh.trg_presence_touch', N'TR') IS NOT NULL
    DROP TRIGGER presence_mesh.trg_presence_touch;
GO
CREATE TRIGGER presence_mesh.trg_presence_touch ON presence_mesh.presence
AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    IF TRIGGER_NESTLEVEL(OBJECT_ID(N'presence_mesh.trg_presence_touch')) > 1 RETURN;
    UPDATE p SET updated_at = SYSUTCDATETIME()
    FROM presence_mesh.presence p
    INNER JOIN inserted i ON p.agent_id = i.agent_id;
END;
GO
