-- KoreNet Omega 20 — Data Quality Intelligence persistence schema.
-- Append-only audit sink of the data-quality reports DQ produced. DQ reads
-- dataset profiles upstream; this schema stores only its own signed outputs.
-- Applied idempotently by dq/persistence.py at startup.

CREATE SCHEMA IF NOT EXISTS dq;

CREATE TABLE IF NOT EXISTS dq.quality_report (
    correlation_id     UUID PRIMARY KEY,
    generated_at       TIMESTAMPTZ NOT NULL,
    dataset_count      INTEGER NOT NULL,
    all_healthy        BOOLEAN NOT NULL,
    stale_count        INTEGER NOT NULL,
    anomaly_count      INTEGER NOT NULL,
    drift_count        INTEGER NOT NULL,
    proposal_count     INTEGER NOT NULL,
    report             JSONB NOT NULL,
    lick_signature     JSONB
);

CREATE INDEX IF NOT EXISTS ix_dq_report_generated_at
    ON dq.quality_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_dq_report_jsonb
    ON dq.quality_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports where at least one dataset needs attention.
CREATE OR REPLACE VIEW dq.at_risk AS
SELECT correlation_id,
       generated_at,
       dataset_count,
       stale_count,
       anomaly_count,
       drift_count,
       proposal_count
FROM dq.quality_report
WHERE all_healthy = false
ORDER BY generated_at DESC;

COMMENT ON TABLE dq.quality_report IS
  'Append-only audit trail of LICK-signed data-quality intelligence reports.';
COMMENT ON COLUMN dq.quality_report.all_healthy IS
  'True only when no dataset is stale/incomplete/anomalous and no schema drift exists.';
