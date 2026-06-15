-- KoreNet Teams Integration Schema Migration
-- Generated: 2026-01-15
-- Description: Creates the teams schema and 5 tables for Microsoft Teams Integration
-- Per KoreNet Teams Integration specification (Version 7.7.7)
-- Supports: Ops visibility, approvals + command control, bank escalation pipeline

-- Create teams schema if not exists
CREATE SCHEMA IF NOT EXISTS teams;

-- =====================================================
-- TEAMS_CASE - Teams Case Tracking (Root Thread)
-- =====================================================
-- Represents a case thread in Microsoft Teams for payment operations.
-- Each case maps to a Teams channel thread for tracking limbo payments.
CREATE TABLE IF NOT EXISTS teams.teams_case (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "kore_id" UUID NOT NULL,
    "uetr" UUID,
    "trn" VARCHAR(64),
    "bank" VARCHAR(64) NOT NULL,
    "severity" INTEGER NOT NULL DEFAULT 1,
    "state" INTEGER NOT NULL DEFAULT 0,
    "current_milestone" VARCHAR(32),
    "teams_team_id" VARCHAR(128) NOT NULL,
    "teams_channel_id" VARCHAR(128) NOT NULL,
    "teams_message_id" VARCHAR(128),
    "teams_web_url" VARCHAR(1024),
    "amount" DECIMAL(18,4) NOT NULL DEFAULT 0,
    "currency" VARCHAR(3) NOT NULL DEFAULT 'ZAR',
    "human_summary" VARCHAR(2000),
    "next_action" VARCHAR(500),
    "pack_url" VARCHAR(1024),
    "case_url" VARCHAR(1024),
    "correlation_id" UUID,
    "event_type" VARCHAR(64),
    "metadata_json" JSONB,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "updated_at" TIMESTAMPTZ,
    "resolved_at" TIMESTAMPTZ,
    "resolved_by" VARCHAR(256),
    "resolution_proof" VARCHAR(1024),
    "row_version" BYTEA,
    CONSTRAINT "CK_teams_case_valid_state" CHECK ("state" IN (0, 1, 2, 3, 4, 5, 6, 7, 8)),
    CONSTRAINT "CK_teams_case_valid_severity" CHECK ("severity" IN (0, 1, 2))
);

-- State values: 0=OPEN, 1=AWAITING_TRACE, 2=AWAITING_APPROVAL, 3=APPROVED, 4=EXECUTING, 5=RESOLVED, 6=REJECTED, 7=EXPIRED, 8=CANCELLED
-- Severity values: 0=INFO, 1=WARN, 2=CRITICAL

COMMENT ON TABLE teams.teams_case IS 'Teams case tracking for payment operations. Each case maps to a Teams channel thread.';
COMMENT ON COLUMN teams.teams_case.kore_id IS 'KoreNet internal transaction identifier';
COMMENT ON COLUMN teams.teams_case.uetr IS 'Universal End-to-end Transaction Reference (SWIFT)';
COMMENT ON COLUMN teams.teams_case.trn IS 'Transaction Reference Number';
COMMENT ON COLUMN teams.teams_case.state IS 'Case state: 0=OPEN, 1=AWAITING_TRACE, 2=AWAITING_APPROVAL, 3=APPROVED, 4=EXECUTING, 5=RESOLVED, 6=REJECTED, 7=EXPIRED, 8=CANCELLED';
COMMENT ON COLUMN teams.teams_case.severity IS 'Case severity: 0=INFO, 1=WARN, 2=CRITICAL';
COMMENT ON COLUMN teams.teams_case.current_milestone IS 'Payment milestone: EXECUTED, CLEARED, RECEIVED, POSTED, CREDITED, VISIBLE, SPENDABLE';

