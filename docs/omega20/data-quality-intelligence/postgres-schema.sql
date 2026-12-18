-- KoreNet Omega 20 — Data Quality Intelligence persistence schema.
-- Append-only audit sink of the data-quality reports DQ produced. DQ reads a
-- quality snapshot upstream (or from the request body); this schema stores only
-- its own LICK-signed outputs. Applied idempotently by dq/persistence.py at
-- startup via _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set (Settings.persistence_enabled).
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS dataquality;

-- Authoritative report sink. Column set mirrors dq/persistence.py _INSERT and
-- the DataQualityReport model in dq/models.py.
CREATE TABLE IF NOT EXISTS dataquality.quality_report (
    correlation_id        UUID PRIMARY KEY,
    generated_at          TIMESTAMPTZ NOT NULL,
    dataset_count         INTEGER NOT NULL,
    all_datasets_healthy  BOOLEAN NOT NULL,
    failing_count         INTEGER NOT NULL,
    proposal_count        INTEGER NOT NULL,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);

-- Created by the service (dq/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_dataquality_report_generated_at
    ON dataquality.quality_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by dq/persistence.py). Apply
-- these manually if you query the JSONB payload or want a failing-report view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_dataquality_report_jsonb
    ON dataquality.quality_report USING GIN (report jsonb_path_ops);

-- Reports where at least one dataset is not healthy (failing_count > 0 or the
-- overall all_datasets_healthy flag is false).
CREATE OR REPLACE VIEW dataquality.at_risk AS
SELECT correlation_id,
       generated_at,
       dataset_count,
       failing_count,
       proposal_count
FROM dataquality.quality_report
WHERE all_datasets_healthy = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA dataquality IS
  'Data Quality Intelligence (Omega 20 #14) append-only audit schema.';
COMMENT ON TABLE dataquality.quality_report IS
  'Append-only audit trail of LICK-signed data-quality intelligence reports.';
COMMENT ON COLUMN dataquality.quality_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN dataquality.quality_report.generated_at IS
  'UTC timestamp the report was generated (DataQualityReport.generatedAt).';
COMMENT ON COLUMN dataquality.quality_report.dataset_count IS
  'Number of datasets in the analyzed snapshot (DataQualityReport.datasetCount).';
COMMENT ON COLUMN dataquality.quality_report.all_datasets_healthy IS
  'True only when every dataset scored HEALTHY across all five dimensions.';
COMMENT ON COLUMN dataquality.quality_report.failing_count IS
  'Number of datasets with status FAILING (DataQualityReport.failingCount).';
COMMENT ON COLUMN dataquality.quality_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN dataquality.quality_report.report IS
  'Full DataQualityReport serialized by-alias as JSONB (per-dataset dimension '
  'scores, schema drift, proposals).';
COMMENT ON COLUMN dataquality.quality_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
