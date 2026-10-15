-- KoreNet Teams Approval Durability Migration
-- Description: Adds the approval outbox, card nonce table and unique indexes that
-- harden the Teams review/approval flow for the R1 release runbook.
-- Target: Azure SQL / SQL Server (KoreNetProd)

BEGIN TRANSACTION;
SET LOCK_TIMEOUT 5000;
SET XACT_ABORT ON;

IF OBJECT_ID(N'teams.teams_card_nonce', N'U') IS NULL
CREATE TABLE teams.teams_card_nonce (
    nonce_sha256 NVARCHAR(64) NOT NULL CONSTRAINT PK_teams_card_nonce PRIMARY KEY,
    expires_at DATETIME2 NOT NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_card_nonce_expiry' AND object_id = OBJECT_ID(N'teams.teams_card_nonce'))
    CREATE INDEX [IX_teams_card_nonce_expiry] ON teams.teams_card_nonce(expires_at);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_teams_case_correlation_id' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE UNIQUE INDEX [UX_teams_case_correlation_id]
        ON teams.teams_case (correlation_id) WHERE correlation_id IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_teams_approval_action_hash' AND object_id = OBJECT_ID(N'teams.teams_approval'))
    CREATE UNIQUE INDEX [UX_teams_approval_action_hash]
        ON teams.teams_approval (action_hash);

-- Normalized actor identity columns back the unique decision indexes
IF COL_LENGTH(N'teams.teams_approval_decision', N'actor_aad_id_norm') IS NULL
    ALTER TABLE teams.teams_approval_decision ADD actor_aad_id_norm AS LOWER(actor_aad_id) PERSISTED;
IF COL_LENGTH(N'teams.teams_approval_decision', N'actor_group_norm') IS NULL
    ALTER TABLE teams.teams_approval_decision ADD actor_group_norm AS LOWER(actor_group) PERSISTED;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_teams_approval_decision_actor_normalized' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
    CREATE UNIQUE INDEX [UX_teams_approval_decision_actor_normalized]
        ON teams.teams_approval_decision (approval_id, actor_aad_id_norm);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_teams_approval_decision_group_normalized' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
    CREATE UNIQUE INDEX [UX_teams_approval_decision_group_normalized]
        ON teams.teams_approval_decision (approval_id, actor_group_norm);

IF OBJECT_ID(N'teams.teams_approval_outbox', N'U') IS NULL
CREATE TABLE teams.teams_approval_outbox (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_approval_outbox PRIMARY KEY REFERENCES teams.teams_audit_log(id),
    correlation_id UNIQUEIDENTIFIER NOT NULL,
    event_type NVARCHAR(128) NOT NULL,
    created_at DATETIME2 NOT NULL,
    next_attempt_at DATETIME2 NOT NULL,
    bus_delivered BIT NOT NULL CONSTRAINT DF_teams_approval_outbox_bus DEFAULT 0,
    teams_delivered BIT NOT NULL CONSTRAINT DF_teams_approval_outbox_teams DEFAULT 0,
    attempts INT NOT NULL CONSTRAINT DF_teams_approval_outbox_attempts DEFAULT 0,
    last_error NVARCHAR(256) NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_outbox_pending' AND object_id = OBJECT_ID(N'teams.teams_approval_outbox'))
    CREATE INDEX [IX_teams_approval_outbox_pending]
        ON teams.teams_approval_outbox(next_attempt_at)
        WHERE bus_delivered = 0 OR teams_delivered = 0;

IF COL_LENGTH(N'teams.teams_approval_outbox', N'is_error') IS NULL
    ALTER TABLE teams.teams_approval_outbox ADD is_error BIT NOT NULL CONSTRAINT DF_teams_approval_outbox_is_error DEFAULT 0;

COMMIT TRANSACTION;
