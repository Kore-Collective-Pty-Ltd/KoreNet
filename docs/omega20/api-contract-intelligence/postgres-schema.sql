-- KoreNet Omega 20 — API Contract Intelligence persistence schema.
-- Append-only audit sink of the contract reports the service produced. It reads
-- a contract snapshot upstream (or from the request body); this schema stores
-- only its own LICK-signed outputs. Applied idempotently by api/persistence.py
-- at startup via _CREATE_SCHEMA. Persistence is optional and enabled only when
-- KORENET_PG_CONNECTION_STRING is set (Settings.persistence_enabled).
--
-- The service never mutates or deletes rows: writes are INSERT ... ON CONFLICT
-- (correlation_id) DO NOTHING, so each analysis correlation id is recorded once.

CREATE SCHEMA IF NOT EXISTS apicontract;

-- Authoritative report sink. Column set mirrors api/persistence.py _INSERT and
-- the ContractReport model in api/models.py.
CREATE TABLE IF NOT EXISTS apicontract.contract_report (
    correlation_id    UUID PRIMARY KEY,
    generated_at      TIMESTAMPTZ NOT NULL,
    operation_count   INTEGER NOT NULL,
    all_compatible    BOOLEAN NOT NULL,
    breaking_count    INTEGER NOT NULL,
    deprecation_count INTEGER NOT NULL,
    proposal_count    INTEGER NOT NULL,
    report            JSONB NOT NULL,
    lick_signature    JSONB
);

-- Created by the service (api/persistence.py). Supports "most recent reports"
-- queries which are the common audit access pattern.
CREATE INDEX IF NOT EXISTS ix_apicontract_report_generated_at
    ON apicontract.contract_report (generated_at DESC);

-- ---------------------------------------------------------------------------
-- Optional operator conveniences (NOT created by api/persistence.py). Apply
-- these manually if you query the JSONB payload or want a breaking-report view.
-- They do not change the data the service writes.
-- ---------------------------------------------------------------------------

-- Accelerate containment queries into the stored report JSONB payload.
CREATE INDEX IF NOT EXISTS ix_apicontract_report_jsonb
    ON apicontract.contract_report USING GIN (report jsonb_path_ops);

-- Reports where the surface is not backward-compatible (a breaking change was
-- detected: all_compatible is false or breaking_count > 0).
CREATE OR REPLACE VIEW apicontract.breaking AS
SELECT correlation_id,
       generated_at,
       operation_count,
       breaking_count,
       deprecation_count,
       proposal_count
FROM apicontract.contract_report
WHERE all_compatible = false
ORDER BY generated_at DESC;

-- ---------------------------------------------------------------------------
-- Documentation.
-- ---------------------------------------------------------------------------
COMMENT ON SCHEMA apicontract IS
  'API Contract Intelligence (Omega 20 #24) append-only audit schema.';
COMMENT ON TABLE apicontract.contract_report IS
  'Append-only audit trail of LICK-signed API-contract intelligence reports.';
COMMENT ON COLUMN apicontract.contract_report.correlation_id IS
  'UUID correlation id of the analysis run; primary key (one row per run).';
COMMENT ON COLUMN apicontract.contract_report.generated_at IS
  'UTC timestamp the report was generated (ContractReport.generatedAt).';
COMMENT ON COLUMN apicontract.contract_report.operation_count IS
  'Number of operations in the current surface (ContractReport.operationCount).';
COMMENT ON COLUMN apicontract.contract_report.all_compatible IS
  'True only when zero breaking changes were detected against the baseline.';
COMMENT ON COLUMN apicontract.contract_report.breaking_count IS
  'Number of BREAKING operation changes (ContractReport.breakingCount).';
COMMENT ON COLUMN apicontract.contract_report.deprecation_count IS
  'Number of deprecated operations tracked in the report.';
COMMENT ON COLUMN apicontract.contract_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
COMMENT ON COLUMN apicontract.contract_report.report IS
  'Full ContractReport serialized by-alias as JSONB (per-operation changes, '
  'deprecations, proposals).';
COMMENT ON COLUMN apicontract.contract_report.lick_signature IS
  'LICK HMAC-SHA256 signature envelope over the report '
  '(keyId/algorithm/signature/timestamp/nonce); null only if signing disabled.';
