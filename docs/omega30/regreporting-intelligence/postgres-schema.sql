-- KoreNet Omega 30 — Regulatory Reporting Intelligence persistence schema.
-- Append-only audit sink of the reporting-completeness reports the service
-- produced. It reads a reporting snapshot upstream (or from the request body);
-- this schema stores only its own LICK-signed outputs. SHADOW-MODE: the service
-- files nothing and submits nothing. PII (names/addresses) is never received or
-- stored — only obligation labels, framework codes, filing identifiers,
-- jurisdictions, scores, and finding labels. Applied idempotently by
-- reg/persistence.py at startup via _CREATE_SCHEMA. Persistence is optional and
-- enabled only when KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS reg;

-- Authoritative report sink. Column set mirrors reg/persistence.py _INSERT and
-- the RegReport model in reg/models.py.
CREATE TABLE IF NOT EXISTS reg.reg_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    obligation_count INTEGER NOT NULL,
    clear            BOOLEAN NOT NULL,
    alert_count      INTEGER NOT NULL,
    monitor_count    INTEGER NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);

-- Created by the service (reg/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_reg_report_generated_at
    ON reg.reg_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by reg/persistence.py). Apply
-- these manually if you query the JSONB payload or want an alerting view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_reg_report_jsonb
    ON reg.reg_report USING GIN (report jsonb_path_ops);

-- Reports with at least one ALERT obligation (clear is false).
CREATE OR REPLACE VIEW reg.alerting AS
SELECT correlation_id,
       generated_at,
       obligation_count,
       alert_count,
       monitor_count,
       proposal_count
FROM reg.reg_report
WHERE clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA reg IS
  'Regulatory Reporting Intelligence (Omega 30 #35) append-only audit schema (shadow-mode; no PII).';
COMMENT ON TABLE reg.reg_report IS
  'Append-only audit trail of LICK-signed regulatory-reporting intelligence reports. Obligation labels + framework codes + scores + finding labels only; no PII.';
COMMENT ON COLUMN reg.reg_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN reg.reg_report.generated_at IS
  'UTC timestamp the report was generated (RegReport.generatedAt).';
COMMENT ON COLUMN reg.reg_report.obligation_count IS
  'Number of reporting obligations in the analyzed snapshot.';
COMMENT ON COLUMN reg.reg_report.clear IS
  'True only when every obligation scored CLEAR (no completeness/timeliness finding matched).';
COMMENT ON COLUMN reg.reg_report.alert_count IS
  'Number of obligations with status ALERT (score >= alert band).';
COMMENT ON COLUMN reg.reg_report.monitor_count IS
  'Number of obligations with status MONITOR (score >= monitor band, below alert).';
COMMENT ON COLUMN reg.reg_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN reg.reg_report.report IS
  'Full RegReport serialized by-alias as JSONB (per-obligation finding hits, scores, '
  'proposals). No PII.';
COMMENT ON COLUMN reg.reg_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
