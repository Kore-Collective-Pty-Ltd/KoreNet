-- KoreNet Omega 30 â€” Market Abuse Surveillance Intelligence persistence schema.
-- Append-only audit sink of the SURV reports the service produced. It reads a
-- monitoring snapshot upstream (or from the request body); this schema stores
-- only its own LICK-signed outputs. SHADOW-MODE: the service files nothing and
-- freezes nothing. PII (names/addresses) is never received or stored â€” only
-- account identifiers, scores, and typology labels. Applied idempotently by
-- surv/persistence.py at startup via _CREATE_SCHEMA. Persistence is optional and
-- enabled only when KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS surv;

-- Authoritative report sink. Column set mirrors surv/persistence.py _INSERT and
-- the SurvReport model in surv/models.py.
CREATE TABLE IF NOT EXISTS surv.aml_report (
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

-- Created by the service (surv/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_aml_report_generated_at
    ON surv.aml_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by surv/persistence.py). Apply
-- these manually if you query the JSONB payload or want an alerting view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_aml_report_jsonb
    ON surv.aml_report USING GIN (report jsonb_path_ops);

-- Reports with at least one ALERT subject (clear is false).
CREATE OR REPLACE VIEW surv.alerting AS
SELECT correlation_id,
       generated_at,
       subject_count,
       alert_count,
       monitor_count,
       proposal_count
FROM surv.aml_report
WHERE clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA surv IS
  'Market Abuse Surveillance Intelligence (Omega 30 #31) append-only audit schema (shadow-mode; no PII).';
COMMENT ON TABLE surv.aml_report IS
  'Append-only audit trail of LICK-signed SURV intelligence reports. Account identifiers + scores + typology labels only; no PII.';
COMMENT ON COLUMN surv.aml_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN surv.aml_report.generated_at IS
  'UTC timestamp the report was generated (SurvReport.generatedAt).';
COMMENT ON COLUMN surv.aml_report.subject_count IS
  'Number of monitored subjects in the analyzed snapshot.';
COMMENT ON COLUMN surv.aml_report.clear IS
  'True only when every subject scored CLEAR (no laundering typology matched).';
COMMENT ON COLUMN surv.aml_report.alert_count IS
  'Number of subjects with status ALERT (score >= alert band).';
COMMENT ON COLUMN surv.aml_report.monitor_count IS
  'Number of subjects with status MONITOR (score >= monitor band, below alert).';
COMMENT ON COLUMN surv.aml_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN surv.aml_report.report IS
  'Full SurvReport serialized by-alias as JSONB (per-subject typology hits, scores, '
  'proposals). No PII.';
COMMENT ON COLUMN surv.aml_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
