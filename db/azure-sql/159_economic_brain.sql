-- 159_economic_brain.sql — Economic Brain (shadow-mode monetary reasoning) schema (Azure SQL / T-SQL).
--
-- Backing store for Tools/mcp-economic-brain-server (schema ECON_SCHEMA,
-- default `economic_brain`). Ported from
-- Tools/mcp-economic-brain-server/sql/schema.sql (PostgreSQL). Idempotent:
-- every object is guarded; safe to re-run. Never applied by the porting
-- worker — apply through the approved SQL migration process only.
--
-- GOVERNANCE: SHADOW-MODE reasoning store. It records economic observations
-- and the analyses derived from them. It NEVER executes payments, moves funds,
-- or issues bank instructions. Every analysis row is shadow_mode = 1.
--
-- Monetary values are exact DECIMAL(38,18) — the same precision/scale as the
-- PostgreSQL numeric(38,18) — never FLOAT. The server always reads them back as
-- NVARCHAR text and reproduces PostgreSQL numeric arithmetic exactly in-process.
--
-- PostgreSQL -> T-SQL mapping: uuid -> UNIQUEIDENTIFIER (NEWID()),
-- jsonb -> NVARCHAR(MAX) + ISJSON check, boolean -> BIT, bigserial -> BIGINT
-- IDENTITY, double precision -> FLOAT (confidence ratio only, not money),
-- timestamptz -> DATETIME2 (UTC via SYSUTCDATETIME(); matches the previously
-- deployed T-SQL definition), text keys -> BIN2 collation (case-sensitive).

IF SCHEMA_ID(N'economic_brain') IS NULL
    EXEC(N'CREATE SCHEMA economic_brain');
GO

