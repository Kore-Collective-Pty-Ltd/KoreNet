-- KoreNet Omega 30 #34 — Liquidity Risk Intelligence
-- Append-only audit sink. Mirrors liq/persistence.py. No UPDATE/DELETE.
-- Applied automatically on startup when KORENET_PG_CONNECTION_STRING is set.
--
-- Stores only entity/currency references, Basel-proxy ratios, counts, and
-- signal labels — no account-level or customer detail.

CREATE SCHEMA IF NOT EXISTS liquidity;

CREATE TABLE IF NOT EXISTS liquidity.liq_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    position_count   INTEGER NOT NULL,
    clear            BOOLEAN NOT NULL,
    breach_count     INTEGER NOT NULL,
    at_risk_count    INTEGER NOT NULL,
    worst_severity   TEXT NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB,
    persisted_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_liq_report_generated_at
    ON liquidity.liq_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_liq_report_worst_severity
    ON liquidity.liq_report (worst_severity);

-- Append-only guard: forbid UPDATE/DELETE on the audit table.
CREATE OR REPLACE FUNCTION liquidity.liq_report_append_only()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'liquidity.liq_report is append-only (% attempted)', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_liq_report_append_only ON liquidity.liq_report;
CREATE TRIGGER trg_liq_report_append_only
    BEFORE UPDATE OR DELETE ON liquidity.liq_report
    FOR EACH ROW EXECUTE FUNCTION liquidity.liq_report_append_only();

-- Example read: recent reports with an LCR/NSFR/intraday breach (last 7 days).
--   SELECT correlation_id, generated_at, breach_count, at_risk_count
--   FROM liquidity.liq_report
--   WHERE breach_count > 0
--     AND generated_at > now() - INTERVAL '7 days'
--   ORDER BY generated_at DESC;
