-- KoreNet Genesis Block 07 — canonical truth anchoring schema
-- Backing store for the Genesis MCP server.
--
-- This is a KNOWLEDGE/TRUST hash chain, NOT a value ledger. It anchors the
-- provenance and integrity of memory, snapshots, and decisions. It never
-- transfers value, mints, burns, or settles anything.
--
-- Enhancements: #91 genesis knowledge anchor, #92 genesis memory root,
-- #93 immutable trust chain, #94 sovereign state snapshots,
-- #95 universal provenance layer, #96 historical consciousness graph,
-- #98 truth validation network, #99 distributed canonical memory.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE SCHEMA IF NOT EXISTS genesis_block;

-- ---------------------------------------------------------------------------
-- anchors: append-only SHA-256 hash chain (#93 immutable trust chain).
-- Each anchor's content_hash chains the previous anchor's content_hash, so any
-- tampering downstream is detectable by re-walking the chain (#98).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS genesis_block.anchors (
    anchor_id       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    block_height    bigint NOT NULL UNIQUE,
    anchor_type     text NOT NULL
                      CHECK (anchor_type IN ('knowledge', 'memory-root', 'snapshot', 'decision', 'provenance', 'genesis')),
    subject_ref     text NOT NULL,                       -- external id being anchored (e.g. a memory id)
    payload_hash    text NOT NULL,                       -- sha256 of the caller payload
    prev_hash       text NOT NULL,                       -- previous anchor's content_hash
    content_hash    text NOT NULL UNIQUE,                -- sha256(height|type|subject|payload_hash|prev_hash)
    agent_id        text NOT NULL,
    correlation_id  text NOT NULL,
    causation_id    text,
    metadata        jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_anchors_type    ON genesis_block.anchors (anchor_type);
CREATE INDEX IF NOT EXISTS ix_anchors_subject ON genesis_block.anchors (subject_ref);
CREATE INDEX IF NOT EXISTS ix_anchors_height  ON genesis_block.anchors (block_height DESC);
CREATE INDEX IF NOT EXISTS ix_anchors_corr    ON genesis_block.anchors (correlation_id);

-- ---------------------------------------------------------------------------
-- snapshots: sovereign state snapshots (#94). A snapshot references the chain
-- head it was taken at, so it is provably positioned in history.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS genesis_block.snapshots (
    snapshot_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    label           text NOT NULL,
    scope           text NOT NULL,                       -- e.g. "fleet", "memory", "economic"
    head_height     bigint NOT NULL,                     -- chain height at snapshot time
    head_hash       text NOT NULL,                       -- content_hash of the head anchor
    state           jsonb NOT NULL DEFAULT '{}'::jsonb,
    state_hash      text NOT NULL,                        -- sha256 of state
    agent_id        text NOT NULL,
    correlation_id  text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_snapshots_scope ON genesis_block.snapshots (scope);
CREATE INDEX IF NOT EXISTS ix_snapshots_time  ON genesis_block.snapshots (created_at DESC);

-- Seed the genesis anchor (block 0) if the chain is empty. content_hash of the
-- root is sha256 over a fixed genesis string so every deployment agrees on it.
INSERT INTO genesis_block.anchors
    (block_height, anchor_type, subject_ref, payload_hash, prev_hash, content_hash, agent_id, correlation_id, metadata)
SELECT
    0,
    'genesis',
    'GENESIS_BLOCK_07',
    encode(digest('KORENET_GENESIS_BLOCK_07', 'sha256'), 'hex'),
    encode(digest('', 'sha256'), 'hex'),
    encode(digest('0|genesis|GENESIS_BLOCK_07|' ||
        encode(digest('KORENET_GENESIS_BLOCK_07', 'sha256'), 'hex') || '|' ||
        encode(digest('', 'sha256'), 'hex'), 'sha256'), 'hex'),
    'genesis',
    '00000000-0000-0000-0000-000000000000',
    '{"seed": true, "block": "Genesis Block 07"}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM genesis_block.anchors);
