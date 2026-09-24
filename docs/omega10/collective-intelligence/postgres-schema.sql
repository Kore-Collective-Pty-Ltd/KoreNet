-- KoreNet Omega 10 — Cross-Agent Collective Intelligence persistence schema.
-- Append-only audit sink of the collective reports CCI produced. CCI reads
-- fleet cognition upstream; this schema stores only its own signed outputs.
-- Applied idempotently by cci/persistence.py at startup.

CREATE SCHEMA IF NOT EXISTS cci;

-- Each authoritative CollectiveReport, keyed by its correlationId.
CREATE TABLE IF NOT EXISTS cci.collective_report (
    correlation_id     UUID PRIMARY KEY,
    generated_at       TIMESTAMPTZ NOT NULL,
    overall_confidence NUMERIC(6,5) NOT NULL,
    consensus_count    INTEGER NOT NULL,
    cluster_count      INTEGER NOT NULL,
    route_count        INTEGER NOT NULL,
    proposal_count     INTEGER NOT NULL,
    report             JSONB NOT NULL,
    lick_signature     JSONB
);

CREATE INDEX IF NOT EXISTS ix_cci_report_generated_at
    ON cci.collective_report (generated_at DESC);

-- GIN index for querying individual consensus topics inside the JSONB report.
CREATE INDEX IF NOT EXISTS ix_cci_report_jsonb
    ON cci.collective_report USING GIN (report jsonb_path_ops);

-- Optional convenience view: reports whose overall confidence fell below the
-- consensus floor (candidates for human escalation review).
CREATE OR REPLACE VIEW cci.low_confidence_reports AS
SELECT correlation_id,
       generated_at,
       overall_confidence,
       proposal_count
FROM cci.collective_report
WHERE overall_confidence < 0.66
ORDER BY generated_at DESC;

COMMENT ON TABLE cci.collective_report IS
  'Append-only audit trail of LICK-signed collective intelligence reports.';
COMMENT ON COLUMN cci.collective_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report payload.';
