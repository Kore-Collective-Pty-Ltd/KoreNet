-- KoreNet Omega 30 — Sanctions & Watchlist Screening Intelligence persistence schema.
-- Append-only audit sink of the screening reports the service produced. It reads a
-- screening snapshot upstream (or from the request body); this schema stores only
-- its own LICK-signed outputs. SHADOW-MODE: the service blocks nothing, freezes
-- nothing, files nothing. PII (raw party names/addresses) is never received or
-- stored — only party identifiers, match scores, and public watchlist labels.
-- Applied idempotently by sanc/persistence.py at startup via _CREATE_SCHEMA.
-- Persistence is optional and enabled only when KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS sanc;

-- Authoritative report sink. Column set mirrors sanc/persistence.py _INSERT and
-- the SancReport model in sanc/models.py.
CREATE TABLE IF NOT EXISTS sanc.sanc_report (
    correlation_id  UUID PRIMARY KEY,
    generated_at    TIMESTAMPTZ NOT NULL,
    party_count     INTEGER NOT NULL,
    clear           BOOLEAN NOT NULL,
    hit_count       INTEGER NOT NULL,
    review_count    INTEGER NOT NULL,
    proposal_count  INTEGER NOT NULL,
    report          JSONB NOT NULL,
    lick_signature  JSONB
);

-- Created by the service (sanc/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_sanc_report_generated_at
    ON sanc.sanc_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by sanc/persistence.py). Apply
-- these manually if you query the JSONB payload or want an alerting view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_sanc_report_jsonb
    ON sanc.sanc_report USING GIN (report jsonb_path_ops);

-- Reports with at least one HIT or REVIEW party (clear is false).
CREATE OR REPLACE VIEW sanc.flagged AS
SELECT correlation_id,
       generated_at,
       party_count,
       hit_count,
       review_count,
       proposal_count
FROM sanc.sanc_report
WHERE clear = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA sanc IS
  'Sanctions & Watchlist Screening Intelligence (Omega 30 #32) append-only audit schema (shadow-mode; no PII).';
COMMENT ON TABLE sanc.sanc_report IS
  'Append-only audit trail of LICK-signed sanctions-screening reports. Party identifiers + match scores + public watchlist labels only; no PII.';
COMMENT ON COLUMN sanc.sanc_report.correlation_id IS
  'UUID correlation id of the screening run; primary key (one row per run).';
COMMENT ON COLUMN sanc.sanc_report.generated_at IS
  'UTC timestamp the report was generated (SancReport.generatedAt).';
COMMENT ON COLUMN sanc.sanc_report.party_count IS
  'Number of screened parties in the analyzed snapshot.';
COMMENT ON COLUMN sanc.sanc_report.clear IS
  'True only when no party scored HIT or REVIEW (no watchlist match above the review threshold).';
COMMENT ON COLUMN sanc.sanc_report.hit_count IS
  'Number of parties with status HIT (confirmed match, score >= true-match threshold).';
COMMENT ON COLUMN sanc.sanc_report.review_count IS
  'Number of parties with status REVIEW (potential match, score >= potential threshold, below HIT).';
COMMENT ON COLUMN sanc.sanc_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN sanc.sanc_report.report IS
  'Full SancReport serialized by-alias as JSONB (per-party matches, scores, '
  'proposals). No PII.';
COMMENT ON COLUMN sanc.sanc_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
