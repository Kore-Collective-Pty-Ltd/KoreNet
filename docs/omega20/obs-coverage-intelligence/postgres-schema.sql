-- KoreNet Omega 20 — Observability Coverage Intelligence persistence schema.
-- Append-only audit sink of the coverage reports OBS produced. OBS reads the
-- observability inventory upstream; this schema stores only its own signed
-- outputs. Applied idempotently by obs/persistence.py at startup. Inserts use
-- ON CONFLICT (correlation_id) DO NOTHING for idempotency.

CREATE SCHEMA IF NOT EXISTS obscoverage;

CREATE TABLE IF NOT EXISTS obscoverage.coverage_report (
    correlation_id        UUID PRIMARY KEY,
    generated_at          TIMESTAMPTZ NOT NULL,
    entity_count          INT NOT NULL,
    all_entities_covered  BOOLEAN NOT NULL,
    failing_count         INT NOT NULL,
    proposal_count        INT NOT NULL,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);

CREATE INDEX IF NOT EXISTS ix_obscoverage_report_generated_at
    ON obscoverage.coverage_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_obscoverage_report_jsonb
    ON obscoverage.coverage_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports with at least one FAILING entity or not fully
-- covered (for coverage review + remediation consideration).
CREATE OR REPLACE VIEW obscoverage.at_risk AS
SELECT correlation_id,
       generated_at,
       entity_count,
       all_entities_covered,
       failing_count,
       proposal_count
FROM obscoverage.coverage_report
WHERE all_entities_covered = false
   OR failing_count > 0;
