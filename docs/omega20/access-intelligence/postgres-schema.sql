-- KoreNet Omega 20 — Access & Entitlement Intelligence persistence schema.
-- Append-only audit sink of the access reports AEI produced. AEI reads the IAM
-- snapshot upstream; this schema stores only its own LICK-signed outputs.
-- Applied idempotently by aei/persistence.py at startup.

CREATE SCHEMA IF NOT EXISTS access;

CREATE TABLE IF NOT EXISTS access.access_report (
    correlation_id          UUID PRIMARY KEY,
    generated_at            TIMESTAMPTZ NOT NULL,
    identity_count          INTEGER NOT NULL,
    all_identities_healthy  BOOLEAN NOT NULL,
    failing_count           INTEGER NOT NULL,
    proposal_count          INTEGER NOT NULL,
    report                  JSONB NOT NULL,
    lick_signature          JSONB
);

CREATE INDEX IF NOT EXISTS ix_access_report_generated_at
    ON access.access_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_access_report_jsonb
    ON access.access_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports where at least one identity is failing.
CREATE OR REPLACE VIEW access.at_risk AS
SELECT correlation_id,
       generated_at,
       identity_count,
       failing_count,
       proposal_count
FROM access.access_report
WHERE all_identities_healthy = false
ORDER BY generated_at DESC;

COMMENT ON TABLE access.access_report IS
  'Append-only audit trail of LICK-signed access & entitlement intelligence reports.';
COMMENT ON COLUMN access.access_report.all_identities_healthy IS
  'True only when every assessed identity is OK (no over-privilege, dormancy, RBAC drift or MFA gap).';
COMMENT ON COLUMN access.access_report.failing_count IS
  'Number of identities with FAIL status (dormant, MFA-gapped, or privileged-and-over-privileged).';
COMMENT ON COLUMN access.access_report.proposal_count IS
  'Number of PROPOSE-ONLY runbook proposals attached to the report.';
