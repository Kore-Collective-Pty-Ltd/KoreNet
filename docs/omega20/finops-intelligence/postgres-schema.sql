-- KoreNet Omega 20 — Platform FinOps Intelligence persistence schema.
-- Append-only audit sink of the FinOps reports FIN produced. FIN reads cost
-- data upstream; this schema stores only its own signed outputs. Applied
-- idempotently by fin/persistence.py at startup. Money is NUMERIC (exact).

CREATE SCHEMA IF NOT EXISTS finops;

CREATE TABLE IF NOT EXISTS finops.report (
    correlation_id            UUID PRIMARY KEY,
    generated_at              TIMESTAMPTZ NOT NULL,
    reporting_currency        TEXT NOT NULL,
    total_monthly_cost        NUMERIC(20,4) NOT NULL,
    potential_monthly_savings NUMERIC(20,4) NOT NULL,
    rightsizing_count         INTEGER NOT NULL,
    idle_count                INTEGER NOT NULL,
    anomaly_count             INTEGER NOT NULL,
    proposal_count            INTEGER NOT NULL,
    report                    JSONB NOT NULL,
    lick_signature            JSONB
);

CREATE INDEX IF NOT EXISTS ix_finops_report_generated_at
    ON finops.report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_finops_report_jsonb
    ON finops.report USING GIN (report jsonb_path_ops);

-- Convenience view: reports with material savings potential (for FinOps review).
CREATE OR REPLACE VIEW finops.material_savings AS
SELECT correlation_id,
       generated_at,
       reporting_currency,
       total_monthly_cost,
       potential_monthly_savings,
       proposal_count
FROM finops.report
WHERE potential_monthly_savings > 0
ORDER BY potential_monthly_savings DESC, generated_at DESC;

COMMENT ON TABLE finops.report IS
  'Append-only audit trail of LICK-signed FinOps intelligence reports.';
COMMENT ON COLUMN finops.report.potential_monthly_savings IS
  'Exact NUMERIC monthly savings estimate across all propose-only recommendations.';
