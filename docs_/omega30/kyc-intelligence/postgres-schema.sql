-- KoreNet Omega 30 #39 — KYC / CDD Lifecycle Intelligence
-- Append-only audit sink. Mirrors kyc/persistence.py. No UPDATE/DELETE.
-- Applied automatically on startup when KORENET_PG_CONNECTION_STRING is set.
--
-- PII MINIMISATION: only opaque customer references, risk ratings, day-count
-- metadata, document types, EDD trigger labels, and counts are stored. No
-- names, ID numbers, addresses, or document images are received or persisted.

CREATE SCHEMA IF NOT EXISTS kyc;

CREATE TABLE IF NOT EXISTS kyc.kyc_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    case_count           INTEGER NOT NULL,
    clear                BOOLEAN NOT NULL,
    review_due_count     INTEGER NOT NULL,
    review_overdue_count INTEGER NOT NULL,
    doc_expiring_count   INTEGER NOT NULL,
    doc_expired_count    INTEGER NOT NULL,
    edd_required_count   INTEGER NOT NULL,
    worst_severity       TEXT NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB,
    persisted_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_kyc_report_generated_at
    ON kyc.kyc_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_kyc_report_worst_severity
    ON kyc.kyc_report (worst_severity);

-- Append-only guard: forbid UPDATE/DELETE on the audit table.
CREATE OR REPLACE FUNCTION kyc.kyc_report_append_only()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'kyc.kyc_report is append-only (% attempted)', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_kyc_report_append_only ON kyc.kyc_report;
CREATE TRIGGER trg_kyc_report_append_only
    BEFORE UPDATE OR DELETE ON kyc.kyc_report
    FOR EACH ROW EXECUTE FUNCTION kyc.kyc_report_append_only();

-- Example read: recent reports with EDD-required or overdue reviews (7 days).
--   SELECT correlation_id, generated_at, edd_required_count, review_overdue_count
--   FROM kyc.kyc_report
--   WHERE (edd_required_count > 0 OR review_overdue_count > 0)
--     AND generated_at > now() - INTERVAL '7 days'
--   ORDER BY generated_at DESC;
