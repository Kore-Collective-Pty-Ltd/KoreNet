-- KoreNet Omega 20 — Config Drift Intelligence persistence schema.
-- Append-only audit sink of the config-drift reports the service produced. It
-- reads a drift snapshot upstream (or from the request body); this schema stores
-- only its own LICK-signed outputs. Applied idempotently by cfg/persistence.py
-- at startup via _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set (Settings.persistence_enabled).
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS configdrift;

-- Authoritative report sink. Column set mirrors cfg/persistence.py _INSERT and
-- the ConfigDriftReport model in cfg/models.py.
CREATE TABLE IF NOT EXISTS configdrift.drift_report (
    correlation_id  UUID PRIMARY KEY,
    generated_at    TIMESTAMPTZ NOT NULL,
    resource_count  INTEGER NOT NULL,
    all_in_sync     BOOLEAN NOT NULL,
    critical_count  INTEGER NOT NULL,
    drifted_count   INTEGER NOT NULL,
    proposal_count  INTEGER NOT NULL,
    report          JSONB NOT NULL,
    lick_signature  JSONB
);

-- Created by the service (cfg/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_configdrift_report_generated_at
    ON configdrift.drift_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by cfg/persistence.py). Apply
-- these manually if you query the JSONB payload or want a drifted-report view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_configdrift_report_jsonb
    ON configdrift.drift_report USING GIN (report jsonb_path_ops);

-- Reports where at least one resource is not in sync (critical or drifted), i.e.
-- all_in_sync is false.
CREATE OR REPLACE VIEW configdrift.out_of_sync AS
SELECT correlation_id,
       generated_at,
       resource_count,
       critical_count,
       drifted_count,
       proposal_count
FROM configdrift.drift_report
WHERE all_in_sync = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA configdrift IS
  'Config Drift Intelligence (Omega 20 #29) append-only audit schema.';
COMMENT ON TABLE configdrift.drift_report IS
  'Append-only audit trail of LICK-signed config-drift intelligence reports.';
COMMENT ON COLUMN configdrift.drift_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN configdrift.drift_report.generated_at IS
  'UTC timestamp the report was generated (ConfigDriftReport.generatedAt).';
COMMENT ON COLUMN configdrift.drift_report.resource_count IS
  'Number of resources in the analyzed snapshot (ConfigDriftReport.resourceCount).';
COMMENT ON COLUMN configdrift.drift_report.all_in_sync IS
  'True only when every resource matched its desired configuration.';
COMMENT ON COLUMN configdrift.drift_report.critical_count IS
  'Number of resources with an immutable-key violation (status CRITICAL).';
COMMENT ON COLUMN configdrift.drift_report.drifted_count IS
  'Number of resources with non-critical drift (status DRIFTED).';
COMMENT ON COLUMN configdrift.drift_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN configdrift.drift_report.report IS
  'Full ConfigDriftReport serialized by-alias as JSONB (per-resource drift '
  'detail and proposals).';
COMMENT ON COLUMN configdrift.drift_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
