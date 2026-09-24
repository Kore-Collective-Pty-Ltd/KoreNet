-- KoreNet Omega 30 — AML / Transaction Monitoring Intelligence persistence schema.
-- Append-only audit sink of the AML reports the service produced. It reads a
-- monitoring snapshot upstream (or from the request body); this schema stores
-- only its own LICK-signed outputs. SHADOW-MODE: the service files nothing and
-- freezes nothing. PII (names/addresses) is never received or stored — only
-- account identifiers, scores, and typology labels. Applied idempotently by
-- aml/persistence.py at startup via _CREATE_SCHEMA. Persistence is optional and
-- enabled only when KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS aml;

-- Authoritative report sink. Column set mirrors aml/persistence.py _INSERT and
-- the AmlReport model in aml/models.py.
CREATE TABLE IF NOT EXISTS aml.aml_report (
    correlation_id  UUID PRIMARY KEY,
    generated_at    TIMESTAMPTZ NOT NULL,
    subject_count   INTEGER NOT NULL,
    clear           BOOLEAN NOT NULL,
    alert_count     INTEGER NOT NULL,
    monitor_count   INTEGER NOT NULL,
    proposal_count  INTEGER NOT NULL,
    report          JSONB NOT NULL,
    lick_signature  JSONB
);

-- Created by the service (aml/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_aml_report_generated_at
    ON aml.aml_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by aml/persistence.py). Apply
-- these manually if you query the JSONB payload or want an alerting view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_aml_report_jsonb
    ON aml.aml_report USING GIN (report jsonb_path_ops);

-- Reports with at least one ALERT subject (clear is false).
CREATE OR REPLACE VIEW aml.alerting AS
SELECT correlation_id,
       generated_at,
       subject_count,
       alert_count,
       monitor_count,
       proposal_count
FROM aml.aml_report
WHERE clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA aml IS
  'AML / Transaction Monitoring Intelligence (Omega 30 #31) append-only audit schema (shadow-mode; no PII).';
COMMENT ON TABLE aml.aml_report IS
  'Append-only audit trail of LICK-signed AML intelligence reports. Account identifiers + scores + typology labels only; no PII.';
COMMENT ON COLUMN aml.aml_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN aml.aml_report.generated_at IS
  'UTC timestamp the report was generated (AmlReport.generatedAt).';
COMMENT ON COLUMN aml.aml_report.subject_count IS
  'Number of monitored subjects in the analyzed snapshot.';
COMMENT ON COLUMN aml.aml_report.clear IS
  'True only when every subject scored CLEAR (no laundering typology matched).';
COMMENT ON COLUMN aml.aml_report.alert_count IS
  'Number of subjects with status ALERT (score >= alert band).';
COMMENT ON COLUMN aml.aml_report.monitor_count IS
  'Number of subjects with status MONITOR (score >= monitor band, below alert).';
COMMENT ON COLUMN aml.aml_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN aml.aml_report.report IS
  'Full AmlReport serialized by-alias as JSONB (per-subject typology hits, scores, '
  'proposals). No PII.';
COMMENT ON COLUMN aml.aml_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
