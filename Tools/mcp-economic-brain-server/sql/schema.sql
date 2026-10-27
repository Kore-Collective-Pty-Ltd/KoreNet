-- KoreNet Economic Brain — schema
-- Backing store for the Economic Brain MCP server.
--
-- GOVERNANCE: this is a SHADOW-MODE reasoning store. It records economic
-- observations and the analyses derived from them. It NEVER executes payments,
-- moves funds, or issues bank instructions. Every analysis row is shadow_mode.
-- Monetary values are stored as exact NUMERIC (never float).
--
-- Enhancements: #81 economic reasoning, #82 treasury AI (analysis), #83
-- settlement intelligence (analysis), #84 liquidity prediction, #85 monetary
-- policy simulation, #86 capital optimization, #87 transaction cognition,
-- #88 treasury memory graph.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE SCHEMA IF NOT EXISTS economic_brain;

-- ---------------------------------------------------------------------------
-- signals: recorded economic observations (economic memory, #44/#88)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS economic_brain.signals (
    signal_id       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    signal_type     text NOT NULL
                      CHECK (signal_type IN ('liquidity', 'rate', 'fx', 'volume', 'exposure', 'settlement-latency', 'spread', 'balance')),
    instrument      text NOT NULL,                    -- corridor / asset / pair (e.g. "USD/ZAR", "nostro:ABSA")
    value           numeric(38,18) NOT NULL,          -- EXACT — never float
    unit            text NOT NULL DEFAULT 'unit',
    confidence      double precision NOT NULL DEFAULT 0.5 CHECK (confidence >= 0 AND confidence <= 1),
    source          text NOT NULL DEFAULT 'unknown',
    metadata        jsonb NOT NULL DEFAULT '{}'::jsonb,
    correlation_id  text NOT NULL,
    observed_at     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_signals_type       ON economic_brain.signals (signal_type);
CREATE INDEX IF NOT EXISTS ix_signals_instrument ON economic_brain.signals (instrument);
CREATE INDEX IF NOT EXISTS ix_signals_observed   ON economic_brain.signals (observed_at DESC);

-- ---------------------------------------------------------------------------
-- analyses: shadow-mode reasoning outputs (always advisory)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS economic_brain.analyses (
    analysis_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_type   text NOT NULL
                      CHECK (analysis_type IN ('liquidity-forecast', 'policy-simulation', 'capital-optimization', 'corridor-reasoning')),
    inputs          jsonb NOT NULL DEFAULT '{}'::jsonb,
    result          jsonb NOT NULL DEFAULT '{}'::jsonb,
    confidence      double precision NOT NULL DEFAULT 0.5 CHECK (confidence >= 0 AND confidence <= 1),
    shadow_mode     boolean NOT NULL DEFAULT true CHECK (shadow_mode = true),  -- hard invariant
    agent_id        text NOT NULL,
    correlation_id  text NOT NULL,
    causation_id    text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_analyses_type ON economic_brain.analyses (analysis_type);
CREATE INDEX IF NOT EXISTS ix_analyses_time ON economic_brain.analyses (created_at DESC);

-- ---------------------------------------------------------------------------
-- policy_violations: append-only fail-closed evidence (#SAFE REPLACEMENT)
-- Any attempt to drive execution through this server is recorded here.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS economic_brain.policy_violations (
    violation_id    bigserial PRIMARY KEY,
    attempted_tool  text NOT NULL,
    reason          text NOT NULL,
    detail          jsonb NOT NULL DEFAULT '{}'::jsonb,
    agent_id        text,
    correlation_id  text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_violations_time ON economic_brain.policy_violations (created_at DESC);
