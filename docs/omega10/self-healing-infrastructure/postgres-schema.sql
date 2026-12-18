-- KoreNet Omega 10 — Self-Healing Infrastructure PostgreSQL schema
-- Owned schema: `shi`. SHI writes ONLY its own health-intelligence records;
-- it never mutates cluster or settlement state. Idempotent.

CREATE SCHEMA IF NOT EXISTS shi;

CREATE TABLE IF NOT EXISTS shi.health_report (
    id                 BIGSERIAL PRIMARY KEY,
    correlation_id     UUID NOT NULL,
    generated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    overall_score      DOUBLE PRECISION,
    overall_state      TEXT,
    unhealthy_count    INTEGER,
    remediation_count  INTEGER,
    report             JSONB NOT NULL,
    lick_signature     JSONB
);
CREATE INDEX IF NOT EXISTS ix_shi_report_time ON shi.health_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_shi_report_corr ON shi.health_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_shi_report_gin  ON shi.health_report USING GIN (report jsonb_path_ops);

CREATE TABLE IF NOT EXISTS shi.service_health (
    id                  BIGSERIAL PRIMARY KEY,
    report_id           BIGINT REFERENCES shi.health_report(id) ON DELETE CASCADE,
    service             TEXT NOT NULL,
    namespace           TEXT,
    score               DOUBLE PRECISION,
    state               TEXT,
    crash_looping       BOOLEAN,
    requires_attention  BOOLEAN,
    generated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_shi_service ON shi.service_health (service, generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_shi_service_report ON shi.service_health (report_id);
CREATE INDEX IF NOT EXISTS ix_shi_service_attention
    ON shi.service_health (requires_attention, generated_at DESC)
    WHERE requires_attention;

-- Optional: remediation outcome ledger (populated when a proposed runbook is
-- executed by the runbook-executor) for effectiveness / MTTR analysis.
CREATE TABLE IF NOT EXISTS shi.remediation_outcome (
    id              BIGSERIAL PRIMARY KEY,
    correlation_id  UUID,
    runbook_id      TEXT NOT NULL,
    target          TEXT,
    proposed_at     TIMESTAMPTZ,
    executed_at     TIMESTAMPTZ,
    resolved        BOOLEAN,
    mttr_seconds    INTEGER,
    recorded_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_shi_remediation_runbook
    ON shi.remediation_outcome (runbook_id, recorded_at DESC);

-- Latest health per service.
CREATE OR REPLACE VIEW shi.v_latest_service_health AS
SELECT DISTINCT ON (service)
    service, namespace, score, state, crash_looping, requires_attention, generated_at
FROM shi.service_health
ORDER BY service, generated_at DESC;

-- Remediation effectiveness by runbook.
CREATE OR REPLACE VIEW shi.v_remediation_effectiveness AS
SELECT
    runbook_id,
    count(*)                                          AS attempts,
    count(*) FILTER (WHERE resolved)                  AS resolved,
    avg(mttr_seconds) FILTER (WHERE resolved)         AS avg_mttr_seconds
FROM shi.remediation_outcome
GROUP BY runbook_id;
