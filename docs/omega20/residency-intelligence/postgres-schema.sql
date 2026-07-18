-- KoreNet Omega 20 — Data Residency & Sovereignty Intelligence
-- Append-only audit sink for LICK-signed residency reports.
-- Applied automatically by res.persistence.ReportStore.start() when
-- KORENET_PG_CONNECTION_STRING is configured. This file documents the schema
-- and can be applied manually for pre-provisioning.

CREATE SCHEMA IF NOT EXISTS residency;

CREATE TABLE IF NOT EXISTS residency.residency_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    store_count          INTEGER NOT NULL,
    flow_count           INTEGER NOT NULL,
    overall_state        TEXT NOT NULL,
    conformance_score    NUMERIC NOT NULL,
    all_conformant       BOOLEAN NOT NULL,
    violation_count      INTEGER NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB
);

CREATE INDEX IF NOT EXISTS ix_residency_report_generated_at
    ON residency.residency_report (generated_at DESC);

-- Convenience view: latest report per overall state transition window.
CREATE OR REPLACE VIEW residency.v_residency_report_recent AS
SELECT
    correlation_id,
    generated_at,
    overall_state,
    conformance_score,
    store_count,
    flow_count,
    violation_count,
    proposal_count,
    all_conformant
FROM residency.residency_report
ORDER BY generated_at DESC;
