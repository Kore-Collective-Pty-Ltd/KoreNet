-- 150_memory_fabric.sql — KoreNet Knowledge Memory Fabric on Azure SQL.
--
-- Backing store for Tools/mcp-memory-server (persistent cross-agent memory) and
-- the memory side of Tools/mcp-dream-server. Ported from the server-local
-- PostgreSQL/pgvector schema (Tools/mcp-memory-server/sql/schema.sql, retired).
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
-- Idempotent. 010_consolidated.sql may already have created
-- brain_memory_fabric.memories / memory_audit with verbatim (default-less,
-- NVARCHAR(MAX)) columns; this script reconciles that shape in place:
-- missing defaults are added, filter columns are narrowed ONLY when every
-- existing value fits, and CHECK / FOREIGN KEY constraints are added WITH
-- NOCHECK (enforced for new writes, legacy rows untouched). Nothing is dropped.
--
-- Port notes (PostgreSQL -> Azure SQL):
--   * embedding: pgvector `vector` had NO fixed dimension (set by the ingesting
--     caller), so it is stored as a JSON array in NVARCHAR(MAX) and cast to
--     VECTOR(n) at query time (n = query-embedding length) with
--     VECTOR_DISTANCE('cosine' | 'euclidean' | 'dot', ...). A row whose stored
--     dimension differs from the query fails the search, as pgvector did.
--     Azure SQL VECTOR supports at most 1998 dimensions.
--   * tags text[] -> JSON array (NVARCHAR(MAX)); metadata jsonb -> JSON text.
--   * uuid -> UNIQUEIDENTIFIER; timestamptz -> DATETIME2(6) in UTC (matches the
--     010_consolidated.sql surface); bigserial -> BIGINT + SEQUENCE default.
--   * The PostgreSQL touch_updated_at trigger is NOT recreated: the servers use
--     OUTPUT clauses (incompatible with DML triggers) and set
--     updated_at = SYSUTCDATETIME() explicitly on every UPDATE.
--   * Self-referencing FKs cannot cascade in SQL Server; ON DELETE SET NULL is
--     dropped (rows are never hard-deleted — forget/supersede are soft).
--   * The GIN index on tags and the ivfflat ANN index have no direct
--     equivalent; k-NN is an exact VECTOR_DISTANCE scan ordered with TOP (k).
--
-- Permissions: grant the server identity SELECT/INSERT/UPDATE on memories and
-- SELECT/INSERT on memory_audit. NEVER grant UPDATE/DELETE on memory_audit
-- (append-only immutable anchor, #47).

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'brain_memory_fabric')
    EXEC(N'CREATE SCHEMA [brain_memory_fabric]');
GO

-- Audit id generator (replaces bigserial). Starts above any migrated audit_id.
IF OBJECT_ID(N'brain_memory_fabric.memory_audit_seq', N'SO') IS NULL
BEGIN
    DECLARE @start BIGINT = 1;
    IF OBJECT_ID(N'brain_memory_fabric.memory_audit', N'U') IS NOT NULL
        EXEC sp_executesql
            N'SELECT @s = ISNULL(MAX(audit_id), 0) + 1 FROM brain_memory_fabric.memory_audit',
            N'@s BIGINT OUTPUT', @s = @start OUTPUT;
    DECLARE @ddl NVARCHAR(400) =
        N'CREATE SEQUENCE brain_memory_fabric.memory_audit_seq AS BIGINT START WITH '
        + CAST(@start AS NVARCHAR(20)) + N' INCREMENT BY 1 NO CYCLE';
    EXEC (@ddl);
END
GO

