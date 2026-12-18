-- KoreNet Omega 20 — Release Train Intelligence persistence schema.
-- Append-only audit sink of the release-train reports REL produced. REL reads a
-- release-train snapshot upstream (or from the request body); this schema stores
-- only its own LICK-signed outputs. Applied idempotently by rel/persistence.py at
-- startup via _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set (Settings.persistence_enabled).
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS release;

-- Authoritative report sink. Column set mirrors rel/persistence.py _INSERT and
-- the ReleaseTrainReport model in rel/models.py.
CREATE TABLE IF NOT EXISTS release.train_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    train                TEXT NOT NULL,
    service_count        INTEGER NOT NULL,
    all_services_ready   BOOLEAN NOT NULL,
    blocked_count        INTEGER NOT NULL,
    collision_count      INTEGER NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB
);

-- Created by the service (rel/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_release_train_report_generated_at
    ON release.train_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by rel/persistence.py). Apply
-- these manually if you query the JSONB payload or want an at-risk view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_release_train_report_jsonb
    ON release.train_report USING GIN (report jsonb_path_ops);

-- Reports where at least one service is not ready (blocked_count > 0, a change
-- collision was detected, or the overall all_services_ready flag is false).
CREATE OR REPLACE VIEW release.at_risk AS
SELECT correlation_id,
       generated_at,
       train,
       service_count,
       blocked_count,
       collision_count,
       proposal_count
FROM release.train_report
WHERE all_services_ready = false
   OR collision_count > 0
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA release IS
  'Release Train Intelligence (Omega 20 #20) append-only audit schema.';
COMMENT ON TABLE release.train_report IS
  'Append-only audit trail of LICK-signed release-train intelligence reports.';
COMMENT ON COLUMN release.train_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN release.train_report.generated_at IS
  'UTC timestamp the report was generated (ReleaseTrainReport.generatedAt).';
COMMENT ON COLUMN release.train_report.train IS
  'Name of the analyzed release train (ReleaseTrainReport.train).';
COMMENT ON COLUMN release.train_report.service_count IS
  'Number of services in the analyzed train (ReleaseTrainReport.serviceCount).';
COMMENT ON COLUMN release.train_report.all_services_ready IS
  'True only when every service scored READY across all five dimensions.';
COMMENT ON COLUMN release.train_report.blocked_count IS
  'Number of services with status BLOCKED (ReleaseTrainReport.blockedCount).';
COMMENT ON COLUMN release.train_report.collision_count IS
  'Number of change collisions on shared interfaces (ReleaseTrainReport.collisionCount).';
COMMENT ON COLUMN release.train_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN release.train_report.report IS
  'Full ReleaseTrainReport serialized by-alias as JSONB (per-service dimension '
  'scores, collisions, proposals).';
COMMENT ON COLUMN release.train_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