-- Indexes for teams_case
CREATE INDEX IF NOT EXISTS "IX_teams_case_kore_id" ON teams.teams_case ("kore_id");
CREATE INDEX IF NOT EXISTS "IX_teams_case_uetr" ON teams.teams_case ("uetr");
CREATE INDEX IF NOT EXISTS "IX_teams_case_trn" ON teams.teams_case ("trn");
CREATE INDEX IF NOT EXISTS "IX_teams_case_bank_state" ON teams.teams_case ("bank", "state");
CREATE INDEX IF NOT EXISTS "IX_teams_case_channel_message" ON teams.teams_case ("teams_channel_id", "teams_message_id");
CREATE INDEX IF NOT EXISTS "IX_teams_case_state_created" ON teams.teams_case ("state", "created_at");
CREATE INDEX IF NOT EXISTS "IX_teams_case_correlation_id" ON teams.teams_case ("correlation_id");
CREATE INDEX IF NOT EXISTS "IX_teams_case_created_at" ON teams.teams_case ("created_at");

-- =====================================================
-- TEAMS_APPROVAL - Approval Request Tracking
-- =====================================================
-- Tracks dual-control approval workflows for release/execute actions.
-- Requires Treasury Exec + Compliance Exec approval (2-person rule).
CREATE TABLE IF NOT EXISTS teams.teams_approval (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "case_id" UUID NOT NULL REFERENCES teams.teams_case("id") ON DELETE CASCADE,
    "action_name" VARCHAR(64) NOT NULL,
    "action_hash" VARCHAR(128) NOT NULL,
    "required_groups" VARCHAR(1024) NOT NULL,
    "status" INTEGER NOT NULL DEFAULT 0,
    "requested_by_aad_id" VARCHAR(128),
    "requested_by_display_name" VARCHAR(256),
    "correlation_id" UUID,
    "context_json" JSONB,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "expires_at" TIMESTAMPTZ,
    "completed_at" TIMESTAMPTZ,
    "final_status_reason" VARCHAR(1024),
    "row_version" BYTEA,
    CONSTRAINT "CK_teams_approval_valid_status" CHECK ("status" IN (0, 1, 2, 3, 4))
);

-- Status values: 0=PENDING, 1=APPROVED, 2=REJECTED, 3=EXPIRED, 4=CANCELLED

COMMENT ON TABLE teams.teams_approval IS 'Approval requests for dual-control workflows. Requires Treasury + Compliance approval.';
COMMENT ON COLUMN teams.teams_approval.required_groups IS 'Comma-separated list of required AAD groups for approval';
COMMENT ON COLUMN teams.teams_approval.status IS 'Approval status: 0=PENDING, 1=APPROVED, 2=REJECTED, 3=EXPIRED, 4=CANCELLED';
COMMENT ON COLUMN teams.teams_approval.action_hash IS 'SHA256 hash of action payload for integrity verification';

-- Indexes for teams_approval
CREATE INDEX IF NOT EXISTS "IX_teams_approval_case_status" ON teams.teams_approval ("case_id", "status");
CREATE INDEX IF NOT EXISTS "IX_teams_approval_status_created" ON teams.teams_approval ("status", "created_at");
CREATE INDEX IF NOT EXISTS "IX_teams_approval_expires" ON teams.teams_approval ("expires_at");
CREATE INDEX IF NOT EXISTS "IX_teams_approval_correlation_id" ON teams.teams_approval ("correlation_id");

-- =====================================================
-- TEAMS_APPROVAL_DECISION - Individual Approval Decisions
-- =====================================================
-- Records individual approval/rejection decisions from approvers.
-- Each approver can only vote once per approval request.
CREATE TABLE IF NOT EXISTS teams.teams_approval_decision (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "approval_id" UUID NOT NULL REFERENCES teams.teams_approval("id") ON DELETE CASCADE,
    "actor_aad_id" VARCHAR(128) NOT NULL,
    "actor_display_name" VARCHAR(256) NOT NULL,
    "actor_group" VARCHAR(128) NOT NULL,
    "decision" INTEGER NOT NULL,
    "reason" VARCHAR(1024),
    "correlation_id" UUID,
    "timestamp" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "row_version" BYTEA,
    CONSTRAINT "CK_teams_approval_decision_valid" CHECK ("decision" IN (1, 2)),
    CONSTRAINT "UQ_teams_approval_decision_actor" UNIQUE ("approval_id", "actor_aad_id")
);

