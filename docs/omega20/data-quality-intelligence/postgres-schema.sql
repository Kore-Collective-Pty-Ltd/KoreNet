-- KoreNet Omega 20 — Data Quality Intelligence persistence schema.
-- Read-only/propose-only service; it profiles datasets from an upstream
-- source and stores only its own LICK-signed outputs (append-only audit
-- sink). Mirrors dq/persistence.py. Apply with psql or a migration runner.

CREATE SCHEMA IF NOT EXISTS dataquality;

CREATE TABLE IF NOT EXISTS dataquality.dq_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    dataset_count    INTEGER NOT NULL,
    all_healthy      BOOLEAN NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);

CREATE INDEX IF NOT EXISTS ix_dq_report_generated_at
    ON dataquality.dq_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_dq_report_all_healthy
    ON dataquality.dq_report (all_healthy);
