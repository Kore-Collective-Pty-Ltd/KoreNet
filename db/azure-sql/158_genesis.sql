-- 158_genesis.sql — Genesis Block 07 canonical truth anchoring (Azure SQL / T-SQL).
--
-- Backing store for Tools/mcp-genesis-server (schema GENESIS_SCHEMA, default
-- `genesis_block`). Ported from Tools/mcp-genesis-server/sql/schema.sql
-- (PostgreSQL). Idempotent: every object is guarded; safe to re-run. Never
-- applied by the porting worker — apply through the approved SQL migration
-- process only.
--
-- This is a KNOWLEDGE/TRUST hash chain, NOT a value ledger. It anchors the
-- provenance and integrity of memory, snapshots and decisions. It never
-- transfers value, mints, burns, or settles anything.
--
-- NOTE: `brain_genesis_block` (db/azure-sql/010_consolidated.sql) is the copied
-- PostgreSQL store and is a SEPARATE evidence store. This migration does not
-- touch it and the server never silently repoints between the two.
--
-- Append-only (#93 immutable trust chain) is enforced IN THE DATABASE by
-- INSTEAD OF UPDATE, DELETE triggers that THROW. (TRUNCATE bypasses triggers:
-- the server principal must not hold ALTER on these tables.)
--
-- Hashing input is byte-identical to the PostgreSQL seed and to the server:
--   content_hash = sha256_hex(height|type|subject|payload_hash|prev_hash)
-- over ASCII/UTF-8 bytes (VARCHAR, never NVARCHAR/UTF-16).

IF SCHEMA_ID(N'genesis_block') IS NULL
    EXEC(N'CREATE SCHEMA genesis_block');
GO

-- ---------------------------------------------------------------------------
-- anchors: append-only SHA-256 hash chain.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'genesis_block.anchors', N'U') IS NULL
CREATE TABLE genesis_block.anchors (
    anchor_id       UNIQUEIDENTIFIER NOT NULL CONSTRAINT df_anchors_anchor_id DEFAULT NEWID(),
    block_height    BIGINT           NOT NULL,
    anchor_type     NVARCHAR(64)  COLLATE Latin1_General_100_BIN2 NOT NULL
                      CONSTRAINT ck_anchors_type CHECK (anchor_type IN (N'knowledge', N'memory-root', N'snapshot', N'decision', N'provenance', N'genesis')),
    subject_ref     NVARCHAR(512) COLLATE Latin1_General_100_BIN2 NOT NULL,  -- external id being anchored
    payload_hash    NVARCHAR(128)    NOT NULL,              -- sha256 of the caller payload
    prev_hash       NVARCHAR(128)    NOT NULL,              -- previous anchor's content_hash
    content_hash    NVARCHAR(128)    NOT NULL,              -- sha256(height|type|subject|payload_hash|prev_hash)
    agent_id        NVARCHAR(256)    NOT NULL,
    correlation_id  NVARCHAR(256)    NOT NULL,
    causation_id    NVARCHAR(256)    NULL,
    metadata        NVARCHAR(MAX)    NOT NULL CONSTRAINT df_anchors_metadata DEFAULT N'{}'
                      CONSTRAINT ck_anchors_metadata_json CHECK (ISJSON(metadata) = 1),
    created_at      DATETIME2        NOT NULL CONSTRAINT df_anchors_created_at DEFAULT SYSUTCDATETIME(),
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
-- snapshots: sovereign state snapshots pinned to the chain head (#94).
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'genesis_block.snapshots', N'U') IS NULL
CREATE TABLE genesis_block.snapshots (
    snapshot_id     UNIQUEIDENTIFIER NOT NULL CONSTRAINT df_snapshots_snapshot_id DEFAULT NEWID(),
    label           NVARCHAR(256)    NOT NULL,
    scope           NVARCHAR(128)    NOT NULL,              -- e.g. "fleet", "memory", "economic"
    head_height     BIGINT           NOT NULL,              -- chain height at snapshot time
    head_hash       NVARCHAR(128)    NOT NULL,              -- content_hash of the head anchor
    state           NVARCHAR(MAX)    NOT NULL CONSTRAINT df_snapshots_state DEFAULT N'{}'
                      CONSTRAINT ck_snapshots_state_json CHECK (ISJSON(state) = 1),
    state_hash      NVARCHAR(128)    NOT NULL,              -- sha256 of state
    agent_id        NVARCHAR(256)    NOT NULL,
    correlation_id  NVARCHAR(256)    NOT NULL,
    created_at      DATETIME2        NOT NULL CONSTRAINT df_snapshots_created_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_snapshots PRIMARY KEY (snapshot_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_snapshots_scope' AND object_id = OBJECT_ID(N'genesis_block.snapshots'))
    CREATE INDEX ix_snapshots_scope ON genesis_block.snapshots (scope);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_snapshots_time' AND object_id = OBJECT_ID(N'genesis_block.snapshots'))
    CREATE INDEX ix_snapshots_time  ON genesis_block.snapshots (created_at DESC);
GO

-- ---------------------------------------------------------------------------
-- Append-only enforcement: anchors and snapshots are never updated or deleted.
-- ---------------------------------------------------------------------------
CREATE OR ALTER TRIGGER genesis_block.trg_anchors_append_only
ON genesis_block.anchors
INSTEAD OF UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    THROW 51093, N'genesis_block.anchors is append-only: UPDATE and DELETE are forbidden (immutable trust chain).', 1;
END;
GO

CREATE OR ALTER TRIGGER genesis_block.trg_snapshots_append_only
ON genesis_block.snapshots
INSTEAD OF UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    THROW 51094, N'genesis_block.snapshots is append-only: UPDATE and DELETE are forbidden (sovereign state snapshots).', 1;
END;
GO

-- ---------------------------------------------------------------------------
-- Seed block 0 if the chain is empty; verify it if it already exists.
-- Literals equal the PostgreSQL seed formula (pinned by the server unit test
-- src/chain.test.ts); HASHBYTES re-derives them as a fail-closed self-check.
-- ---------------------------------------------------------------------------
DECLARE @payload_hash VARCHAR(64) = 'a156c9cfd2cf8874f8dc1624913f419fd96460dd465b9e6c38549dab9cfbff67'; -- sha256('KORENET_GENESIS_BLOCK_07')
DECLARE @prev_hash    VARCHAR(64) = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'; -- sha256('')
DECLARE @content_hash VARCHAR(64) = '39d1951f8d1bbe5bf81e1a7dca1cf4d76efc69f882f7e0e2c5b1b27a3ab03c89'; -- sha256('0|genesis|GENESIS_BLOCK_07|' + payload + '|' + prev)

IF LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', CAST('KORENET_GENESIS_BLOCK_07' AS VARCHAR(64))), 2)) <> @payload_hash
    THROW 51095, N'Genesis seed self-check failed: payload_hash formula mismatch.', 1;
IF LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', CAST('0|genesis|GENESIS_BLOCK_07|' + @payload_hash + '|' + @prev_hash AS VARCHAR(400))), 2)) <> @content_hash
    THROW 51096, N'Genesis seed self-check failed: content_hash formula mismatch.', 1;

IF NOT EXISTS (SELECT 1 FROM genesis_block.anchors)
BEGIN
    INSERT INTO genesis_block.anchors
        (block_height, anchor_type, subject_ref, payload_hash, prev_hash, content_hash, agent_id, correlation_id, metadata)
    VALUES
        (0, N'genesis', N'GENESIS_BLOCK_07', @payload_hash, @prev_hash, @content_hash,
         N'genesis', N'00000000-0000-0000-0000-000000000000', N'{"seed": true, "block": "Genesis Block 07"}');
END
ELSE IF NOT EXISTS (
    SELECT 1 FROM genesis_block.anchors
    WHERE block_height = 0 AND anchor_type = N'genesis' AND subject_ref = N'GENESIS_BLOCK_07'
      AND payload_hash = @payload_hash AND prev_hash = @prev_hash AND content_hash = @content_hash)
    THROW 51097, N'genesis_block.anchors is non-empty but block 0 is not the canonical Genesis Block 07 seed (fail-closed).', 1;
GO