-- ---------------------------------------------------------------------------
-- signals: recorded economic observations (economic memory, #44/#88)
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'economic_brain.signals', N'U') IS NULL
CREATE TABLE economic_brain.signals (
    signal_id       UNIQUEIDENTIFIER NOT NULL CONSTRAINT df_signals_signal_id DEFAULT NEWID(),
    signal_type     NVARCHAR(64)  COLLATE Latin1_General_100_BIN2 NOT NULL
                      CONSTRAINT ck_signals_type CHECK (signal_type IN (N'liquidity', N'rate', N'fx', N'volume', N'exposure', N'settlement-latency', N'spread', N'balance')),
    instrument      NVARCHAR(256) COLLATE Latin1_General_100_BIN2 NOT NULL,  -- corridor / asset / pair (e.g. "USD/ZAR", "nostro:ABSA")
    value           DECIMAL(38,18)   NOT NULL,                                -- EXACT — never float
    unit            NVARCHAR(64)     NOT NULL CONSTRAINT df_signals_unit DEFAULT N'unit',
    confidence      FLOAT            NOT NULL CONSTRAINT df_signals_confidence DEFAULT 0.5
                      CONSTRAINT ck_signals_confidence CHECK (confidence >= 0 AND confidence <= 1),
    source          NVARCHAR(128)    NOT NULL CONSTRAINT df_signals_source DEFAULT N'unknown',
    metadata        NVARCHAR(MAX)    NOT NULL CONSTRAINT df_signals_metadata DEFAULT N'{}'
                      CONSTRAINT ck_signals_metadata_json CHECK (ISJSON(metadata) = 1),
    correlation_id  NVARCHAR(256)    NOT NULL,
    observed_at     DATETIME2        NOT NULL CONSTRAINT df_signals_observed_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_signals PRIMARY KEY (signal_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_signals_type' AND object_id = OBJECT_ID(N'economic_brain.signals'))
    CREATE INDEX ix_signals_type       ON economic_brain.signals (signal_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_signals_instrument' AND object_id = OBJECT_ID(N'economic_brain.signals'))
    CREATE INDEX ix_signals_instrument ON economic_brain.signals (instrument);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_signals_observed' AND object_id = OBJECT_ID(N'economic_brain.signals'))
    CREATE INDEX ix_signals_observed   ON economic_brain.signals (observed_at DESC);
GO

-- ---------------------------------------------------------------------------
-- analyses: shadow-mode reasoning outputs (always advisory)
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'economic_brain.analyses', N'U') IS NULL
CREATE TABLE economic_brain.analyses (
    analysis_id     UNIQUEIDENTIFIER NOT NULL CONSTRAINT df_analyses_analysis_id DEFAULT NEWID(),
    analysis_type   NVARCHAR(64) COLLATE Latin1_General_100_BIN2 NOT NULL
                      CONSTRAINT ck_analyses_type CHECK (analysis_type IN (N'liquidity-forecast', N'policy-simulation', N'capital-optimization', N'corridor-reasoning')),
    inputs          NVARCHAR(MAX)    NOT NULL CONSTRAINT df_analyses_inputs DEFAULT N'{}'
                      CONSTRAINT ck_analyses_inputs_json CHECK (ISJSON(inputs) = 1),
    result          NVARCHAR(MAX)    NOT NULL CONSTRAINT df_analyses_result DEFAULT N'{}'
                      CONSTRAINT ck_analyses_result_json CHECK (ISJSON(result) = 1),
    confidence      FLOAT            NOT NULL CONSTRAINT df_analyses_confidence DEFAULT 0.5
                      CONSTRAINT ck_analyses_confidence CHECK (confidence >= 0 AND confidence <= 1),
    shadow_mode     BIT              NOT NULL CONSTRAINT df_analyses_shadow_mode DEFAULT 1
                      CONSTRAINT ck_analyses_shadow_mode CHECK (shadow_mode = 1),          -- hard invariant
    agent_id        NVARCHAR(256)    NOT NULL,
    correlation_id  NVARCHAR(256)    NOT NULL,
    causation_id    NVARCHAR(256)    NULL,
    created_at      DATETIME2        NOT NULL CONSTRAINT df_analyses_created_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_analyses PRIMARY KEY (analysis_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_analyses_type' AND object_id = OBJECT_ID(N'economic_brain.analyses'))
    CREATE INDEX ix_analyses_type ON economic_brain.analyses (analysis_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_analyses_time' AND object_id = OBJECT_ID(N'economic_brain.analyses'))
    CREATE INDEX ix_analyses_time ON economic_brain.analyses (created_at DESC);
GO

-- ---------------------------------------------------------------------------
-- policy_violations: append-only fail-closed evidence (SAFE REPLACEMENT).
-- Any attempt to drive execution through this server is recorded here.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'economic_brain.policy_violations', N'U') IS NULL
CREATE TABLE economic_brain.policy_violations (
    violation_id    BIGINT IDENTITY(1,1) NOT NULL,
    attempted_tool  NVARCHAR(256)    NOT NULL,
    reason          NVARCHAR(1024)   NOT NULL,
    detail          NVARCHAR(MAX)    NOT NULL CONSTRAINT df_violations_detail DEFAULT N'{}'
                      CONSTRAINT ck_violations_detail_json CHECK (ISJSON(detail) = 1),
    agent_id        NVARCHAR(256)    NULL,
    correlation_id  NVARCHAR(256)    NOT NULL,
    created_at      DATETIME2        NOT NULL CONSTRAINT df_violations_created_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_policy_violations PRIMARY KEY (violation_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_violations_time' AND object_id = OBJECT_ID(N'economic_brain.policy_violations'))
    CREATE INDEX ix_violations_time ON economic_brain.policy_violations (created_at DESC);
GO

-- The PostgreSQL schema documents policy_violations as append-only evidence;
-- enforce it in the database (the server only ever INSERTs).
CREATE OR ALTER TRIGGER economic_brain.trg_policy_violations_append_only
ON economic_brain.policy_violations
INSTEAD OF UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    THROW 51081, N'economic_brain.policy_violations is append-only compliance evidence: UPDATE and DELETE are forbidden.', 1;
END;
GO
