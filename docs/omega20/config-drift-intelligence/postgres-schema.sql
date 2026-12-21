-- KoreNet Omega 20 — Config Drift Intelligence
-- Append-only audit sink. Mirrors cfg/persistence.py. No UPDATE/DELETE.
-- Applied automatically on startup when KORENET_PG_CONNECTION_STRING is set.

CREATE SCHEMA IF NOT EXISTS config_drift;

CREATE TABLE IF NOT EXISTS config_drift.cfg_report (
    report_id             TEXT PRIMARY KEY,
    correlation_id        TEXT NOT NULL,
    generated_at          TIMESTAMPTZ NOT NULL,
    resource_count        INTEGER NOT NULL,
    healthy_count         INTEGER NOT NULL,
    reconcile_stale_count INTEGER NOT NULL,
    drifted_count         INTEGER NOT NULL,
    unmanaged_count       INTEGER NOT NULL,
    worst_severity        TEXT NOT NULL,
    lick_key_id           TEXT,
    report_json           JSONB NOT NULL,
    persisted_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_cfg_report_generated_at
    ON config_drift.cfg_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_cfg_report_worst_severity
    ON config_drift.cfg_report (worst_severity);

-- Append-only guard: forbid UPDATE/DELETE on the audit table.
CREATE OR REPLACE FUNCTION config_drift.cfg_report_append_only()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'config_drift.cfg_report is append-only (% attempted)', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_cfg_report_append_only ON config_drift.cfg_report;
CREATE TRIGGER trg_cfg_report_append_only
    BEFORE UPDATE OR DELETE ON config_drift.cfg_report
    FOR EACH ROW EXECUTE FUNCTION config_drift.cfg_report_append_only();

-- Example read: most-recent reports with drift or unmanaged resources (7 days).
--   SELECT report_id, generated_at, drifted_count, unmanaged_count
--   FROM config_drift.cfg_report
--   WHERE (drifted_count > 0 OR unmanaged_count > 0)
--     AND generated_at > now() - INTERVAL '7 days'
--   ORDER BY generated_at DESC;
