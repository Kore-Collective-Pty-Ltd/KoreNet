-- KoreNet Omega 30 — Liquidity Risk Intelligence persistence schema.
-- Append-only audit sink of the liquidity-risk reports the service produced. It
-- reads a liquidity snapshot upstream (or from the request body); this schema
-- stores only its own LICK-signed outputs. SHADOW-MODE: the service moves no
-- funds and reserves no liquidity. PII (names/addresses/counterparties) is never
-- received or stored — only currency codes, bucket tiers, scores, and finding
-- labels. Applied idempotently by liq/persistence.py at startup via
-- _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS liq;

-- Authoritative report sink. Column set mirrors liq/persistence.py _INSERT and
-- the LiqReport model in liq/models.py.
CREATE TABLE IF NOT EXISTS liq.liq_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    bucket_count     INTEGER NOT NULL,
    clear            BOOLEAN NOT NULL,
    alert_count      INTEGER NOT NULL,
    monitor_count    INTEGER NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);

-- Created by the service (liq/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_liq_report_generated_at
    ON liq.liq_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by liq/persistence.py). Apply
-- these manually if you query the JSONB payload or want an alerting view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_liq_report_jsonb
    ON liq.liq_report USING GIN (report jsonb_path_ops);

-- Reports with at least one ALERT bucket (clear is false).
CREATE OR REPLACE VIEW liq.alerting AS
SELECT correlation_id,
       generated_at,
       bucket_count,
       alert_count,
       monitor_count,
       proposal_count
FROM liq.liq_report
WHERE clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA liq IS
  'Liquidity Risk Intelligence (Omega 30 #34) append-only audit schema (shadow-mode; no PII).';
COMMENT ON TABLE liq.liq_report IS
  'Append-only audit trail of LICK-signed liquidity-risk intelligence reports. Currency codes + bucket tiers + scores + finding labels only; no PII.';
COMMENT ON COLUMN liq.liq_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN liq.liq_report.generated_at IS
  'UTC timestamp the report was generated (LiqReport.generatedAt).';
COMMENT ON COLUMN liq.liq_report.bucket_count IS
  'Number of currency buckets in the analyzed snapshot.';
COMMENT ON COLUMN liq.liq_report.clear IS
  'True only when every bucket scored CLEAR (no LCR/NSFR/buffer/funding-gap finding matched).';
COMMENT ON COLUMN liq.liq_report.alert_count IS
  'Number of buckets with status ALERT (score >= alert band).';
COMMENT ON COLUMN liq.liq_report.monitor_count IS
  'Number of buckets with status MONITOR (score >= monitor band, below alert).';
COMMENT ON COLUMN liq.liq_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN liq.liq_report.report IS
  'Full LiqReport serialized by-alias as JSONB (per-bucket finding hits, LCR/NSFR proxy, '
  'projected buffer, peak usage, proposals). No PII.';
COMMENT ON COLUMN liq.liq_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
