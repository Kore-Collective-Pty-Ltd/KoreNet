-- KoreNet Omega 20 — Network Path Intelligence
-- Append-only audit persistence for LICK-signed network reports.
-- Mirrors services/omega20/network-intelligence/net/persistence.py.
-- Exact-arithmetic / no silent mutation; this store is READ + APPEND only.

CREATE SCHEMA IF NOT EXISTS network;

-- One row per produced NetworkReport (correlation_id is the report identity).
CREATE TABLE IF NOT EXISTS network.network_report (
    correlation_id     UUID        NOT NULL PRIMARY KEY,
    generated_at       TIMESTAMPTZ NOT NULL,
    path_count         INTEGER     NOT NULL,
    all_paths_healthy  BOOLEAN     NOT NULL,
    failing_count      INTEGER     NOT NULL,
    proposal_count     INTEGER     NOT NULL,
    report             JSONB       NOT NULL,
    lick_signature     JSONB       NOT NULL
);

COMMENT ON TABLE  network.network_report                   IS 'Append-only audit of LICK-signed network reports produced by omega20-network-intelligence.';
COMMENT ON COLUMN network.network_report.correlation_id    IS 'Report correlation id (primary key).';
COMMENT ON COLUMN network.network_report.generated_at      IS 'UTC timestamp the report was generated.';
COMMENT ON COLUMN network.network_report.path_count        IS 'Total number of paths classified in the report.';
COMMENT ON COLUMN network.network_report.all_paths_healthy IS 'True only when no path is FAIL.';
COMMENT ON COLUMN network.network_report.failing_count     IS 'Number of paths classified FAIL.';
COMMENT ON COLUMN network.network_report.proposal_count    IS 'Number of PROPOSE-ONLY runbook proposals attached.';
COMMENT ON COLUMN network.network_report.report            IS 'Full NetworkReport payload as JSONB.';
COMMENT ON COLUMN network.network_report.lick_signature    IS 'LICK HMAC-SHA256 signature envelope over the canonical report payload.';

-- Time-ordered reads (latest report first) — created by persistence.py.
CREATE INDEX IF NOT EXISTS ix_network_report_generated_at
    ON network.network_report (generated_at DESC);

-- Convenience GIN index for JSONB report querying (documentation-level).
CREATE INDEX IF NOT EXISTS ix_network_report_report_gin
    ON network.network_report USING GIN (report);

-- Convenience read view: the most recent unhealthy reports.
CREATE OR REPLACE VIEW network.at_risk_reports AS
SELECT correlation_id,
       generated_at,
       path_count,
       failing_count,
       proposal_count
FROM   network.network_report
WHERE  all_paths_healthy = FALSE
ORDER  BY generated_at DESC;

COMMENT ON VIEW network.at_risk_reports IS 'Most recent reports where at least one path is FAIL.';
