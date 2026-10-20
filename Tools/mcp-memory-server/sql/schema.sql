-- KoreNet Knowledge Memory Fabric — schema (Azure SQL / T-SQL, run via sqlcmd)
-- Backing store for the Memory MCP server (persistent cross-agent memory).
--
-- Governance: this schema stores AGENT COGNITION only (episodic/semantic/
-- procedural/economic/collective memory). It MUST NOT be used to store raw
-- account numbers, secrets, tokens, or PII. It never moves value; it is a
-- knowledge substrate, not a ledger.
--
-- Design goals mapped to the program enhancements:
--   #26 agent memory persistence   #30 long-term semantic memory
--   #39 reinforcement memory       #41-45 episodic/semantic/procedural/economic/collective
--   #46 long-horizon memory        #47 immutable memory anchors (append-only audit)
--   #48 memory confidence scoring  #49 memory conflict resolution (supersede)
--   #50 memory lineage tracking (parent_id chain + audit)
--
-- Azure SQL notes (PostgreSQL port):
--   * No pgvector extension: `embedding` is an NVARCHAR(MAX) JSON array
--     ("[0.1,0.2,...]") and k-NN distance is ranked in-process by the server.
--   * `tags`/`metadata`/`detail` are NVARCHAR(MAX) JSON (ISJSON-checked).
--   * Self-referencing FKs use NO ACTION (SQL Server rejects cascade paths on
--     self-joins); memory rows are never hard-deleted anyway.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'memory_fabric')
    EXEC(N'CREATE SCHEMA memory_fabric');
GO

-- ---------------------------------------------------------------------------
-- memories: the living memory corpus
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'memory_fabric.memories', N'U') IS NULL
CREATE TABLE memory_fabric.memories (
    id                      UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    agent_id                NVARCHAR(256) NOT NULL,
    memory_type             NVARCHAR(64) NOT NULL
                              CHECK (memory_type IN ('episodic', 'semantic', 'procedural', 'economic', 'collective')),
    content                 NVARCHAR(MAX) NOT NULL,
    -- embedding dimensionality is set by the ingesting caller (model-specific).
    -- Stored as a JSON array; nullable so text-only memories can be stored
    -- before (re-)embedding.
    embedding               NVARCHAR(MAX) NULL,
    confidence              FLOAT NOT NULL DEFAULT 0.5
                              CHECK (confidence >= 0 AND confidence <= 1),
    access_count            BIGINT NOT NULL DEFAULT 0,
    reinforcement_count     BIGINT NOT NULL DEFAULT 0,
    tags                    NVARCHAR(MAX) NOT NULL DEFAULT N'[]'
                              CHECK (ISJSON(tags) = 1),
    metadata                NVARCHAR(MAX) NOT NULL DEFAULT N'{}'
                              CHECK (ISJSON(metadata) = 1),
    -- lineage (#50): parent memory this one was derived from.
    parent_id               UNIQUEIDENTIFIER NULL
                              REFERENCES memory_fabric.memories(id),
    source_correlation_id   NVARCHAR(256) NULL,
    causation_id            NVARCHAR(256) NULL,
    -- conflict resolution (#49): a memory is never hard-deleted; it is
    -- 'forgotten' (soft) or 'superseded' by a newer, higher-confidence memory.
    status                  NVARCHAR(32) NOT NULL DEFAULT 'active'
                              CHECK (status IN ('active', 'forgotten', 'superseded')),
    superseded_by           UNIQUEIDENTIFIER NULL
                              REFERENCES memory_fabric.memories(id),
    created_at              DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at              DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    last_accessed_at        DATETIME2 NULL,
    CONSTRAINT pk_memories PRIMARY KEY (id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memories_agent' AND object_id = OBJECT_ID(N'memory_fabric.memories'))
    CREATE INDEX ix_memories_agent ON memory_fabric.memories (agent_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memories_type' AND object_id = OBJECT_ID(N'memory_fabric.memories'))
    CREATE INDEX ix_memories_type ON memory_fabric.memories (memory_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memories_status' AND object_id = OBJECT_ID(N'memory_fabric.memories'))
    CREATE INDEX ix_memories_status ON memory_fabric.memories (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memories_created' AND object_id = OBJECT_ID(N'memory_fabric.memories'))
    CREATE INDEX ix_memories_created ON memory_fabric.memories (created_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memories_confidence' AND object_id = OBJECT_ID(N'memory_fabric.memories'))
    CREATE INDEX ix_memories_confidence ON memory_fabric.memories (confidence DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memories_parent' AND object_id = OBJECT_ID(N'memory_fabric.memories'))
    CREATE INDEX ix_memories_parent ON memory_fabric.memories (parent_id);
GO
-- The PG GIN index on tags has no T-SQL equivalent (tags is now a JSON array);
-- overlap filtering uses OPENJSON in the search query. An approximate-NN index
-- on embeddings likewise does not apply — distance is ranked in-process.

-- ---------------------------------------------------------------------------
-- memory_audit: append-only immutable anchor (#47). Every mutation writes here.
-- No UPDATE/DELETE grants should ever be issued on this table.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'memory_fabric.memory_audit', N'U') IS NULL
CREATE TABLE memory_fabric.memory_audit (
    audit_id        BIGINT IDENTITY(1,1) NOT NULL,
    memory_id       UNIQUEIDENTIFIER NULL,
    event_type      NVARCHAR(128) NOT NULL,   -- MEMORY_STORED | MEMORY_FORGOTTEN | MEMORY_REINFORCED | MEMORY_SUPERSEDED
    agent_id        NVARCHAR(256) NULL,
    correlation_id  NVARCHAR(256) NOT NULL,
    causation_id    NVARCHAR(256) NULL,
    detail          NVARCHAR(MAX) NOT NULL DEFAULT N'{}'
                      CHECK (ISJSON(detail) = 1),
    event_time      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_memory_audit PRIMARY KEY (audit_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memory_audit_memory' AND object_id = OBJECT_ID(N'memory_fabric.memory_audit'))
    CREATE INDEX ix_memory_audit_memory ON memory_fabric.memory_audit (memory_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memory_audit_time' AND object_id = OBJECT_ID(N'memory_fabric.memory_audit'))
    CREATE INDEX ix_memory_audit_time ON memory_fabric.memory_audit (event_time DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_memory_audit_corr' AND object_id = OBJECT_ID(N'memory_fabric.memory_audit'))
    CREATE INDEX ix_memory_audit_corr ON memory_fabric.memory_audit (correlation_id);
GO

-- Keep updated_at fresh on any row change (replaces the plpgsql BEFORE UPDATE
-- trigger; TRIGGER_NESTLEVEL guard prevents recursive self-firing).
IF OBJECT_ID(N'memory_fabric.trg_memories_touch', N'TR') IS NOT NULL
    DROP TRIGGER memory_fabric.trg_memories_touch;
GO
CREATE TRIGGER memory_fabric.trg_memories_touch
ON memory_fabric.memories
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF TRIGGER_NESTLEVEL() > 1 RETURN;
    UPDATE m SET updated_at = SYSUTCDATETIME()
    FROM memory_fabric.memories m
    JOIN inserted i ON m.id = i.id;
END;
GO
