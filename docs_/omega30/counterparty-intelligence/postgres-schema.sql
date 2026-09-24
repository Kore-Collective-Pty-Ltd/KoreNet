-- KoreNet Omega 30 — Counterparty & Credit Risk Intelligence persistence schema.
-- Append-only audit sink of the Counterparty reports the service produced. It reads a
-- monitoring snapshot upstream (or from the request body); this schema stores
-- only its own LICK-signed outputs. SHADOW-MODE: the service files nothing and
-- freezes nothing. PII (names/addresses) is never received or stored — only
-- account identifiers, scores, and risk-signal labels. Applied idempotently by
-- cpty/persistence.py at startup via _CREATE_SCHEMA. Persistence is optional and
-- enabled only when KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS cpty;

-- Authoritative report sink. Column set mirrors cpty/persistence.py _INSERT and
-- the AmlReport model in cpty/models.py.
CREATE TABLE IF NOT EXISTS cpty.cpty_report (
    correlation_id  UUID PRIMARY KEY,
    generated_at    TIMESTAMPTZ NOT NULL,
    counterparty_count   INTEGER NOT NULL,
    clear           BOOLEAN NOT NULL,
    alert_count     INTEGER NOT NULL,
    monitor_count   INTEGER NOT NULL,
    proposal_count  INTEGER NOT NULL,
    report          JSONB NOT NULL,
    lick_signature  JSONB
);

-- Created by the service (cpty/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_cpty_report_generated_at
    ON cpty.cpty_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by cpty/persistence.py). Apply
-- these manually if you query the JSONB payload or want an alerting view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_cpty_report_jsonb
    ON cpty.cpty_report USING GIN (report jsonb_path_ops);

-- Reports with at least one ALERT counterparty (clear is false).
CREATE OR REPLACE VIEW cpty.alerting AS
SELECT correlation_id,
       generated_at,
       counterparty_count,
       alert_count,
       monitor_count,
       proposal_count
FROM cpty.cpty_report
WHERE clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA cpty IS
  'Counterparty & Credit Risk Intelligence (Omega 30 #31) append-only audit schema (shadow-mode; no PII).';
COMMENT ON TABLE cpty.cpty_report IS
  'Append-only audit trail of LICK-signed Counterparty intelligence reports. Account identifiers + scores + risk-signal labels only; no PII.';
COMMENT ON COLUMN cpty.cpty_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN cpty.cpty_report.generated_at IS
  'UTC timestamp the report was generated (AmlReport.generatedAt).';
COMMENT ON COLUMN cpty.cpty_report.counterparty_count IS
  'Number of monitored counterparties in the analyzed snapshot.';
COMMENT ON COLUMN cpty.cpty_report.clear IS
  'True only when every counterparty scored CLEAR (no credit-risk signal matched).';
COMMENT ON COLUMN cpty.cpty_report.alert_count IS
  'Number of counterparties with status ALERT (score >= alert band).';
COMMENT ON COLUMN cpty.cpty_report.monitor_count IS
  'Number of counterparties with status MONITOR (score >= monitor band, below alert).';
COMMENT ON COLUMN cpty.cpty_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN cpty.cpty_report.report IS
  'Full AmlReport serialized by-alias as JSONB (per-counterparty risk-signal hits, scores, '
  'proposals). No PII.';
COMMENT ON COLUMN cpty.cpty_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
