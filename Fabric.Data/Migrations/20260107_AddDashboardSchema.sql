-- KoreNet Dashboard Schema Migration
-- Generated: 2026-01-07
-- Description: Creates the dashboard schema and tables for transaction case tracking
-- Per Dashboard schema specification v1.0

-- Create dashboard schema if not exists
CREATE SCHEMA IF NOT EXISTS dashboard;

-- =====================================================
-- TRANSACTION_CASE - Transaction Case Tracking
-- Tracks transaction cases with escalation tiers, SLA deadlines, and acknowledgment status
-- =====================================================
CREATE TABLE IF NOT EXISTS dashboard.transaction_case (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "kore_id" VARCHAR(100) NOT NULL,
    "correlation_id" UUID NOT NULL,
    "uetr" UUID,
    "bank" VARCHAR(100) NOT NULL,
    "channel" VARCHAR(50) NOT NULL,
    "amount" DECIMAL(18,4) NOT NULL,
    "currency" VARCHAR(3) NOT NULL,
    "value_date" DATE NOT NULL,
    "posted_at" TIMESTAMPTZ NOT NULL,
    "ledger_hash" VARCHAR(128) NOT NULL,
    "ack_status" VARCHAR(20) NOT NULL DEFAULT 'ACK_MISSING',
    "ack_types_seen" TEXT[] DEFAULT '{}',
    "tier" INTEGER NOT NULL DEFAULT 1,
    "tier_entered_at" TIMESTAMPTZ NOT NULL,
    "sla_deadline_at" TIMESTAMPTZ,
    "materiality" VARCHAR(10) NOT NULL DEFAULT 'LOW',
    "risk_flags" TEXT[] DEFAULT '{}',
    "next_action" VARCHAR(500),
    "owner" VARCHAR(100),
    "last_contact_at" TIMESTAMPTZ,
    "last_response_classification" VARCHAR(30),
    "evidence_pack_uris" TEXT[] DEFAULT '{}',
    "audit_hash_manifest_uri" VARCHAR(500),
    "metadata_json" JSONB,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "updated_at" TIMESTAMPTZ,
    "row_version" BYTEA,
    CONSTRAINT "CK_transaction_case_ack_status" CHECK ("ack_status" IN (
        'ACK_RECEIVED', 'ACK_MISSING', 'ACK_PARTIAL', 'ACK_REJECTED'
    )),
    CONSTRAINT "CK_transaction_case_materiality" CHECK ("materiality" IN (
        'LOW', 'MEDIUM', 'HIGH'
    )),
    CONSTRAINT "CK_transaction_case_response_classification" CHECK ("last_response_classification" IS NULL OR "last_response_classification" IN (
        'CONFIRMED_DELAY', 'COMPLIANCE_REVIEW', 'UNEXPLAINED_NON_RESPONSE', 'WRITTEN_REFUSAL'
    )),
    CONSTRAINT "CK_transaction_case_tier" CHECK ("tier" >= 1 AND "tier" <= 6)
);

-- Indexes for transaction_case
CREATE UNIQUE INDEX IF NOT EXISTS "IX_transaction_case_kore_id" ON dashboard.transaction_case ("kore_id");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_correlation_id" ON dashboard.transaction_case ("correlation_id");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_uetr" ON dashboard.transaction_case ("uetr");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_bank" ON dashboard.transaction_case ("bank");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_channel" ON dashboard.transaction_case ("channel");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_currency" ON dashboard.transaction_case ("currency");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_ack_status" ON dashboard.transaction_case ("ack_status");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_tier" ON dashboard.transaction_case ("tier");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_materiality" ON dashboard.transaction_case ("materiality");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_sla_deadline_at" ON dashboard.transaction_case ("sla_deadline_at");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_owner" ON dashboard.transaction_case ("owner");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_created_at" ON dashboard.transaction_case ("created_at");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_value_date" ON dashboard.transaction_case ("value_date");

-- Composite indexes for common view queries
-- BoardView: tier>=2, materiality in (HIGH,MEDIUM)
CREATE INDEX IF NOT EXISTS "IX_transaction_case_tier_materiality" ON dashboard.transaction_case ("tier", "materiality");
-- RegulatorView: tier>=3
CREATE INDEX IF NOT EXISTS "IX_transaction_case_tier_ack_status" ON dashboard.transaction_case ("tier", "ack_status");
-- OpsCockpit: general queries
CREATE INDEX IF NOT EXISTS "IX_transaction_case_bank_tier" ON dashboard.transaction_case ("bank", "tier");
CREATE INDEX IF NOT EXISTS "IX_transaction_case_channel_tier" ON dashboard.transaction_case ("channel", "tier");

