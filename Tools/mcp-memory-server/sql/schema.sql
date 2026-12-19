-- KoreNet Knowledge Memory Fabric — schema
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

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE SCHEMA IF NOT EXISTS memory_fabric;

-- ---------------------------------------------------------------------------
-- memories: the living memory corpus
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS memory_fabric.memories (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id                text NOT NULL,
    memory_type             text NOT NULL
                              CHECK (memory_type IN ('episodic', 'semantic', 'procedural', 'economic', 'collective')),
    content                 text NOT NULL,
    -- embedding dimensionality is set by the ingesting caller (model-specific).
    -- Nullable so text-only memories can be stored before (re-)embedding.
    embedding               vector,
    confidence              double precision NOT NULL DEFAULT 0.5
                              CHECK (confidence >= 0 AND confidence <= 1),
    access_count            bigint NOT NULL DEFAULT 0,
    reinforcement_count     bigint NOT NULL DEFAULT 0,
    tags                    text[] NOT NULL DEFAULT '{}',
    metadata                jsonb NOT NULL DEFAULT '{}'::jsonb,
    -- lineage (#50): parent memory this one was derived from.
    parent_id               uuid REFERENCES memory_fabric.memories(id) ON DELETE SET NULL,
    source_correlation_id   text,
    causation_id            text,
    -- conflict resolution (#49): a memory is never hard-deleted; it is
    -- 'forgotten' (soft) or 'superseded' by a newer, higher-confidence memory.
    status                  text NOT NULL DEFAULT 'active'
                              CHECK (status IN ('active', 'forgotten', 'superseded')),
    superseded_by           uuid REFERENCES memory_fabric.memories(id) ON DELETE SET NULL,
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    last_accessed_at        timestamptz
);

CREATE INDEX IF NOT EXISTS ix_memories_agent          ON memory_fabric.memories (agent_id);
CREATE INDEX IF NOT EXISTS ix_memories_type           ON memory_fabric.memories (memory_type);
CREATE INDEX IF NOT EXISTS ix_memories_status         ON memory_fabric.memories (status);
CREATE INDEX IF NOT EXISTS ix_memories_created        ON memory_fabric.memories (created_at DESC);
CREATE INDEX IF NOT EXISTS ix_memories_confidence     ON memory_fabric.memories (confidence DESC);
CREATE INDEX IF NOT EXISTS ix_memories_tags           ON memory_fabric.memories USING gin (tags);
CREATE INDEX IF NOT EXISTS ix_memories_parent         ON memory_fabric.memories (parent_id);
-- Approximate NN index. Rebuild with the true dimension once the corpus is
-- seeded, e.g. CREATE INDEX ... USING ivfflat (embedding vector_cosine_ops).
-- Created conditionally by ops tooling because ivfflat requires a fixed dim.

-- ---------------------------------------------------------------------------
-- memory_audit: append-only immutable anchor (#47). Every mutation writes here.
-- No UPDATE/DELETE grants should ever be issued on this table.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS memory_fabric.memory_audit (
    audit_id        bigserial PRIMARY KEY,
    memory_id       uuid,
    event_type      text NOT NULL,          -- MEMORY_STORED | MEMORY_FORGOTTEN | MEMORY_REINFORCED | MEMORY_SUPERSEDED
    agent_id        text,
    correlation_id  text NOT NULL,
    causation_id    text,
    detail          jsonb NOT NULL DEFAULT '{}'::jsonb,
    event_time      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_memory_audit_memory ON memory_fabric.memory_audit (memory_id);
CREATE INDEX IF NOT EXISTS ix_memory_audit_time   ON memory_fabric.memory_audit (event_time DESC);
CREATE INDEX IF NOT EXISTS ix_memory_audit_corr   ON memory_fabric.memory_audit (correlation_id);

-- Keep updated_at fresh on any row change.
CREATE OR REPLACE FUNCTION memory_fabric.touch_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_memories_touch ON memory_fabric.memories;
CREATE TRIGGER trg_memories_touch
    BEFORE UPDATE ON memory_fabric.memories
    FOR EACH ROW EXECUTE FUNCTION memory_fabric.touch_updated_at();
