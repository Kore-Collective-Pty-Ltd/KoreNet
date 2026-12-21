-- KoreNet Omega 20 - Dependency & Supply-Chain Intelligence persistence schema.
-- Append-only audit sink of the supply-chain reports SCI produced. SCI reads
-- components/SBOM upstream; this schema stores only its own signed outputs.
-- The core table + index are applied idempotently by sci/persistence.py at
-- startup (see _CREATE_SCHEMA); the GIN index, view, and comments below are the
-- documented superset for the same append-only sink.

CREATE SCHEMA IF NOT EXISTS supplychain;

CREATE TABLE IF NOT EXISTS supplychain.supplychain_report (
    correlation_id          UUID PRIMARY KEY,
    generated_at            TIMESTAMPTZ NOT NULL,
    component_count         INTEGER NOT NULL,
    all_components_healthy  BOOLEAN NOT NULL,
    failing_count           INTEGER NOT NULL,
    proposal_count          INTEGER NOT NULL,
    report                  JSONB NOT NULL,
    lick_signature          JSONB
);

CREATE INDEX IF NOT EXISTS ix_supplychain_report_generated_at
    ON supplychain.supplychain_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_supplychain_report_jsonb
    ON supplychain.supplychain_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports where at least one component fails
-- (CVE ceiling breach, denied license, missing attestation, or KEV present).
CREATE OR REPLACE VIEW supplychain.at_risk AS
SELECT correlation_id,
       generated_at,
       component_count,
       failing_count,
       proposal_count
FROM supplychain.supplychain_report
WHERE all_components_healthy = false
ORDER BY generated_at DESC;

COMMENT ON TABLE supplychain.supplychain_report IS
  'Append-only audit trail of LICK-signed dependency & supply-chain intelligence reports.';
COMMENT ON COLUMN supplychain.supplychain_report.all_components_healthy IS
  'True only when every component is OK (no FAIL from CVE ceiling, denied license, KEV, or missing attestation).';
COMMENT ON COLUMN supplychain.supplychain_report.failing_count IS
  'Number of components with status FAIL in this report.';
COMMENT ON COLUMN supplychain.supplychain_report.report IS
  'Full SupplyChainReport JSON (components, sbomDiff, proposals) by camelCase alias.';
COMMENT ON COLUMN supplychain.supplychain_report.lick_signature IS
  'HMAC-SHA256 LICK signature envelope over the canonical report payload.';