-- ---------------------------------------------------------------------------
-- memories: the living memory corpus
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'brain_memory_fabric.memories', N'U') IS NULL
CREATE TABLE brain_memory_fabric.memories (
    id                    UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_memories_id DEFAULT (NEWID()),
    agent_id              NVARCHAR(128)    NOT NULL,
    memory_type           NVARCHAR(32)     NOT NULL,
    content               NVARCHAR(MAX)    NOT NULL,
    -- JSON array of numbers; dimensionality is set by the ingesting caller
    -- (model-specific). Nullable so text-only memories can be stored before
    -- (re-)embedding.
    embedding             NVARCHAR(MAX)    NULL,
    confidence            FLOAT            NOT NULL CONSTRAINT DF_memories_confidence DEFAULT (0.5),
    access_count          BIGINT           NOT NULL CONSTRAINT DF_memories_access_count DEFAULT (0),
    reinforcement_count   BIGINT           NOT NULL CONSTRAINT DF_memories_reinforcement_count DEFAULT (0),
    tags                  NVARCHAR(MAX)    NOT NULL CONSTRAINT DF_memories_tags DEFAULT (N'[]'),
    metadata              NVARCHAR(MAX)    NOT NULL CONSTRAINT DF_memories_metadata DEFAULT (N'{}'),
    -- lineage (#50): parent memory this one was derived from.
    parent_id             UNIQUEIDENTIFIER NULL,
    source_correlation_id NVARCHAR(MAX)    NULL,
    causation_id          NVARCHAR(MAX)    NULL,
    -- conflict resolution (#49): a memory is never hard-deleted; it is
    -- 'forgotten' (soft) or 'superseded' by a newer, higher-confidence memory.
    status                NVARCHAR(16)     NOT NULL CONSTRAINT DF_memories_status DEFAULT (N'active'),
    superseded_by         UNIQUEIDENTIFIER NULL,
    created_at            DATETIME2(6)     NOT NULL CONSTRAINT DF_memories_created_at DEFAULT (SYSUTCDATETIME()),
    updated_at            DATETIME2(6)     NOT NULL CONSTRAINT DF_memories_updated_at DEFAULT (SYSUTCDATETIME()),
    last_accessed_at      DATETIME2(6)     NULL,
    CONSTRAINT PK_memories PRIMARY KEY (id),
    CONSTRAINT CK_memories_memory_type CHECK (memory_type IN (N'episodic', N'semantic', N'procedural', N'economic', N'collective')),
    CONSTRAINT CK_memories_confidence CHECK (confidence >= 0 AND confidence <= 1),
    CONSTRAINT CK_memories_status CHECK (status IN (N'active', N'forgotten', N'superseded')),
    CONSTRAINT CK_memories_tags_json CHECK (ISJSON(tags) = 1),
    CONSTRAINT CK_memories_metadata_json CHECK (ISJSON(metadata) = 1),
    CONSTRAINT CK_memories_embedding_json CHECK (embedding IS NULL OR ISJSON(embedding) = 1),
    CONSTRAINT FK_memories_parent FOREIGN KEY (parent_id) REFERENCES brain_memory_fabric.memories (id),
    CONSTRAINT FK_memories_superseded_by FOREIGN KEY (superseded_by) REFERENCES brain_memory_fabric.memories (id)
);
GO

-- ---------------------------------------------------------------------------
-- memory_audit: append-only immutable anchor (#47). Every mutation writes here.
-- No UPDATE/DELETE grants should ever be issued on this table.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'brain_memory_fabric.memory_audit', N'U') IS NULL
CREATE TABLE brain_memory_fabric.memory_audit (
    audit_id        BIGINT           NOT NULL CONSTRAINT DF_memory_audit_audit_id DEFAULT (NEXT VALUE FOR brain_memory_fabric.memory_audit_seq),
    memory_id       UNIQUEIDENTIFIER NULL,
    -- MEMORY_STORED | MEMORY_FORGOTTEN | MEMORY_REINFORCED | MEMORY_SUPERSEDED |
    -- MEMORY_DECAY_CYCLE | MEMORY_DISTILL_CYCLE | MEMORY_FULL_DREAM_CYCLE
    event_type      NVARCHAR(64)     NOT NULL,
    agent_id        NVARCHAR(128)    NULL,
    correlation_id  NVARCHAR(128)    NOT NULL,
    causation_id    NVARCHAR(MAX)    NULL,
    detail          NVARCHAR(MAX)    NOT NULL CONSTRAINT DF_memory_audit_detail DEFAULT (N'{}'),
    event_time      DATETIME2(6)     NOT NULL CONSTRAINT DF_memory_audit_event_time DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT PK_memory_audit PRIMARY KEY (audit_id),
    CONSTRAINT CK_memory_audit_detail_json CHECK (ISJSON(detail) = 1)
);
GO

-- ---------------------------------------------------------------------------
-- Reconcile a pre-existing (010_consolidated.sql) shape: narrow filter columns
-- to indexable sizes when every value fits. Must run before defaults/checks
-- reference these columns.
-- ---------------------------------------------------------------------------
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'agent_id' AND max_length = -1)
   AND NOT EXISTS (SELECT 1 FROM brain_memory_fabric.memories WHERE DATALENGTH(agent_id) / 2 > 128)
    ALTER TABLE brain_memory_fabric.memories ALTER COLUMN agent_id NVARCHAR(128) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'memory_type' AND max_length = -1)
   AND NOT EXISTS (SELECT 1 FROM brain_memory_fabric.memories WHERE DATALENGTH(memory_type) / 2 > 32)
    ALTER TABLE brain_memory_fabric.memories ALTER COLUMN memory_type NVARCHAR(32) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'status' AND max_length = -1)
   AND NOT EXISTS (SELECT 1 FROM brain_memory_fabric.memories WHERE DATALENGTH(status) / 2 > 16)
    ALTER TABLE brain_memory_fabric.memories ALTER COLUMN status NVARCHAR(16) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'event_type' AND max_length = -1)
   AND NOT EXISTS (SELECT 1 FROM brain_memory_fabric.memory_audit WHERE DATALENGTH(event_type) / 2 > 64)
    ALTER TABLE brain_memory_fabric.memory_audit ALTER COLUMN event_type NVARCHAR(64) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'agent_id' AND max_length = -1)
   AND NOT EXISTS (SELECT 1 FROM brain_memory_fabric.memory_audit WHERE DATALENGTH(agent_id) / 2 > 128)
    ALTER TABLE brain_memory_fabric.memory_audit ALTER COLUMN agent_id NVARCHAR(128) NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'correlation_id' AND max_length = -1)
   AND NOT EXISTS (SELECT 1 FROM brain_memory_fabric.memory_audit WHERE DATALENGTH(correlation_id) / 2 > 128)
    ALTER TABLE brain_memory_fabric.memory_audit ALTER COLUMN correlation_id NVARCHAR(128) NOT NULL;
GO

-- Missing defaults (010 created the columns without any).
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'id' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_id DEFAULT (NEWID()) FOR id;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'confidence' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_confidence DEFAULT (0.5) FOR confidence;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'access_count' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_access_count DEFAULT (0) FOR access_count;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'reinforcement_count' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_reinforcement_count DEFAULT (0) FOR reinforcement_count;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'tags' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_tags DEFAULT (N'[]') FOR tags;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'metadata' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_metadata DEFAULT (N'{}') FOR metadata;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'status' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_status DEFAULT (N'active') FOR status;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'created_at' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_created_at DEFAULT (SYSUTCDATETIME()) FOR created_at;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'updated_at' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memories ADD CONSTRAINT DF_memories_updated_at DEFAULT (SYSUTCDATETIME()) FOR updated_at;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'audit_id' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memory_audit ADD CONSTRAINT DF_memory_audit_audit_id DEFAULT (NEXT VALUE FOR brain_memory_fabric.memory_audit_seq) FOR audit_id;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'detail' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memory_audit ADD CONSTRAINT DF_memory_audit_detail DEFAULT (N'{}') FOR detail;
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'event_time' AND default_object_id = 0)
    ALTER TABLE brain_memory_fabric.memory_audit ADD CONSTRAINT DF_memory_audit_event_time DEFAULT (SYSUTCDATETIME()) FOR event_time;