-- Decision values: 1=APPROVE, 2=REJECT

COMMENT ON TABLE teams.teams_approval_decision IS 'Individual approval decisions from Treasury and Compliance approvers.';
COMMENT ON COLUMN teams.teams_approval_decision.actor_group IS 'AAD group of the approver (APPROVER_TREASURY or APPROVER_COMPLIANCE)';
COMMENT ON COLUMN teams.teams_approval_decision.decision IS 'Decision: 1=APPROVE, 2=REJECT';

-- Indexes for teams_approval_decision
CREATE INDEX IF NOT EXISTS "IX_teams_approval_decision_approval" ON teams.teams_approval_decision ("approval_id");
CREATE INDEX IF NOT EXISTS "IX_teams_approval_decision_actor" ON teams.teams_approval_decision ("actor_aad_id");
CREATE INDEX IF NOT EXISTS "IX_teams_approval_decision_group_decision" ON teams.teams_approval_decision ("actor_group", "decision");
CREATE INDEX IF NOT EXISTS "IX_teams_approval_decision_timestamp" ON teams.teams_approval_decision ("timestamp");

-- =====================================================
-- TEAMS_AUDIT_LOG - Audit Trail for All Actions
-- =====================================================
-- Records all actions taken through Teams integration.
-- Immutable audit trail with correlation IDs for traceability.
CREATE TABLE IF NOT EXISTS teams.teams_audit_log (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "case_id" UUID REFERENCES teams.teams_case("id") ON DELETE SET NULL,
    "actor_aad_id" VARCHAR(128),
    "actor_display_name" VARCHAR(256),
    "actor_role" VARCHAR(64),
    "action" VARCHAR(128) NOT NULL,
    "action_category" VARCHAR(64),
    "payload_json" JSONB,
    "response_json" JSONB,
    "correlation_id" UUID NOT NULL,
    "success" BOOLEAN NOT NULL,
    "error" TEXT,
    "error_code" VARCHAR(64),
    "duration_ms" INTEGER,
    "source_ip" VARCHAR(64),
    "user_agent" VARCHAR(512),
    "teams_channel_id" VARCHAR(128),
    "teams_message_id" VARCHAR(128),
    "timestamp" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE teams.teams_audit_log IS 'Immutable audit trail for all Teams integration actions.';
COMMENT ON COLUMN teams.teams_audit_log.action_category IS 'Category: CASE, TRACE, ESCALATION, APPROVAL, EXECUTION, MESSAGE, CARD, RBAC, SYSTEM';
COMMENT ON COLUMN teams.teams_audit_log.correlation_id IS 'Correlation ID for request tracing across services';

-- Indexes for teams_audit_log
CREATE INDEX IF NOT EXISTS "IX_teams_audit_log_case_timestamp" ON teams.teams_audit_log ("case_id", "timestamp");
CREATE INDEX IF NOT EXISTS "IX_teams_audit_log_correlation" ON teams.teams_audit_log ("correlation_id");
CREATE INDEX IF NOT EXISTS "IX_teams_audit_log_actor_timestamp" ON teams.teams_audit_log ("actor_aad_id", "timestamp");
CREATE INDEX IF NOT EXISTS "IX_teams_audit_log_action_timestamp" ON teams.teams_audit_log ("action", "timestamp");
CREATE INDEX IF NOT EXISTS "IX_teams_audit_log_success_timestamp" ON teams.teams_audit_log ("success", "timestamp");
CREATE INDEX IF NOT EXISTS "IX_teams_audit_log_action_category" ON teams.teams_audit_log ("action_category");
CREATE INDEX IF NOT EXISTS "IX_teams_audit_log_timestamp" ON teams.teams_audit_log ("timestamp");

-- =====================================================
-- TEAMS_ESCALATION_PACK - Bank Technician Packs
-- =====================================================
-- Stores metadata for generated bank technician packs.
-- Packs are stored in Azure Blob Storage with SHA256 integrity hash.
CREATE TABLE IF NOT EXISTS teams.teams_escalation_pack (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "case_id" UUID NOT NULL REFERENCES teams.teams_case("id") ON DELETE CASCADE,
    "kore_id" UUID,
    "uetr" UUID,
    "trn" VARCHAR(64),
    "bank" VARCHAR(64) NOT NULL,
    "storage_uri" VARCHAR(2048) NOT NULL,
    "hash_sha256" VARCHAR(128) NOT NULL,
    "file_size_bytes" BIGINT NOT NULL DEFAULT 0,
    "content_type" VARCHAR(64) NOT NULL DEFAULT 'application/zip',
    "file_name" VARCHAR(256),
    "components_json" JSONB,
    "generated_by_aad_id" VARCHAR(128),
    "generated_by_display_name" VARCHAR(256),
    "correlation_id" UUID,
    "download_count" INTEGER NOT NULL DEFAULT 0,
    "last_downloaded_at" TIMESTAMPTZ,
    "expires_at" TIMESTAMPTZ,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "row_version" BYTEA
);

COMMENT ON TABLE teams.teams_escalation_pack IS 'Bank technician escalation packs stored in Azure Blob Storage.';
COMMENT ON COLUMN teams.teams_escalation_pack.storage_uri IS 'Azure Blob Storage URI for the pack ZIP file';
COMMENT ON COLUMN teams.teams_escalation_pack.hash_sha256 IS 'SHA256 hash of the pack file for integrity verification';
COMMENT ON COLUMN teams.teams_escalation_pack.components_json IS 'JSON array of pack components: Summary.txt, TransactionEvidence.json, LedgerMap.json, ActionRequest.txt, ComplianceSummary.txt, AuditTrail.json';

-- Indexes for teams_escalation_pack
CREATE INDEX IF NOT EXISTS "IX_teams_escalation_pack_case_created" ON teams.teams_escalation_pack ("case_id", "created_at");
CREATE INDEX IF NOT EXISTS "IX_teams_escalation_pack_hash" ON teams.teams_escalation_pack ("hash_sha256");
CREATE INDEX IF NOT EXISTS "IX_teams_escalation_pack_bank_created" ON teams.teams_escalation_pack ("bank", "created_at");
CREATE INDEX IF NOT EXISTS "IX_teams_escalation_pack_kore_id" ON teams.teams_escalation_pack ("kore_id");
CREATE INDEX IF NOT EXISTS "IX_teams_escalation_pack_uetr" ON teams.teams_escalation_pack ("uetr");
CREATE INDEX IF NOT EXISTS "IX_teams_escalation_pack_expires" ON teams.teams_escalation_pack ("expires_at");

-- =====================================================
-- GRANTS - Schema Permissions
-- =====================================================
-- Grant permissions to the application role (adjust role name as needed)
-- GRANT USAGE ON SCHEMA teams TO korenet_app;
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA teams TO korenet_app;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA teams TO korenet_app;

-- =====================================================
-- MIGRATION METADATA
-- =====================================================
-- Record migration in a migrations tracking table if it exists
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = '__EFMigrationsHistory') THEN
        INSERT INTO public."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
        VALUES ('20260115000000_TeamsIntegrationSchema', '9.0.0')
        ON CONFLICT ("MigrationId") DO NOTHING;
    END IF;
END $$;

-- =====================================================
-- VERIFICATION QUERIES
-- =====================================================
-- Run these queries to verify the migration was successful:
-- SELECT table_name FROM information_schema.tables WHERE table_schema = 'teams';
-- SELECT indexname FROM pg_indexes WHERE schemaname = 'teams';
