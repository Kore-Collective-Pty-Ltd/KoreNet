-- KoreNet Genesis Block 07 — canonical truth anchoring schema
-- Backing store for the Genesis MCP server. Azure SQL / SQL Server (T-SQL).
--
-- This is a KNOWLEDGE/TRUST hash chain, NOT a value ledger. It anchors the
-- provenance and integrity of memory, snapshots, and decisions. It never
-- transfers value, mints, burns, or settles anything.
--
-- Enhancements: #91 genesis knowledge anchor, #92 genesis memory root,
-- #93 immutable trust chain, #94 sovereign state snapshots,
-- #95 universal provenance layer, #96 historical consciousness graph,
-- #98 truth validation network, #99 distributed canonical memory.
--
-- sqlcmd-compatible: apply with
--   sqlcmd -S <server> -d KoreNetProd -G -i schema.sql

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'genesis_block')
    EXEC(N'CREATE SCHEMA genesis_block');
GO

-- ---------------------------------------------------------------------------
-- anchors: append-only SHA-256 hash chain (#93 immutable trust chain).
-- Each anchor's content_hash chains the previous anchor's content_hash, so any
-- tampering downstream is detectable by re-walking the chain (#98).
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'genesis_block.anchors', N'U') IS NULL
CREATE TABLE genesis_block.anchors (
    anchor_id       UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    block_height    BIGINT NOT NULL,
    anchor_type     NVARCHAR(64) NOT NULL
                      CHECK (anchor_type IN ('knowledge', 'memory-root', 'snapshot', 'decision', 'provenance', 'genesis')),
    subject_ref     NVARCHAR(512) NOT NULL,              -- external id being anchored (e.g. a memory id)
    payload_hash    NVARCHAR(128) NOT NULL,              -- sha256 of the caller payload
    prev_hash       NVARCHAR(128) NOT NULL,              -- previous anchor's content_hash
    content_hash    NVARCHAR(128) NOT NULL,              -- sha256(height|type|subject|payload_hash|prev_hash)
    agent_id        NVARCHAR(256) NOT NULL,
    correlation_id  NVARCHAR(256) NOT NULL,
    causation_id    NVARCHAR(256) NULL,
    metadata        NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    created_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_anchors PRIMARY KEY (anchor_id),
    CONSTRAINT uq_anchors_height UNIQUE (block_height),
    CONSTRAINT uq_anchors_content_hash UNIQUE (content_hash)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_anchors_type' AND object_id = OBJECT_ID(N'genesis_block.anchors'))
    CREATE INDEX ix_anchors_type    ON genesis_block.anchors (anchor_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_anchors_subject' AND object_id = OBJECT_ID(N'genesis_block.anchors'))
    CREATE INDEX ix_anchors_subject ON genesis_block.anchors (subject_ref);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_anchors_height' AND object_id = OBJECT_ID(N'genesis_block.anchors'))
    CREATE INDEX ix_anchors_height  ON genesis_block.anchors (block_height DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_anchors_corr' AND object_id = OBJECT_ID(N'genesis_block.anchors'))
    CREATE INDEX ix_anchors_corr    ON genesis_block.anchors (correlation_id);
GO

-- ---------------------------------------------------------------------------
-- snapshots: sovereign state snapshots (#94). A snapshot references the chain
-- head it was taken at, so it is provably positioned in history.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'genesis_block.snapshots', N'U') IS NULL
CREATE TABLE genesis_block.snapshots (
    snapshot_id     UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    label           NVARCHAR(256) NOT NULL,
    scope           NVARCHAR(128) NOT NULL,              -- e.g. "fleet", "memory", "economic"
    head_height     BIGINT NOT NULL,                     -- chain height at snapshot time
    head_hash       NVARCHAR(128) NOT NULL,              -- content_hash of the head anchor
    state           NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    state_hash      NVARCHAR(128) NOT NULL,              -- sha256 of state
    agent_id        NVARCHAR(256) NOT NULL,
    correlation_id  NVARCHAR(256) NOT NULL,
    created_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_snapshots PRIMARY KEY (snapshot_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_snapshots_scope' AND object_id = OBJECT_ID(N'genesis_block.snapshots'))
    CREATE INDEX ix_snapshots_scope ON genesis_block.snapshots (scope);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_snapshots_time' AND object_id = OBJECT_ID(N'genesis_block.snapshots'))
    CREATE INDEX ix_snapshots_time  ON genesis_block.snapshots (created_at DESC);
GO

-- Seed the genesis anchor (block 0) if the chain is empty. content_hash of the
-- root is sha256 over a fixed genesis string so every deployment agrees on it.
IF NOT EXISTS (SELECT 1 FROM genesis_block.anchors)
INSERT INTO genesis_block.anchors
    (block_height, anchor_type, subject_ref, payload_hash, prev_hash, content_hash, agent_id, correlation_id, metadata)
VALUES
    (0,
     'genesis',
     'GENESIS_BLOCK_07',
     LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'KORENET_GENESIS_BLOCK_07'), 2)),
     LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', ''), 2)),
     LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256',
         '0|genesis|GENESIS_BLOCK_07|' +
         LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'KORENET_GENESIS_BLOCK_07'), 2)) + '|' +
         LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', ''), 2))), 2)),
     'genesis',
     '00000000-0000-0000-0000-000000000000',
     N'{"seed": true, "block": "Genesis Block 07"}');
GO
