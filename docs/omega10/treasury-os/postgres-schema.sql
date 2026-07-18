-- KoreNet Omega 10 — Treasury Operating System PostgreSQL schema
-- Owned schema: `tos`. TOS stores only its own treasury-intelligence records
-- (the signed report snapshot it produced) — never live account balances or
-- ledger state. All monetary columns are NUMERIC (exact). Idempotent.

CREATE SCHEMA IF NOT EXISTS tos;

CREATE TABLE IF NOT EXISTS tos.treasury_report (
    id                    BIGSERIAL PRIMARY KEY,
    correlation_id        UUID NOT NULL,
    generated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    base_currency         TEXT,
    total_available_base  NUMERIC(38, 2),
    lcr                   DOUBLE PRECISION,
    lcr_compliant         BOOLEAN,
    proposal_count        INTEGER,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);
CREATE INDEX IF NOT EXISTS ix_tos_report_time ON tos.treasury_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_tos_report_corr ON tos.treasury_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_tos_report_gin  ON tos.treasury_report USING GIN (report jsonb_path_ops);

-- Optional: proposal outcome ledger (populated when a proposed funding runbook
-- is executed by the runbook-executor) for funding-effectiveness analysis.
CREATE TABLE IF NOT EXISTS tos.funding_outcome (
    id             BIGSERIAL PRIMARY KEY,
    correlation_id UUID,
    runbook_id     TEXT NOT NULL,
    currency       TEXT,
    amount         NUMERIC(38, 2),
    proposed_at    TIMESTAMPTZ,
    executed_at    TIMESTAMPTZ,
    resolved       BOOLEAN,
    recorded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_tos_funding_runbook
    ON tos.funding_outcome (runbook_id, recorded_at DESC);

-- LCR trend (compliance over time) for treasury dashboards.
CREATE OR REPLACE VIEW tos.v_lcr_trend AS
SELECT
    date_trunc('hour', generated_at) AS hour,
    base_currency,
    avg(lcr)                          AS mean_lcr,
    bool_and(lcr_compliant)           AS all_compliant,
    min(lcr)                          AS min_lcr
FROM tos.treasury_report
GROUP BY 1, 2;
