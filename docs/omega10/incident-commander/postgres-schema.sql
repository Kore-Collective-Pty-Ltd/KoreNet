-- KoreNet Omega 10 — Autonomous Incident Commander PostgreSQL schema
-- Owned schema: `aic`. AIC stores only its own incident-intelligence records
-- (the signed report snapshot it produced) — never live payment, settlement,
-- or ledger state. `total_value_at_risk` is NUMERIC (exact). The full signed
-- report (including its LICK signature) is preserved verbatim in the `report`
-- JSONB column. Append-only. Idempotent. Matches aic/persistence.py.

CREATE SCHEMA IF NOT EXISTS aic;

CREATE TABLE IF NOT EXISTS aic.incident_report (
    id                   BIGSERIAL PRIMARY KEY,
    correlation_id       TEXT          NOT NULL,
    generated_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
    open_count           INTEGER       NOT NULL,
    sev1_count           INTEGER       NOT NULL,
    total_value_at_risk  NUMERIC(38, 2) NOT NULL DEFAULT 0,
    report               JSONB         NOT NULL,
    created_at           TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_aic_incident_report_correlation
    ON aic.incident_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_aic_incident_report_time
    ON aic.incident_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_aic_incident_report_report_gin
    ON aic.incident_report USING GIN (report jsonb_path_ops);

-- Daily incident rollup (open + SEV1 counts and value at risk) for dashboards.
CREATE OR REPLACE VIEW aic.v_aic_incident_daily AS
SELECT
    date_trunc('day', generated_at) AS day,
    count(*)                         AS reports,
    sum(open_count)                  AS open_incidents,
    sum(sev1_count)                  AS sev1_incidents,
    max(total_value_at_risk)         AS peak_value_at_risk
FROM aic.incident_report
GROUP BY 1;
