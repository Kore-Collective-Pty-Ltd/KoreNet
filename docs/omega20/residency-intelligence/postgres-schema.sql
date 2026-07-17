-- KoreNet Omega 20 — Data Residency & Sovereignty Intelligence persistence schema.
-- Append-only audit sink of the residency reports RES produced. RES reads its
-- data-asset snapshot upstream; this schema stores only its own signed outputs.
-- Applied idempotently by res/persistence.py at startup.

CREATE SCHEMA IF NOT EXISTS residency;

CREATE TABLE IF NOT EXISTS residency.residency_report (
    correlation_id        UUID PRIMARY KEY,
    generated_at          TIMESTAMPTZ NOT NULL,
    asset_count           INTEGER NOT NULL,
    all_assets_compliant  BOOLEAN NOT NULL,
    violation_count       INTEGER NOT NULL,
    proposal_count        INTEGER NOT NULL,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);

CREATE INDEX IF NOT EXISTS ix_residency_report_generated_at
    ON residency.residency_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_residency_report_jsonb
    ON residency.residency_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports that carry at least one non-compliant asset.
CREATE OR REPLACE VIEW residency.non_compliant AS
SELECT correlation_id,
       generated_at,
       asset_count,
       violation_count,
       proposal_count
FROM residency.residency_report
WHERE all_assets_compliant = false
ORDER BY generated_at DESC;

COMMENT ON TABLE residency.residency_report IS
  'Append-only audit trail of LICK-signed data-residency & sovereignty intelligence reports.';
COMMENT ON COLUMN residency.residency_report.all_assets_compliant IS
  'True only when every scored data asset is COMPLIANT (no violations).';
COMMENT ON COLUMN residency.residency_report.violation_count IS
  'Number of assets whose status is VIOLATION (hard residency/boundary/cross-border/policy breach).';
