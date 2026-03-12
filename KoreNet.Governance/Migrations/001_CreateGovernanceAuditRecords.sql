-- KoreNet Governance Audit Records Table
-- Target: Azure Database for PostgreSQL
-- Migration: 001_CreateGovernanceAuditRecords
-- Version: 10.7.7

CREATE TABLE IF NOT EXISTS governance_audit_records (
    id                          BIGSERIAL PRIMARY KEY,
    evaluation_id               VARCHAR(64) NOT NULL UNIQUE,
    transaction_id              VARCHAR(64) NOT NULL,
    correlation_id              VARCHAR(64) NOT NULL,
    operation_type              VARCHAR(128) NOT NULL,
    decision                    INTEGER NOT NULL,
    allowed                     BOOLEAN NOT NULL,
    reason_code                 VARCHAR(256) NOT NULL,
    severity                    INTEGER NOT NULL,
    banking_layer_results_json  JSONB NOT NULL DEFAULT '[]'::jsonb,
    omega_layer_results_json    JSONB NOT NULL DEFAULT '[]'::jsonb,
    conditions_json             JSONB NOT NULL DEFAULT '[]'::jsonb,
    transaction_context_json    JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload_hash                VARCHAR(128) NOT NULL,
    merkle_root                 VARCHAR(128),
    evaluation_duration_ms      DOUBLE PRECISION NOT NULL DEFAULT 0,
    currency                    VARCHAR(8) NOT NULL DEFAULT 'USD',
    amount                      NUMERIC(28, 8) NOT NULL DEFAULT 0,
    is_revalidation             BOOLEAN NOT NULL DEFAULT FALSE,
    actor_user_id               VARCHAR(128),
    actor_service_id            VARCHAR(128),
    evaluated_by                VARCHAR(256) NOT NULL,
    evaluated_at_utc            TIMESTAMPTZ NOT NULL,
    created_at_utc              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_governance_audit_transaction_id
    ON governance_audit_records (transaction_id);

CREATE INDEX IF NOT EXISTS idx_governance_audit_correlation_id
    ON governance_audit_records (correlation_id);

CREATE INDEX IF NOT EXISTS idx_governance_audit_decision
    ON governance_audit_records (decision);

CREATE INDEX IF NOT EXISTS idx_governance_audit_evaluated_at
    ON governance_audit_records (evaluated_at_utc DESC);

CREATE INDEX IF NOT EXISTS idx_governance_audit_severity
    ON governance_audit_records (severity);

CREATE INDEX IF NOT EXISTS idx_governance_audit_operation_type
    ON governance_audit_records (operation_type);

CREATE INDEX IF NOT EXISTS idx_governance_audit_is_revalidation
    ON governance_audit_records (is_revalidation) WHERE is_revalidation = TRUE;

-- Composite index for dashboard queries
CREATE INDEX IF NOT EXISTS idx_governance_audit_decision_time
    ON governance_audit_records (decision, evaluated_at_utc DESC);

-- GIN index for JSONB fields for flexible querying
CREATE INDEX IF NOT EXISTS idx_governance_audit_banking_results_gin
    ON governance_audit_records USING GIN (banking_layer_results_json);

CREATE INDEX IF NOT EXISTS idx_governance_audit_omega_results_gin
    ON governance_audit_records USING GIN (omega_layer_results_json);

-- Comment on table for documentation
COMMENT ON TABLE governance_audit_records IS 'Immutable governance audit records for all transaction evaluations. Each record captures the full governance pipeline verdict including banking layer results, omega layer results, conditions, and the complete transaction context snapshot.';
COMMENT ON COLUMN governance_audit_records.evaluation_id IS 'Unique evaluation identifier (GUID)';
COMMENT ON COLUMN governance_audit_records.decision IS '0=Allow, 1=AllowWithConditions, 2=Hold, 3=Reject, 4=Escalate, 5=KillSwitch';
COMMENT ON COLUMN governance_audit_records.severity IS '0=Info, 1=Low, 2=Medium, 3=High, 4=Critical, 5=Sovereign';
COMMENT ON COLUMN governance_audit_records.payload_hash IS 'SHA-256 hash of the canonical governance payload for immutability verification';
COMMENT ON COLUMN governance_audit_records.merkle_root IS 'Merkle root for batch evaluation integrity';
