-- KoreNet Universal M365 Approval Engine Schema
-- Generated: 2026-10-31
-- Description: Adds universal Microsoft 365 approval workflow tables to the teams schema.
-- Supports: sequential, parallel, four-eyes, multi-stage, delegated, conditional,
--           treasury / production configuration / banking / settlement /
--           sovereign governance / emergency change approvals.

CREATE SCHEMA IF NOT EXISTS teams;

-- =====================================================
-- M365_APPROVAL_REQUEST - Universal approval request root
-- =====================================================
CREATE TABLE IF NOT EXISTS teams.m365_approval_request (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "reference" VARCHAR(32) NOT NULL,
    "dedup_key" VARCHAR(128) NOT NULL,
    "title" VARCHAR(256) NOT NULL,
    "details" VARCHAR(4000),
    "configuration_id" VARCHAR(128) NOT NULL,
    "configuration_sha256" VARCHAR(64),
    "environment" VARCHAR(32) NOT NULL DEFAULT 'PRODUCTION',
    "approval_type" VARCHAR(40) NOT NULL,
    "four_eyes_required" BOOLEAN NOT NULL DEFAULT FALSE,
    "requesting_agent_id" VARCHAR(64) NOT NULL,
    "requesting_agent_name" VARCHAR(128),
    "requested_by_aad_id" VARCHAR(128),
    "requested_by_display_name" VARCHAR(256),
    "conversation_ref_json" VARCHAR(4000),
    "spec_json" JSONB NOT NULL,
    "current_stage_index" INTEGER NOT NULL DEFAULT 0,
    "status" INTEGER NOT NULL DEFAULT 0,
    "request_hash" VARCHAR(64) NOT NULL,
    "audit_head_hash" VARCHAR(64),
    "resume_token" VARCHAR(128),
    "correlation_id" UUID,
    "causation_id" UUID,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "expires_at" TIMESTAMPTZ,
    "completed_at" TIMESTAMPTZ,
    "final_status_reason" VARCHAR(1024),
    "row_version" BYTEA,
    CONSTRAINT "CK_m365_approval_request_status" CHECK ("status" IN (0, 1, 2, 3, 4, 5, 6))
);

-- Status values: 0=PENDING, 1=APPROVED, 2=REJECTED, 3=EXPIRED, 4=CANCELLED,
--                5=CHANGES_REQUESTED, 6=REVOKED

CREATE UNIQUE INDEX IF NOT EXISTS "UX_m365_approval_request_reference"
    ON teams.m365_approval_request ("reference");
CREATE UNIQUE INDEX IF NOT EXISTS "UX_m365_approval_request_dedup"
    ON teams.m365_approval_request ("dedup_key");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_request_status_created"
    ON teams.m365_approval_request ("status", "created_at");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_request_expires"
    ON teams.m365_approval_request ("expires_at");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_request_configuration"
    ON teams.m365_approval_request ("configuration_id");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_request_agent"
    ON teams.m365_approval_request ("requesting_agent_id");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_request_correlation"
    ON teams.m365_approval_request ("correlation_id");

-- =====================================================
-- M365_APPROVAL_STAGE - Stage definitions per request
-- =====================================================
CREATE TABLE IF NOT EXISTS teams.m365_approval_stage (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "request_id" UUID NOT NULL REFERENCES teams.m365_approval_request("id") ON DELETE CASCADE,
    "stage_index" INTEGER NOT NULL,
    "name" VARCHAR(128) NOT NULL,
    "mode" VARCHAR(16) NOT NULL DEFAULT 'all',
    "quorum" INTEGER NOT NULL DEFAULT 1,
    "approvers_json" JSONB NOT NULL DEFAULT '[]'::jsonb,
    "condition_json" JSONB,
    "status" INTEGER NOT NULL DEFAULT 0,
    "activated_at" TIMESTAMPTZ,
    "completed_at" TIMESTAMPTZ,
    "teams_team_id" VARCHAR(128),
    "teams_channel_id" VARCHAR(128),
    "teams_message_id" VARCHAR(128),
    "teams_web_url" VARCHAR(1024),
    CONSTRAINT "CK_m365_approval_stage_status" CHECK ("status" IN (0, 1, 2, 3, 4, 5, 6)),
    CONSTRAINT "CK_m365_approval_stage_quorum" CHECK ("quorum >= 1")
);

-- Stage status: 0=WAITING, 1=ACTIVE, 2=APPROVED, 3=REJECTED, 4=SKIPPED,
--               5=EXPIRED, 6=CHANGES_REQUESTED

CREATE UNIQUE INDEX IF NOT EXISTS "IX_m365_approval_stage_request_index"
    ON teams.m365_approval_stage ("request_id", "stage_index");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_stage_status"
    ON teams.m365_approval_stage ("status");

-- =====================================================
-- M365_APPROVAL_DECISION - Authenticated approver decisions
-- =====================================================
CREATE TABLE IF NOT EXISTS teams.m365_approval_decision (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "request_id" UUID NOT NULL REFERENCES teams.m365_approval_request("id") ON DELETE CASCADE,
    "stage_id" UUID NOT NULL REFERENCES teams.m365_approval_stage("id") ON DELETE CASCADE,
    "actor_aad_id" VARCHAR(128) NOT NULL,
    "actor_display_name" VARCHAR(256),
    "decision" INTEGER NOT NULL,
    "comment" VARCHAR(2000),
    "delegated_for_aad_id" VARCHAR(128),
    "decision_hash" VARCHAR(64) NOT NULL,
    "decided_at" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "correlation_id" UUID,
    CONSTRAINT "CK_m365_approval_decision_decision" CHECK ("decision" IN (1, 2, 3))
);

-- Decision values: 1=APPROVE, 2=REJECT, 3=REQUEST_CHANGES

CREATE UNIQUE INDEX IF NOT EXISTS "IX_m365_approval_decision_unique_actor"
    ON teams.m365_approval_decision ("request_id", "stage_id", "actor_aad_id");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_decision_stage"
    ON teams.m365_approval_decision ("stage_id");

-- =====================================================
-- M365_APPROVAL_AUDIT - Hash-chained verifiable audit
-- =====================================================
CREATE TABLE IF NOT EXISTS teams.m365_approval_audit (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "request_id" UUID NOT NULL REFERENCES teams.m365_approval_request("id") ON DELETE CASCADE,
    "seq" BIGINT NOT NULL,
    "event_type" VARCHAR(64) NOT NULL,
    "actor_aad_id" VARCHAR(128),
    "payload_json" JSONB,
    "prev_hash" VARCHAR(64) NOT NULL,
    "event_hash" VARCHAR(64) NOT NULL,
    "timestamp_utc" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "correlation_id" UUID
);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_m365_approval_audit_request_seq"
    ON teams.m365_approval_audit ("request_id", "seq");
CREATE INDEX IF NOT EXISTS "IX_m365_approval_audit_correlation"
    ON teams.m365_approval_audit ("correlation_id");
