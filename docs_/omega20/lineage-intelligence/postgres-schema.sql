-- KoreNet Omega 20 - Data Lineage Intelligence persistence schema.
-- Append-only audit sink of the lineage reports LIN produced. LIN reads the
-- lineage inventory upstream; this schema stores only its own signed outputs.
-- Applied idempotently by lin/persistence.py at startup. Inserts use
-- ON CONFLICT (correlation_id) DO NOTHING for idempotency. All SQL is
-- parameterised at the call site.

CREATE SCHEMA IF NOT EXISTS lineage;

CREATE TABLE IF NOT EXISTS lineage.lineage_report (
    correlation_id  UUID PRIMARY KEY,
    generated_at    TIMESTAMPTZ NOT NULL,
    asset_count     INTEGER NOT NULL,
    edge_count      INTEGER NOT NULL,
    orphan_count    INTEGER NOT NULL,
    proposal_count  INTEGER NOT NULL,
    report          JSONB NOT NULL,
    lick_signature  JSONB
);

CREATE INDEX IF NOT EXISTS ix_lineage_report_generated_at
    ON lineage.lineage_report (generated_at DESC);

-- Optional analyst convenience view (not created by lin/persistence.py):
-- reports that contain at least one orphan asset, for lineage review and
-- remediation consideration.
CREATE OR REPLACE VIEW lineage.with_orphans AS
SELECT correlation_id,
       generated_at,
       asset_count,
       edge_count,
       orphan_count,
       proposal_count
FROM lineage.lineage_report
WHERE orphan_count > 0;
