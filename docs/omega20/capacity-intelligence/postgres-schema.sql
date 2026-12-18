-- KoreNet Omega 20 — Capacity & Scaling Intelligence persistence schema.
-- Append-only audit sink of the capacity reports CAP produced. CAP reads
-- metrics upstream; this schema stores only its own signed outputs. Applied
-- idempotently by cap/persistence.py at startup.

CREATE SCHEMA IF NOT EXISTS capacity;

CREATE TABLE IF NOT EXISTS capacity.capacity_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    workload_count       INTEGER NOT NULL,
    node_pool_count      INTEGER NOT NULL,
    all_pools_healthy    BOOLEAN NOT NULL,
    hpa_rec_count        INTEGER NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB
);

CREATE INDEX IF NOT EXISTS ix_capacity_report_generated_at
    ON capacity.capacity_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_capacity_report_jsonb
    ON capacity.capacity_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports where at least one pool needs scaling attention.
CREATE OR REPLACE VIEW capacity.at_risk AS
SELECT correlation_id,
       generated_at,
       workload_count,
       node_pool_count,
       proposal_count
FROM capacity.capacity_report
WHERE all_pools_healthy = false
ORDER BY generated_at DESC;

COMMENT ON TABLE capacity.capacity_report IS
  'Append-only audit trail of LICK-signed capacity & scaling intelligence reports.';
COMMENT ON COLUMN capacity.capacity_report.all_pools_healthy IS
  'True only when no pool is saturated or forecast to saturate within the horizon.';
