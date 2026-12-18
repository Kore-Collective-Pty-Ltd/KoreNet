-- KoreNet Omega 30 — Fraud Pattern Intelligence persistence schema.
-- Append-only audit sink of the fraud reports the service produced. It reads a
-- fraud snapshot upstream (or from the request body); this schema stores only
-- its own LICK-signed outputs. SHADOW-MODE: the service blocks nothing, holds
-- nothing and moves no money. Applied idempotently by fraud/persistence.py at
-- startup via _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set.
--
-- PII MINIMISATION: only account/device identifiers, scores and signal labels
-- are stored. Names, PANs and other cardholder/personal data are never received
-- or persisted by this service.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS fraud;

-- Authoritative report sink. Column set mirrors fraud/persistence.py _INSERT and
-- the FraudReport model in fraud/models.py.
CREATE TABLE IF NOT EXISTS fraud.fraud_report (
    correlation_id      UUID PRIMARY KEY,
    generated_at        TIMESTAMPTZ NOT NULL,
    subject_count       INTEGER NOT NULL,
    clear               BOOLEAN NOT NULL,
    block_review_count  INTEGER NOT NULL,
    review_count        INTEGER NOT NULL,
    proposal_count      INTEGER NOT NULL,
    report              JSONB NOT NULL,
    lick_signature      JSONB
);

-- Created by the service (fraud/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_fraud_report_generated_at
    ON fraud.fraud_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by fraud/persistence.py). Apply
-- these manually if you query the JSONB payload or want an at-risk view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_fraud_report_jsonb
    ON fraud.fraud_report USING GIN (report jsonb_path_ops);

-- Reports with at least one subject at REVIEW or BLOCK_REVIEW (clear is false).
CREATE OR REPLACE VIEW fraud.at_risk AS
SELECT correlation_id,
       generated_at,
       subject_count,
       block_review_count,
       review_count,
       proposal_count
FROM fraud.fraud_report
WHERE clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA fraud IS
  'Fraud Pattern Intelligence (Omega 30 #37) append-only audit schema (shadow-mode; blocks nothing, holds nothing). PII-minimised.';
COMMENT ON TABLE fraud.fraud_report IS
  'Append-only audit trail of LICK-signed fraud intelligence reports. No PII (names/PANs) stored.';
COMMENT ON COLUMN fraud.fraud_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN fraud.fraud_report.generated_at IS
  'UTC timestamp the report was generated (FraudReport.generatedAt).';
COMMENT ON COLUMN fraud.fraud_report.subject_count IS
  'Number of subjects (accounts) in the analyzed snapshot.';
COMMENT ON COLUMN fraud.fraud_report.clear IS
  'True only when every subject is CLEAR (no REVIEW/BLOCK_REVIEW).';
COMMENT ON COLUMN fraud.fraud_report.block_review_count IS
  'Number of subjects at BLOCK_REVIEW (highest concern; blocks nothing on its own).';
COMMENT ON COLUMN fraud.fraud_report.review_count IS
  'Number of subjects at REVIEW.';
COMMENT ON COLUMN fraud.fraud_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals in the report.';
COMMENT ON COLUMN fraud.fraud_report.report IS
  'Full LICK-signed FraudReport JSON payload (by-alias, PII-minimised).';
COMMENT ON COLUMN fraud.fraud_report.lick_signature IS
  'Detached LICK HMAC-SHA256 signature envelope over the report.';
