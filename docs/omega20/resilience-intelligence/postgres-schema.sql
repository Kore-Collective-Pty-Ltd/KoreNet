-- KoreNet Omega 20 — Chaos / Resilience Intelligence
-- Append-only audit sink. Mirrors res2/persistence.py. No UPDATE/DELETE.
-- Applied automatically on startup when KORENET_PG_CONNECTION_STRING is set.

CREATE SCHEMA IF NOT EXISTS resilience;

CREATE TABLE IF NOT EXISTS resilience.res2_report (
    report_id                TEXT PRIMARY KEY,
    correlation_id           TEXT NOT NULL,
    generated_at             TIMESTAMPTZ NOT NULL,
    node_count               INTEGER NOT NULL,
    healthy_count            INTEGER NOT NULL,
    drill_stale_count        INTEGER NOT NULL,
    high_blast_radius_count  INTEGER NOT NULL,
    spof_count               INTEGER NOT NULL,
    worst_severity           TEXT NOT NULL,
    lick_key_id              TEXT,
    report_json              JSONB NOT NULL,
    persisted_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_res2_report_generated_at
    ON resilience.res2_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_res2_report_worst_severity
    ON resilience.res2_report (worst_severity);

-- Append-only guard: forbid UPDATE/DELETE on the audit table.
CREATE OR REPLACE FUNCTION resilience.res2_report_append_only()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'resilience.res2_report is append-only (% attempted)', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_res2_report_append_only ON resilience.res2_report;
CREATE TRIGGER trg_res2_report_append_only
    BEFORE UPDATE OR DELETE ON resilience.res2_report
    FOR EACH ROW EXECUTE FUNCTION resilience.res2_report_append_only();

-- Example read: most-recent SPOF-bearing reports (last 7 days).
--   SELECT report_id, generated_at, spof_count, high_blast_radius_count
--   FROM resilience.res2_report
--   WHERE spof_count > 0
--     AND generated_at > now() - INTERVAL '7 days'
--   ORDER BY generated_at DESC;
