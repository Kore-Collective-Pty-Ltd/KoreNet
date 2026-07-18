-- KoreNet Omega 20 — Incident Pattern Intelligence persistence schema.
-- Append-only audit sink of the pattern reports IPI produced. IPI reads the
-- incident history upstream; this schema stores only its own signed outputs.
-- Applied idempotently by ipi/persistence.py at startup. Inserts use
-- ON CONFLICT (correlation_id) DO NOTHING for idempotency.

CREATE SCHEMA IF NOT EXISTS incidentpattern;

CREATE TABLE IF NOT EXISTS incidentpattern.pattern_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    incident_count       INTEGER NOT NULL,
    cluster_count        INTEGER NOT NULL,
    chronic_count        INTEGER NOT NULL,
    failing_count        INTEGER NOT NULL,
    all_clusters_healthy BOOLEAN NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB
);

CREATE INDEX IF NOT EXISTS ix_pattern_report_generated_at
    ON incidentpattern.pattern_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_pattern_report_jsonb
    ON incidentpattern.pattern_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports with at least one FAILING cluster or not all
-- clusters healthy (for pattern review + remediation consideration).
CREATE OR REPLACE VIEW incidentpattern.at_risk AS
SELECT correlation_id,
       generated_at,
       incident_count,
       cluster_count,
       chronic_count,
       failing_count,
       all_clusters_healthy,
       proposal_count
FROM incidentpattern.pattern_report
WHERE all_clusters_healthy = false
   OR failing_count > 0;