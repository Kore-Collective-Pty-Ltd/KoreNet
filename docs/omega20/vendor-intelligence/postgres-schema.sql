-- KoreNet Omega 20 — Licensing & Vendor Spend Intelligence persistence schema.
-- Append-only audit sink of the vendor-spend reports VEN produced. VEN reads a
-- spend snapshot upstream (or from the request body); this schema stores only
-- its own LICK-signed outputs. Applied idempotently by ven/persistence.py at
-- startup via _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set (Settings.persistence_enabled).
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS vendorspend;

-- Authoritative report sink. Column set mirrors ven/persistence.py _INSERT and
-- the VendorSpendReport model in ven/models.py.
CREATE TABLE IF NOT EXISTS vendorspend.spend_report (
    correlation_id        UUID PRIMARY KEY,
    generated_at          TIMESTAMPTZ NOT NULL,
    license_count         INTEGER NOT NULL,
    all_licenses_healthy  BOOLEAN NOT NULL,
    failing_count         INTEGER NOT NULL,
    proposal_count        INTEGER NOT NULL,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);

-- Created by the service (ven/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_vendorspend_report_generated_at
    ON vendorspend.spend_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by ven/persistence.py). Apply
-- these manually if you query the JSONB payload or want a failing-report view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_vendorspend_report_jsonb
    ON vendorspend.spend_report USING GIN (report jsonb_path_ops);

-- Reports where at least one license is not healthy (failing_count > 0 or the
-- overall all_licenses_healthy flag is false).
CREATE OR REPLACE VIEW vendorspend.at_risk AS
SELECT correlation_id,
       generated_at,
       license_count,
       failing_count,
       proposal_count
FROM vendorspend.spend_report
WHERE all_licenses_healthy = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA vendorspend IS
  'Licensing & Vendor Spend Intelligence (Omega 20 #26) append-only audit schema.';
COMMENT ON TABLE vendorspend.spend_report IS
  'Append-only audit trail of LICK-signed vendor-spend intelligence reports.';
COMMENT ON COLUMN vendorspend.spend_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN vendorspend.spend_report.generated_at IS
  'UTC timestamp the report was generated (VendorSpendReport.generatedAt).';
COMMENT ON COLUMN vendorspend.spend_report.license_count IS
  'Number of licenses in the analyzed snapshot (VendorSpendReport.licenseCount).';
COMMENT ON COLUMN vendorspend.spend_report.all_licenses_healthy IS
  'True only when every license scored HEALTHY across all five dimensions.';
COMMENT ON COLUMN vendorspend.spend_report.failing_count IS
  'Number of licenses with status FAILING (VendorSpendReport.failingCount).';
COMMENT ON COLUMN vendorspend.spend_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN vendorspend.spend_report.report IS
  'Full VendorSpendReport serialized by-alias as JSONB (per-license dimension '
  'scores, contract risk, proposals).';
COMMENT ON COLUMN vendorspend.spend_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
