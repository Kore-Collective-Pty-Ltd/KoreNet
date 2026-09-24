-- KoreNet Omega 40 — Corridor Performance Intelligence persistence schema.
-- Append-only audit sink of the corridor performance reports the service
-- produced. It reads a corridor metrics snapshot upstream (or from the request
-- body); this schema stores only its own LICK-signed outputs. SHADOW-MODE: the
-- service executes nothing, reroutes nothing and moves no money. Applied
-- idempotently by corridor/persistence.py at startup via _CREATE_SCHEMA.
-- Persistence is optional and enabled only when KORENET_PG_CONNECTION_STRING is
-- set.
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS corridor;

-- Authoritative report sink. Column set mirrors corridor/persistence.py _INSERT
-- and the CorridorReport model in corridor/models.py.
CREATE TABLE IF NOT EXISTS corridor.corridor_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    corridor_count   INTEGER NOT NULL,
    all_healthy      BOOLEAN NOT NULL,
    degraded_count   INTEGER NOT NULL,
    failing_count    INTEGER NOT NULL,
    breach_count     INTEGER NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);

-- Created by the service (corridor/persistence.py). Supports "most recent
-- reports" queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_corridor_report_generated_at
    ON corridor.corridor_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by corridor/persistence.py).
-- Apply these manually if you query the JSONB payload or want a failing view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_corridor_report_jsonb
    ON corridor.corridor_report USING GIN (report jsonb_path_ops);

-- Reports with at least one FAILING or DEGRADED corridor (all_healthy is false).
CREATE OR REPLACE VIEW corridor.degraded AS
SELECT correlation_id,
       generated_at,
       corridor_count,
       degraded_count,
       failing_count,
       breach_count,
       proposal_count
FROM corridor.corridor_report
WHERE all_healthy = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA corridor IS
  'Corridor Performance Intelligence (Omega 40 #41) append-only audit schema (shadow-mode; executes nothing).';
COMMENT ON TABLE corridor.corridor_report IS
  'Append-only audit trail of LICK-signed corridor performance intelligence reports.';
COMMENT ON COLUMN corridor.corridor_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN corridor.corridor_report.generated_at IS
  'UTC timestamp the report was generated (CorridorReport.generatedAt).';
COMMENT ON COLUMN corridor.corridor_report.corridor_count IS
  'Number of payment corridors in the analyzed snapshot.';
COMMENT ON COLUMN corridor.corridor_report.all_healthy IS
  'True only when every corridor is HEALTHY (no DEGRADED, no FAILING).';
COMMENT ON COLUMN corridor.corridor_report.degraded_count IS
  'Number of corridors classified DEGRADED.';
COMMENT ON COLUMN corridor.corridor_report.failing_count IS
  'Number of corridors classified FAILING (SLA breach).';
COMMENT ON COLUMN corridor.corridor_report.breach_count IS
  'Number of corridors with a latency SLA breach (p95 over target).';
COMMENT ON COLUMN corridor.corridor_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN corridor.corridor_report.report IS
  'Full CorridorReport serialized by-alias as JSONB (per-corridor scores, '
  'routing recommendations, proposals).';
COMMENT ON COLUMN corridor.corridor_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
