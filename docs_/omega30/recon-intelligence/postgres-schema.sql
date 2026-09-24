-- KoreNet Omega 30 — Settlement Reconciliation Intelligence persistence schema.
-- Append-only audit sink of the reconciliation reports the service produced. It
-- reads a reconciliation snapshot upstream (or from the request body); this
-- schema stores only its own LICK-signed outputs. SHADOW-MODE: the service posts
-- no correcting entry and moves no money. Applied idempotently by
-- recon/persistence.py at startup via _CREATE_SCHEMA. Persistence is optional and
-- enabled only when KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS recon;

-- Authoritative report sink. Column set mirrors recon/persistence.py _INSERT and
-- the ReconReport model in recon/models.py.
CREATE TABLE IF NOT EXISTS recon.recon_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    account_count    INTEGER NOT NULL,
    all_reconciled   BOOLEAN NOT NULL,
    break_count      INTEGER NOT NULL,
    unmatched_count  INTEGER NOT NULL,
    critical_count   INTEGER NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);

-- Created by the service (recon/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_recon_report_generated_at
    ON recon.recon_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by recon/persistence.py). Apply
-- these manually if you query the JSONB payload or want a breaks view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_recon_report_jsonb
    ON recon.recon_report USING GIN (report jsonb_path_ops);

-- Reports with at least one break or unmatched item (all_reconciled is false).
CREATE OR REPLACE VIEW recon.outstanding AS
SELECT correlation_id,
       generated_at,
       account_count,
       break_count,
       unmatched_count,
       critical_count,
       proposal_count
FROM recon.recon_report
WHERE all_reconciled = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA recon IS
  'Settlement Reconciliation Intelligence (Omega 30 #33) append-only audit schema (shadow-mode; posts nothing).';
COMMENT ON TABLE recon.recon_report IS
  'Append-only audit trail of LICK-signed reconciliation intelligence reports.';
COMMENT ON COLUMN recon.recon_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN recon.recon_report.generated_at IS
  'UTC timestamp the report was generated (ReconReport.generatedAt).';
COMMENT ON COLUMN recon.recon_report.account_count IS
  'Number of nostro/vostro accounts in the analyzed snapshot.';
COMMENT ON COLUMN recon.recon_report.all_reconciled IS
  'True only when every account matched cleanly (no breaks, no unmatched items).';
COMMENT ON COLUMN recon.recon_report.break_count IS
  'Total number of amount/date breaks across all accounts.';
COMMENT ON COLUMN recon.recon_report.unmatched_count IS
  'Total number of unmatched items (our-book or statement) across all accounts.';
COMMENT ON COLUMN recon.recon_report.critical_count IS
  'Number of accounts CRITICAL (an unmatched item aged past the critical threshold).';
COMMENT ON COLUMN recon.recon_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN recon.recon_report.report IS
  'Full ReconReport serialized by-alias as JSONB (per-account breaks, unmatched '
  'items with aging, proposals).';
COMMENT ON COLUMN recon.recon_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
