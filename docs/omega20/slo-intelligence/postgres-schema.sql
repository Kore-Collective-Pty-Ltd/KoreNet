-- KoreNet Omega 20 — SLO / Error-Budget Intelligence persistence schema.
-- Append-only audit sink of the SLO reports SLO produced. SLO reads SLI data
-- upstream; this schema stores only its own signed outputs. Applied
-- idempotently by slo/persistence.py at startup. Ratios are NUMERIC (exact).

CREATE SCHEMA IF NOT EXISTS slo;

CREATE TABLE IF NOT EXISTS slo.slo_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    slo_count            INTEGER NOT NULL,
    overall_compliant    BOOLEAN NOT NULL,
    error_budget_count   INTEGER NOT NULL,
    burn_rate_count      INTEGER NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB
);

CREATE INDEX IF NOT EXISTS ix_slo_report_generated_at
    ON slo.slo_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_slo_report_jsonb
    ON slo.slo_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports where at least one SLO is out of compliance
-- (for reliability review + release-freeze consideration).
CREATE OR REPLACE VIEW slo.at_risk AS
SELECT correlation_id,
       generated_at,
       slo_count,
       overall_compliant,
       proposal_count
FROM slo.slo_report
WHERE overall_compliant = false
ORDER BY generated_at DESC;

COMMENT ON TABLE slo.slo_report IS
  'Append-only audit trail of LICK-signed SLO / error-budget intelligence reports.';
COMMENT ON COLUMN slo.slo_report.overall_compliant IS
  'True only when every SLO in the snapshot met its objective for the window.';
