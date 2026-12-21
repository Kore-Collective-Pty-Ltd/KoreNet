-- KoreNet Omega 20 — Backup & DR Readiness Intelligence persistence schema.
-- Append-only audit sink of the readiness reports DR produced. DR reads the DR
-- inventory upstream; this schema stores only its own signed outputs. Applied
-- idempotently by dr/persistence.py at startup. Inserts use
-- ON CONFLICT (correlation_id) DO NOTHING for idempotency.

CREATE SCHEMA IF NOT EXISTS drreadiness;

CREATE TABLE IF NOT EXISTS drreadiness.readiness_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    resource_count       INTEGER NOT NULL,
    all_resources_ready  BOOLEAN NOT NULL,
    failing_count        INTEGER NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB
);

CREATE INDEX IF NOT EXISTS ix_readiness_report_generated_at
    ON drreadiness.readiness_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_readiness_report_jsonb
    ON drreadiness.readiness_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports with at least one FAILING resource or not fully
-- ready (for DR review + remediation consideration).
CREATE OR REPLACE VIEW drreadiness.at_risk AS
SELECT correlation_id,
       generated_at,
       resource_count,
       all_resources_ready,
       failing_count,
       proposal_count
FROM drreadiness.readiness_report
WHERE all_resources_ready = false
   OR failing_count > 0;
