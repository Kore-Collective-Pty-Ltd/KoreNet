-- KoreNet Omega 20 — Secret & Certificate Lifecycle Intelligence
-- Append-only audit sink. Mirrors sec/persistence.py. No UPDATE/DELETE.
-- Applied automatically on startup when KORENET_PG_CONNECTION_STRING is set.

CREATE SCHEMA IF NOT EXISTS secrets;

CREATE TABLE IF NOT EXISTS secrets.sec_report (
    report_id            TEXT PRIMARY KEY,
    correlation_id       TEXT NOT NULL,
    generated_at         TIMESTAMPTZ NOT NULL,
    item_count           INTEGER NOT NULL,
    healthy_count        INTEGER NOT NULL,
    expiring_count       INTEGER NOT NULL,
    expired_count        INTEGER NOT NULL,
    rotation_stale_count INTEGER NOT NULL,
    exposed_count        INTEGER NOT NULL,
    worst_severity       TEXT NOT NULL,
    lick_key_id          TEXT,
    report_json          JSONB NOT NULL,
    persisted_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_sec_report_generated_at
    ON secrets.sec_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_sec_report_worst_severity
    ON secrets.sec_report (worst_severity);

-- Append-only guard: forbid UPDATE/DELETE on the audit table.
CREATE OR REPLACE FUNCTION secrets.sec_report_append_only()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'secrets.sec_report is append-only (% attempted)', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sec_report_append_only ON secrets.sec_report;
CREATE TRIGGER trg_sec_report_append_only
    BEFORE UPDATE OR DELETE ON secrets.sec_report
    FOR EACH ROW EXECUTE FUNCTION secrets.sec_report_append_only();

-- Example read: most-recent CRITICAL reports (last 7 days).
--   SELECT report_id, generated_at, exposed_count, expired_count
--   FROM secrets.sec_report
--   WHERE worst_severity = 'CRITICAL'
--     AND generated_at > now() - INTERVAL '7 days'
--   ORDER BY generated_at DESC;
