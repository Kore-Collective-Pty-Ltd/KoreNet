-- KoreNet Omega 10 — Settlement Intelligence Engine PostgreSQL schema
-- Owned schema: `sie`. SIE writes ONLY its own intelligence records; it never
-- writes settlement/ledger state. Idempotent (CREATE ... IF NOT EXISTS).
--
-- Apply via a migration runner with a least-privilege role that owns the `sie`
-- schema only. Connection uses Workload Identity (Entra) in production.

CREATE SCHEMA IF NOT EXISTS sie;

-- Full intelligence reports (one row per generated report).
CREATE TABLE IF NOT EXISTS sie.intelligence_report (
    id                        BIGSERIAL PRIMARY KEY,
    correlation_id            UUID NOT NULL,
    window                    TEXT NOT NULL,
    generated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    mean_certainty            DOUBLE PRECISION,
    at_risk_value             NUMERIC(38, 2),
    forecast_compliance_rate  DOUBLE PRECISION,
    forecast_breaches         INTEGER,
    total_at_risk             NUMERIC(38, 2),
    report                    JSONB NOT NULL,
    lick_signature            JSONB
);

CREATE INDEX IF NOT EXISTS ix_report_window
    ON sie.intelligence_report (window, generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_report_corr
    ON sie.intelligence_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_report_gin
    ON sie.intelligence_report USING GIN (report jsonb_path_ops);

-- Per-settlement certainty scores (one row per settlement per report), used
-- for historical trend / model-drift analysis.
CREATE TABLE IF NOT EXISTS sie.certainty_score (
    id                            BIGSERIAL PRIMARY KEY,
    report_id                     BIGINT REFERENCES sie.intelligence_report(id) ON DELETE CASCADE,
    settlement_id                 TEXT NOT NULL,
    corridor                      TEXT,
    certainty                     DOUBLE PRECISION NOT NULL,
    band                          TEXT,
    predicted_outcome             TEXT,
    predicted_completion_minutes  DOUBLE PRECISION,
    requires_attention            BOOLEAN,
    generated_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_score_settlement
    ON sie.certainty_score (settlement_id, generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_score_report
    ON sie.certainty_score (report_id);
CREATE INDEX IF NOT EXISTS ix_score_attention
    ON sie.certainty_score (requires_attention, generated_at DESC)
    WHERE requires_attention;

-- Optional: model outcome labels for supervised retraining. Populated by a
-- separate reconciliation job comparing predictions to realised outcomes.
CREATE TABLE IF NOT EXISTS sie.outcome_label (
    id              BIGSERIAL PRIMARY KEY,
    settlement_id   TEXT NOT NULL,
    predicted       TEXT,
    predicted_certainty DOUBLE PRECISION,
    realised        TEXT,                 -- COMPLETE / DELAYED / FAILED
    realised_at     TIMESTAMPTZ,
    labelled_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_label_settlement
    ON sie.outcome_label (settlement_id, labelled_at DESC);

-- Convenience view: latest score per settlement.
CREATE OR REPLACE VIEW sie.v_latest_score AS
SELECT DISTINCT ON (settlement_id)
    settlement_id, corridor, certainty, band, predicted_outcome,
    predicted_completion_minutes, requires_attention, generated_at
FROM sie.certainty_score
ORDER BY settlement_id, generated_at DESC;

-- Convenience view: model calibration (predicted vs realised) for drift checks.
CREATE OR REPLACE VIEW sie.v_calibration AS
SELECT
    date_trunc('day', labelled_at) AS day,
    predicted,
    realised,
    count(*)                        AS n,
    avg(predicted_certainty)        AS mean_predicted_certainty
FROM sie.outcome_label
GROUP BY 1, 2, 3;
