-- KoreNet Omega 10 — Autonomous Software Factory persistence schema.
-- Append-only audit sink of the factory reports ASF produced. ASF reads
-- delivery data upstream; this schema stores only its own signed outputs.
-- Applied idempotently by asf/persistence.py at startup.

CREATE SCHEMA IF NOT EXISTS asf;

CREATE TABLE IF NOT EXISTS asf.factory_report (
    correlation_id          UUID PRIMARY KEY,
    generated_at            TIMESTAMPTZ NOT NULL,
    overall_delivery_health NUMERIC(6,5) NOT NULL,
    pipeline_count          INTEGER NOT NULL,
    flaky_count             INTEGER NOT NULL,
    pr_risk_count           INTEGER NOT NULL,
    proposal_count          INTEGER NOT NULL,
    dora_overall_band       TEXT,
    report                  JSONB NOT NULL,
    lick_signature          JSONB
);

CREATE INDEX IF NOT EXISTS ix_asf_report_generated_at
    ON asf.factory_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_asf_report_jsonb
    ON asf.factory_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports whose DORA overall band is LOW or MEDIUM
-- (delivery-performance improvement candidates).
CREATE OR REPLACE VIEW asf.underperforming_reports AS
SELECT correlation_id,
       generated_at,
       overall_delivery_health,
       dora_overall_band,
       proposal_count
FROM asf.factory_report
WHERE dora_overall_band IN ('LOW', 'MEDIUM')
ORDER BY generated_at DESC;

COMMENT ON TABLE asf.factory_report IS
  'Append-only audit trail of LICK-signed software-delivery factory reports.';
COMMENT ON COLUMN asf.factory_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report payload.';
