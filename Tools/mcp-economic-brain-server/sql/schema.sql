-- KoreNet Economic Brain — schema (Azure SQL / T-SQL)
-- Backing store for the Economic Brain MCP server.
--
-- GOVERNANCE: this is a SHADOW-MODE reasoning store. It records economic
-- observations and the analyses derived from them. It NEVER executes payments,
-- moves funds, or issues bank instructions. Every analysis row is shadow_mode.
-- Monetary values are stored as exact DECIMAL (never float).
--
-- Enhancements: #81 economic reasoning, #82 treasury AI (analysis), #83
-- settlement intelligence (analysis), #84 liquidity prediction, #85 monetary
-- policy simulation, #86 capital optimization, #87 transaction cognition,
-- #88 treasury memory graph.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'economic_brain')
    EXEC(N'CREATE SCHEMA economic_brain');
GO

-- ---------------------------------------------------------------------------
-- signals: recorded economic observations (economic memory, #44/#88)
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'economic_brain.signals', N'U') IS NULL
CREATE TABLE economic_brain.signals (
    signal_id       UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    signal_type     NVARCHAR(64) NOT NULL
                      CHECK (signal_type IN ('liquidity', 'rate', 'fx', 'volume', 'exposure', 'settlement-latency', 'spread', 'balance')),
    instrument      NVARCHAR(256) NOT NULL,             -- corridor / asset / pair (e.g. "USD/ZAR", "nostro:ABSA")
    value           DECIMAL(38,18) NOT NULL,            -- EXACT — never float
    unit            NVARCHAR(64) NOT NULL DEFAULT 'unit',
    confidence      FLOAT NOT NULL DEFAULT 0.5 CHECK (confidence >= 0 AND confidence <= 1),
    source          NVARCHAR(128) NOT NULL DEFAULT 'unknown',
    metadata        NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    correlation_id  NVARCHAR(256) NOT NULL,
    observed_at     DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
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
    analysis_id     UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    analysis_type   NVARCHAR(64) NOT NULL
                      CHECK (analysis_type IN ('liquidity-forecast', 'policy-simulation', 'capital-optimization', 'corridor-reasoning')),
    inputs          NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    result          NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    confidence      FLOAT NOT NULL DEFAULT 0.5 CHECK (confidence >= 0 AND confidence <= 1),
    shadow_mode     BIT NOT NULL DEFAULT 1 CHECK (shadow_mode = 1),           -- hard invariant
    agent_id        NVARCHAR(256) NOT NULL,
    correlation_id  NVARCHAR(256) NOT NULL,
    causation_id    NVARCHAR(256) NULL,
    created_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_analyses PRIMARY KEY (analysis_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_analyses_type' AND object_id = OBJECT_ID(N'economic_brain.analyses'))
    CREATE INDEX ix_analyses_type ON economic_brain.analyses (analysis_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_analyses_time' AND object_id = OBJECT_ID(N'economic_brain.analyses'))
    CREATE INDEX ix_analyses_time ON economic_brain.analyses (created_at DESC);
GO

-- ---------------------------------------------------------------------------
-- policy_violations: append-only fail-closed evidence (#SAFE REPLACEMENT)
-- Any attempt to drive execution through this server is recorded here.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'economic_brain.policy_violations', N'U') IS NULL
CREATE TABLE economic_brain.policy_violations (
    violation_id    BIGINT IDENTITY(1,1) NOT NULL,
    attempted_tool  NVARCHAR(256) NOT NULL,
    reason          NVARCHAR(1024) NOT NULL,
    detail          NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    agent_id        NVARCHAR(256) NULL,
    correlation_id  NVARCHAR(256) NOT NULL,
    created_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_policy_violations PRIMARY KEY (violation_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_violations_time' AND object_id = OBJECT_ID(N'economic_brain.policy_violations'))
    CREATE INDEX ix_violations_time ON economic_brain.policy_violations (created_at DESC);
GO
