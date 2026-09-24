-- KoreNet Omega 10 — AI Compliance Mesh PostgreSQL schema
-- Owned schema: `acm`. ACM stores only its own compliance-intelligence records
-- (the signed report it produced) — never party PII beyond identifiers.
-- Idempotent.

CREATE SCHEMA IF NOT EXISTS acm;

CREATE TABLE IF NOT EXISTS acm.compliance_report (
    id                  BIGSERIAL PRIMARY KEY,
    correlation_id      UUID NOT NULL,
    generated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    overall_risk        TEXT,
    screening_hits      INTEGER,
    kyc_flagged         INTEGER,
    monitoring_alerts   INTEGER,
    overdue_obligations INTEGER,
    proposal_count      INTEGER,
    report              JSONB NOT NULL,
    lick_signature      JSONB
);
CREATE INDEX IF NOT EXISTS ix_acm_report_time ON acm.compliance_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_acm_report_corr ON acm.compliance_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_acm_report_risk ON acm.compliance_report (overall_risk, generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_acm_report_gin  ON acm.compliance_report USING GIN (report jsonb_path_ops);

-- Optional: remediation case ledger (populated when a proposed runbook opens a
-- case via the runbook-executor) for compliance workflow tracking.
CREATE TABLE IF NOT EXISTS acm.remediation_case (
    id             BIGSERIAL PRIMARY KEY,
    correlation_id UUID,
    runbook_id     TEXT NOT NULL,
    target         TEXT,
    opened_at      TIMESTAMPTZ,
    closed_at      TIMESTAMPTZ,
    resolved       BOOLEAN,
    recorded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_acm_case_runbook
    ON acm.remediation_case (runbook_id, recorded_at DESC);

-- Risk trend (overall posture over time) for compliance dashboards.
CREATE OR REPLACE VIEW acm.v_risk_trend AS
SELECT
    date_trunc('hour', generated_at) AS hour,
    overall_risk,
    count(*)                          AS reports,
    sum(screening_hits)               AS total_screening_hits,
    sum(monitoring_alerts)            AS total_alerts
FROM acm.compliance_report
GROUP BY 1, 2;