-- =====================================================
-- ESCALATION_EVENT - Escalation Event Tracking
-- Tracks escalation events associated with transaction cases
-- =====================================================
CREATE TABLE IF NOT EXISTS dashboard.escalation_event (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "event_id" VARCHAR(100) NOT NULL,
    "kore_id" VARCHAR(100) NOT NULL,
    "timestamp" TIMESTAMPTZ NOT NULL,
    "tier" INTEGER NOT NULL,
    "action" VARCHAR(500) NOT NULL,
    "outcome" VARCHAR(500) NOT NULL,
    "artifact_uri" VARCHAR(500),
    "hash" VARCHAR(128),
    "metadata_json" JSONB,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "updated_at" TIMESTAMPTZ,
    CONSTRAINT "FK_escalation_event_transaction_case" FOREIGN KEY ("kore_id") 
        REFERENCES dashboard.transaction_case ("kore_id") ON DELETE CASCADE,
    CONSTRAINT "CK_escalation_event_tier" CHECK ("tier" >= 1 AND "tier" <= 6)
);

-- Indexes for escalation_event
CREATE UNIQUE INDEX IF NOT EXISTS "IX_escalation_event_event_id" ON dashboard.escalation_event ("event_id");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_kore_id" ON dashboard.escalation_event ("kore_id");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_timestamp" ON dashboard.escalation_event ("timestamp");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_tier" ON dashboard.escalation_event ("tier");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_action" ON dashboard.escalation_event ("action");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_outcome" ON dashboard.escalation_event ("outcome");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_created_at" ON dashboard.escalation_event ("created_at");

-- Composite indexes for common queries
CREATE INDEX IF NOT EXISTS "IX_escalation_event_kore_id_timestamp" ON dashboard.escalation_event ("kore_id", "timestamp");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_kore_id_tier" ON dashboard.escalation_event ("kore_id", "tier");
CREATE INDEX IF NOT EXISTS "IX_escalation_event_tier_timestamp" ON dashboard.escalation_event ("tier", "timestamp");

-- =====================================================
-- COMMENTS
-- =====================================================
COMMENT ON SCHEMA dashboard IS 'Dashboard schema for transaction case tracking and escalation events (v1.0)';
COMMENT ON TABLE dashboard.transaction_case IS 'Transaction cases with 6-tier Sentinel escalation system, SLA tracking, and acknowledgment status';
COMMENT ON TABLE dashboard.escalation_event IS 'Escalation events associated with transaction cases';

COMMENT ON COLUMN dashboard.transaction_case.kore_id IS 'Unique KoreNet transaction identifier';
COMMENT ON COLUMN dashboard.transaction_case.correlation_id IS 'Correlation ID for tracking related transactions';
COMMENT ON COLUMN dashboard.transaction_case.uetr IS 'Unique End-to-End Transaction Reference (SWIFT)';
COMMENT ON COLUMN dashboard.transaction_case.tier IS 'Escalation tier (1-6): 1=Auto-retry, 2=Ops, 3=Compliance, 4=Legal, 5=Board, 6=Regulator';
COMMENT ON COLUMN dashboard.transaction_case.ack_status IS 'Acknowledgment status: ACK_RECEIVED, ACK_MISSING, ACK_PARTIAL, ACK_REJECTED';
COMMENT ON COLUMN dashboard.transaction_case.materiality IS 'Transaction materiality: LOW, MEDIUM, HIGH';
COMMENT ON COLUMN dashboard.transaction_case.last_response_classification IS 'Last response classification: CONFIRMED_DELAY, COMPLIANCE_REVIEW, UNEXPLAINED_NON_RESPONSE, WRITTEN_REFUSAL';

COMMENT ON COLUMN dashboard.escalation_event.event_id IS 'Unique event identifier';
COMMENT ON COLUMN dashboard.escalation_event.tier IS 'Escalation tier at time of event (1-6)';
COMMENT ON COLUMN dashboard.escalation_event.action IS 'Action taken during escalation';
COMMENT ON COLUMN dashboard.escalation_event.outcome IS 'Outcome of the escalation action';
COMMENT ON COLUMN dashboard.escalation_event.artifact_uri IS 'URI to related artifact (evidence pack, document, etc.)';
COMMENT ON COLUMN dashboard.escalation_event.hash IS 'Hash of the event for audit trail integrity';
