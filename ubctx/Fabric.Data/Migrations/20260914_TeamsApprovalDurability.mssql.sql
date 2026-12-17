-- KoreNet Teams Approval Durability Migration (Azure SQL / SQL Server)
-- Generated: 2026-11-08
-- Description: MSSQL twin of 20260914_TeamsApprovalDurability.sql.
-- Adds card nonces, uniqueness guarantees and the approval outbox required by
-- the Teams R1 review release runbook. Idempotent: every object is guarded.
-- Executed as a single batch; the explicit transaction is wrapped in TRY/CATCH
-- so a mid-batch failure always rolls back (the facade cannot see this
-- transaction and its ROLLBACK sentinel would not reach it).

-- Required for indexes on the PERSISTED computed columns below.
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;

BEGIN TRANSACTION;
BEGIN TRY

IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'teams' AND t.name = 'teams_card_nonce')
CREATE TABLE teams.teams_card_nonce (
    nonce_sha256 NVARCHAR(64) NOT NULL CONSTRAINT PK_teams_card_nonce PRIMARY KEY,
    expires_at DATETIMEOFFSET NOT NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_card_nonce_expiry' AND object_id = OBJECT_ID('teams.teams_card_nonce'))
    CREATE INDEX IX_teams_card_nonce_expiry ON teams.teams_card_nonce(expires_at);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_teams_case_correlation_id' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE UNIQUE INDEX UX_teams_case_correlation_id ON teams.teams_case (correlation_id)
    WHERE correlation_id IS NOT NULL;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_teams_approval_action_hash' AND object_id = OBJECT_ID('teams.teams_approval'))
    CREATE UNIQUE INDEX UX_teams_approval_action_hash ON teams.teams_approval (action_hash);

-- Normalized actor columns for case-insensitive uniqueness (T-SQL has no
-- expression indexes; PERSISTED computed columns carry LOWER() instead).
IF COL_LENGTH('teams.teams_approval_decision', 'actor_aad_id_norm') IS NULL
    ALTER TABLE teams.teams_approval_decision ADD actor_aad_id_norm AS LOWER(actor_aad_id) PERSISTED;
IF COL_LENGTH('teams.teams_approval_decision', 'actor_group_norm') IS NULL
    ALTER TABLE teams.teams_approval_decision ADD actor_group_norm AS LOWER(actor_group) PERSISTED;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_teams_approval_decision_actor_normalized' AND object_id = OBJECT_ID('teams.teams_approval_decision'))
    CREATE UNIQUE INDEX UX_teams_approval_decision_actor_normalized ON teams.teams_approval_decision (approval_id, actor_aad_id_norm);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_teams_approval_decision_group_normalized' AND object_id = OBJECT_ID('teams.teams_approval_decision'))
    CREATE UNIQUE INDEX UX_teams_approval_decision_group_normalized ON teams.teams_approval_decision (approval_id, actor_group_norm);

IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'teams' AND t.name = 'teams_approval_outbox')
CREATE TABLE teams.teams_approval_outbox (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_approval_outbox PRIMARY KEY
        CONSTRAINT FK_teams_approval_outbox_audit REFERENCES teams.teams_audit_log(id),
    correlation_id UNIQUEIDENTIFIER NOT NULL,
    event_type NVARCHAR(128) NOT NULL,
    created_at DATETIMEOFFSET NOT NULL,
    next_attempt_at DATETIMEOFFSET NOT NULL,
    bus_delivered BIT NOT NULL CONSTRAINT DF_outbox_bus DEFAULT 0,
    teams_delivered BIT NOT NULL CONSTRAINT DF_outbox_teams DEFAULT 0,
    attempts INT NOT NULL CONSTRAINT DF_outbox_attempts DEFAULT 0,
    last_error NVARCHAR(256) NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_outbox_pending' AND object_id = OBJECT_ID('teams.teams_approval_outbox'))
    CREATE INDEX IX_teams_approval_outbox_pending ON teams.teams_approval_outbox(next_attempt_at);

IF COL_LENGTH('teams.teams_approval_outbox', 'is_error') IS NULL
    ALTER TABLE teams.teams_approval_outbox ADD is_error BIT NOT NULL CONSTRAINT DF_outbox_is_error DEFAULT 0;

COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH
