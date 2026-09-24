-- KoreNet Omega 20 — Sovereign Treasury Efficiency Intelligence persistence schema.
-- Append-only audit sink of the efficiency reports the service produced. It reads
-- a treasury snapshot upstream (or from the request body); this schema stores only
-- its own LICK-signed outputs. SHADOW-MODE: the service moves no money. Applied
-- idempotently by tei/persistence.py at startup via _CREATE_SCHEMA. Persistence is
-- optional and enabled only when KORENET_PG_CONNECTION_STRING is set
-- (Settings.persistence_enabled).
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS treasuryefficiency;

-- Authoritative report sink. Column set mirrors tei/persistence.py _INSERT and
-- the TreasuryEfficiencyReport model in tei/models.py.
CREATE TABLE IF NOT EXISTS treasuryefficiency.efficiency_report (
    correlation_id             UUID PRIMARY KEY,
    generated_at               TIMESTAMPTZ NOT NULL,
    account_count              INTEGER NOT NULL,
    corridor_count             INTEGER NOT NULL,
    all_efficient              BOOLEAN NOT NULL,
    idle_account_count         INTEGER NOT NULL,
    underyielding_count        INTEGER NOT NULL,
    inefficient_corridor_count INTEGER NOT NULL,
    proposal_count             INTEGER NOT NULL,
    report                     JSONB NOT NULL,
    lick_signature             JSONB
);

-- Created by the service (tei/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_treasuryefficiency_report_generated_at
    ON treasuryefficiency.efficiency_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by tei/persistence.py). Apply
-- these manually if you query the JSONB payload or want an inefficiency view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_treasuryefficiency_report_jsonb
    ON treasuryefficiency.efficiency_report USING GIN (report jsonb_path_ops);

-- Reports with at least one idle/under-yielding account or inefficient corridor
-- (all_efficient is false).
CREATE OR REPLACE VIEW treasuryefficiency.inefficiencies AS
SELECT correlation_id,
       generated_at,
       idle_account_count,
       underyielding_count,
       inefficient_corridor_count,
       proposal_count
FROM treasuryefficiency.efficiency_report
WHERE all_efficient = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA treasuryefficiency IS
  'Sovereign Treasury Efficiency Intelligence (Omega 20 #30) append-only audit schema.';
COMMENT ON TABLE treasuryefficiency.efficiency_report IS
  'Append-only audit trail of LICK-signed treasury-efficiency intelligence reports (shadow-mode; no money moved).';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.generated_at IS
  'UTC timestamp the report was generated (TreasuryEfficiencyReport.generatedAt).';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.account_count IS
  'Number of treasury accounts in the analyzed snapshot.';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.corridor_count IS
  'Number of settlement corridors in the analyzed snapshot.';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.all_efficient IS
  'True only when there is no idle, under-yielding, or inefficient finding.';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.idle_account_count IS
  'Number of accounts flagged IDLE (material idle cash past the idle-days threshold).';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.underyielding_count IS
  'Number of accounts flagged UNDERYIELDING (material idle cash below the yield benchmark).';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.inefficient_corridor_count IS
  'Number of corridors whose cost exceeds benchmark beyond tolerance.';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.report IS
  'Full TreasuryEfficiencyReport serialized by-alias as JSONB (per-account and '
  'per-corridor detail, idle-by-currency, proposals).';
COMMENT ON COLUMN treasuryefficiency.efficiency_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
