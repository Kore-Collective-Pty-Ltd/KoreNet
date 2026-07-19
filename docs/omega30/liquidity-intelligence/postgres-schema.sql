-- KoreNet Omega 30 — Liquidity Risk Intelligence persistence schema.
-- Append-only audit sink of the liquidity risk reports the service produced. It
-- reads a liquidity snapshot upstream (or from the request body); this schema
-- stores only its own LICK-signed outputs. SHADOW-MODE: the service raises no
-- funding and moves no money. Applied idempotently by liq/persistence.py at
-- startup via _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS liquidity;

-- Authoritative report sink. Column set mirrors liq/persistence.py _INSERT and
-- the LiquidityReport model in liq/models.py.
CREATE TABLE IF NOT EXISTS liquidity.liquidity_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    position_count   INTEGER NOT NULL,
    all_healthy      BOOLEAN NOT NULL,
    breach_count     INTEGER NOT NULL,
    watch_count      INTEGER NOT NULL,
    worst_lcr        TEXT NOT NULL,
    worst_nsfr       TEXT NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);

-- Created by the service (liq/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_liquidity_report_generated_at
    ON liquidity.liquidity_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by liq/persistence.py). Apply
-- these manually if you query the JSONB payload or want a breaches view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_liquidity_report_jsonb
    ON liquidity.liquidity_report USING GIN (report jsonb_path_ops);

-- Reports with at least one position not healthy (all_healthy is false).
CREATE OR REPLACE VIEW liquidity.outstanding AS
SELECT correlation_id,
       generated_at,
       position_count,
       breach_count,
       watch_count,
       worst_lcr,
       worst_nsfr,
       proposal_count
FROM liquidity.liquidity_report
WHERE all_healthy = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA liquidity IS
  'Liquidity Risk Intelligence (Omega 30 #34) append-only audit schema (shadow-mode; raises no funding).';
COMMENT ON TABLE liquidity.liquidity_report IS
  'Append-only audit trail of LICK-signed liquidity risk intelligence reports.';
COMMENT ON COLUMN liquidity.liquidity_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN liquidity.liquidity_report.generated_at IS
  'UTC timestamp the report was generated (LiquidityReport.generatedAt).';
COMMENT ON COLUMN liquidity.liquidity_report.position_count IS
  'Number of liquidity positions in the analyzed snapshot.';
COMMENT ON COLUMN liquidity.liquidity_report.all_healthy IS
  'True only when every position met all liquidity floors (no breach, no watch).';
COMMENT ON COLUMN liquidity.liquidity_report.breach_count IS
  'Number of positions BREACH (LCR/NSFR below floor or intraday headroom negative).';
COMMENT ON COLUMN liquidity.liquidity_report.watch_count IS
  'Number of positions WATCH (a ratio in the [min, warn) band or thin intraday headroom).';
COMMENT ON COLUMN liquidity.liquidity_report.worst_lcr IS
  'Smallest LCR across positions as a decimal string (or n/a if none computable).';
COMMENT ON COLUMN liquidity.liquidity_report.worst_nsfr IS
  'Smallest NSFR across positions as a decimal string (or n/a if none computable).';
COMMENT ON COLUMN liquidity.liquidity_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN liquidity.liquidity_report.report IS
  'Full LiquidityReport serialized by-alias as JSONB (per-position findings, proposals).';
COMMENT ON COLUMN liquidity.liquidity_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
