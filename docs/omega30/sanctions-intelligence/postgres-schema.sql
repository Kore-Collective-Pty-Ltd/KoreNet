-- KoreNet Omega 30 — Sanctions & Watchlist Screening Intelligence
-- PostgreSQL persistence schema.
--
-- Read-only / propose-only service. This schema stores the authoritative,
-- LICK-signed sanctions screening reports for audit and replay. It never
-- stores an execution instruction and never mutates a party's status.

CREATE SCHEMA IF NOT EXISTS sanc;

-- One row per signed screening report, keyed by its correlation id.
CREATE TABLE IF NOT EXISTS sanc.screening_report (
    correlation_id     UUID PRIMARY KEY,
    generated_at       TIMESTAMPTZ NOT NULL,
    subject_count      INTEGER NOT NULL,
    all_clear          BOOLEAN NOT NULL,
    hit_count          INTEGER NOT NULL,
    review_count       INTEGER NOT NULL,
    stale_list_count   INTEGER NOT NULL,
    list_source_count  INTEGER NOT NULL,
    proposal_count     INTEGER NOT NULL,
    report             JSONB NOT NULL,
    lick_signature     JSONB,
    stored_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Most-recent-first retrieval of reports.
CREATE INDEX IF NOT EXISTS ix_sanc_report_generated_at
    ON sanc.screening_report (generated_at DESC);

-- Fast filtering to reports that carry hits or reviews (non-clear outcomes).
CREATE INDEX IF NOT EXISTS ix_sanc_report_not_clear
    ON sanc.screening_report (generated_at DESC)
    WHERE all_clear = false;

-- Convenience view: the latest non-clear reports for triage dashboards.
CREATE OR REPLACE VIEW sanc.recent_alerts AS
SELECT
    correlation_id,
    generated_at,
    subject_count,
    hit_count,
    review_count,
    stale_list_count,
    proposal_count
FROM sanc.screening_report
WHERE all_clear = false
ORDER BY generated_at DESC;