GO

-- Missing CHECK / FOREIGN KEY constraints (WITH NOCHECK: enforced for new
-- writes; rows migrated from PostgreSQL already satisfied the same rules).
IF OBJECT_ID(N'brain_memory_fabric.CK_memories_memory_type', N'C') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT CK_memories_memory_type
        CHECK (memory_type IN (N'episodic', N'semantic', N'procedural', N'economic', N'collective'));
IF OBJECT_ID(N'brain_memory_fabric.CK_memories_confidence', N'C') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT CK_memories_confidence
        CHECK (confidence >= 0 AND confidence <= 1);
IF OBJECT_ID(N'brain_memory_fabric.CK_memories_status', N'C') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT CK_memories_status
        CHECK (status IN (N'active', N'forgotten', N'superseded'));
IF OBJECT_ID(N'brain_memory_fabric.CK_memories_tags_json', N'C') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT CK_memories_tags_json
        CHECK (ISJSON(tags) = 1);
IF OBJECT_ID(N'brain_memory_fabric.CK_memories_metadata_json', N'C') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT CK_memories_metadata_json
        CHECK (ISJSON(metadata) = 1);
IF OBJECT_ID(N'brain_memory_fabric.CK_memories_embedding_json', N'C') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT CK_memories_embedding_json
        CHECK (embedding IS NULL OR ISJSON(embedding) = 1);
IF OBJECT_ID(N'brain_memory_fabric.FK_memories_parent', N'F') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT FK_memories_parent
        FOREIGN KEY (parent_id) REFERENCES brain_memory_fabric.memories (id);
IF OBJECT_ID(N'brain_memory_fabric.FK_memories_superseded_by', N'F') IS NULL
    ALTER TABLE brain_memory_fabric.memories WITH NOCHECK ADD CONSTRAINT FK_memories_superseded_by
        FOREIGN KEY (superseded_by) REFERENCES brain_memory_fabric.memories (id);
IF OBJECT_ID(N'brain_memory_fabric.CK_memory_audit_detail_json', N'C') IS NULL
    ALTER TABLE brain_memory_fabric.memory_audit WITH NOCHECK ADD CONSTRAINT CK_memory_audit_detail_json
        CHECK (ISJSON(detail) = 1);
GO

-- ---------------------------------------------------------------------------
-- Indexes (created only once the key column is indexable, i.e. not MAX).
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'ix_memories_agent')
   AND EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'agent_id' AND max_length <> -1)
    CREATE INDEX ix_memories_agent ON brain_memory_fabric.memories (agent_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'ix_memories_type')
   AND EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'memory_type' AND max_length <> -1)
    CREATE INDEX ix_memories_type ON brain_memory_fabric.memories (memory_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'ix_memories_status')
   AND EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'status' AND max_length <> -1)
    CREATE INDEX ix_memories_status ON brain_memory_fabric.memories (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'ix_memories_created')
    CREATE INDEX ix_memories_created ON brain_memory_fabric.memories (created_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'ix_memories_confidence')
    CREATE INDEX ix_memories_confidence ON brain_memory_fabric.memories (confidence DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memories') AND name = N'ix_memories_parent')
    CREATE INDEX ix_memories_parent ON brain_memory_fabric.memories (parent_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'ix_memory_audit_memory')
    CREATE INDEX ix_memory_audit_memory ON brain_memory_fabric.memory_audit (memory_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'ix_memory_audit_time')
    CREATE INDEX ix_memory_audit_time ON brain_memory_fabric.memory_audit (event_time DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'ix_memory_audit_corr')
   AND EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_memory_fabric.memory_audit') AND name = N'correlation_id' AND max_length <> -1)
    CREATE INDEX ix_memory_audit_corr ON brain_memory_fabric.memory_audit (correlation_id);
GO
