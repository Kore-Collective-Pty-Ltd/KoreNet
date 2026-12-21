-- KoreNet Omega 30 — Settlement & Payment Risk Intelligence persistence schema.
-- Append-only audit sink of the risk reports the service produced. It reads a
-- settlement snapshot upstream (or from the request body); this schema stores
-- only its own LICK-signed outputs. SHADOW-MODE: the service settles nothing and
-- moves no money. Applied idempotently by setrisk/persistence.py at startup via
-- _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS setrisk;

-- Authoritative report sink. Column set mirrors setrisk/persistence.py _INSERT
-- and the RiskReport model in setrisk/models.py.
CREATE TABLE IF NOT EXISTS setrisk.risk_report (
    correlation_id          UUID PRIMARY KEY,
    generated_at            TIMESTAMPTZ NOT NULL,
    obligation_count        INTEGER NOT NULL,
    all_clear               BOOLEAN NOT NULL,
    herstatt_count          INTEGER NOT NULL,
    cls_gap_count           INTEGER NOT NULL,
    at_risk_count           INTEGER NOT NULL,
    critical_count          INTEGER NOT NULL,
    total_herstatt_exposure NUMERIC NOT NULL,
    proposal_count          INTEGER NOT NULL,
    report                  JSONB NOT NULL,
    lick_signature          JSONB
);

-- Created by the service (setrisk/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_setrisk_report_generated_at
    ON setrisk.risk_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by setrisk/persistence.py). Apply
-- these manually if you query the JSONB payload or want an at-risk view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_setrisk_report_jsonb
    ON setrisk.risk_report USING GIN (report jsonb_path_ops);

-- Reports with at least one at-risk/critical obligation (all_clear is false).
CREATE OR REPLACE VIEW setrisk.outstanding AS
SELECT correlation_id,
       generated_at,
       obligation_count,
       herstatt_count,
       cls_gap_count,
       at_risk_count,
       critical_count,
       total_herstatt_exposure,
       proposal_count
FROM setrisk.risk_report
WHERE all_clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA setrisk IS
  'Settlement & Payment Risk Intelligence (Omega 30 #40) append-only audit schema (shadow-mode; settles nothing).';
COMMENT ON TABLE setrisk.risk_report IS
  'Append-only audit trail of LICK-signed settlement-risk intelligence reports.';
COMMENT ON COLUMN setrisk.risk_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN setrisk.risk_report.generated_at IS
  'UTC timestamp the report was generated (RiskReport.generatedAt).';
COMMENT ON COLUMN setrisk.risk_report.obligation_count IS
  'Number of pending settlement obligations in the analyzed snapshot.';
COMMENT ON COLUMN setrisk.risk_report.all_clear IS
  'True only when every obligation is OK (no Herstatt/CLS/fail risk).';
COMMENT ON COLUMN setrisk.risk_report.herstatt_count IS
  'Number of obligations exposing principal to Herstatt (non-PvP) risk.';
COMMENT ON COLUMN setrisk.risk_report.cls_gap_count IS
  'Number of CLS-eligible obligations settling outside CLS.';
COMMENT ON COLUMN setrisk.risk_report.at_risk_count IS
  'Number of obligations classified AT_RISK.';
COMMENT ON COLUMN setrisk.risk_report.critical_count IS
  'Number of obligations CRITICAL (material principal exposed or HIGH fail forecast).';
COMMENT ON COLUMN setrisk.risk_report.total_herstatt_exposure IS
  'Sum of per-obligation Herstatt principal exposure (exact NUMERIC).';
COMMENT ON COLUMN setrisk.risk_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN setrisk.risk_report.report IS
  'Full RiskReport serialized by-alias as JSONB (per-obligation risk detail, proposals).';
COMMENT ON COLUMN setrisk.risk_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
