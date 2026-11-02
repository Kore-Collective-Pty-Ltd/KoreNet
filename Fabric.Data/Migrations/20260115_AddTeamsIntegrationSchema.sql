-- KoreNet Teams Integration Schema Migration
-- Generated: 2026-01-15
-- Description: Creates the teams schema and 5 tables for Microsoft Teams Integration
-- Per KoreNet Teams Integration specification (Version 7.7.7)
-- Supports: Ops visibility, approvals + command control, bank escalation pipeline
-- Target: Azure SQL / SQL Server (KoreNetProd)

-- Create teams schema if not exists
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'teams')
    EXEC(N'CREATE SCHEMA teams');
GO

-- =====================================================
-- TEAMS_CASE - Teams Case Tracking (Root Thread)
-- =====================================================
-- Represents a case thread in Microsoft Teams for payment operations.
-- Each case maps to a Teams channel thread for tracking limbo payments.
IF OBJECT_ID(N'teams.teams_case', N'U') IS NULL
CREATE TABLE teams.teams_case (
    [id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_case PRIMARY KEY DEFAULT NEWID(),
    [kore_id] UNIQUEIDENTIFIER NOT NULL,
    [uetr] UNIQUEIDENTIFIER NULL,
    [trn] NVARCHAR(64) NULL,
    [bank] NVARCHAR(64) NOT NULL,
    [severity] INT NOT NULL CONSTRAINT DF_teams_case_severity DEFAULT 1,
    [state] INT NOT NULL CONSTRAINT DF_teams_case_state DEFAULT 0,
    [current_milestone] NVARCHAR(32) NULL,
    [teams_team_id] NVARCHAR(128) NOT NULL,
    [teams_channel_id] NVARCHAR(128) NOT NULL,
    [teams_message_id] NVARCHAR(128) NULL,
    [teams_web_url] NVARCHAR(1024) NULL,
    [amount] DECIMAL(18,4) NOT NULL CONSTRAINT DF_teams_case_amount DEFAULT 0,
    [currency] NVARCHAR(3) NOT NULL CONSTRAINT DF_teams_case_currency DEFAULT 'ZAR',
    [human_summary] NVARCHAR(2000) NULL,
    [next_action] NVARCHAR(500) NULL,
    [pack_url] NVARCHAR(1024) NULL,
    [case_url] NVARCHAR(1024) NULL,
    [correlation_id] UNIQUEIDENTIFIER NULL,
    [event_type] NVARCHAR(64) NULL,
    [metadata_json] NVARCHAR(MAX) NULL,
    [created_at] DATETIME2 NOT NULL CONSTRAINT DF_teams_case_created_at DEFAULT SYSUTCDATETIME(),
    [updated_at] DATETIME2 NULL,
    [resolved_at] DATETIME2 NULL,
    [resolved_by] NVARCHAR(256) NULL,
    [resolution_proof] NVARCHAR(1024) NULL,
    [row_version] ROWVERSION NOT NULL,
    CONSTRAINT [CK_teams_case_valid_state] CHECK ([state] IN (0, 1, 2, 3, 4, 5, 6, 7, 8)),
    CONSTRAINT [CK_teams_case_valid_severity] CHECK ([severity] IN (0, 1, 2))
);
GO

-- State values: 0=OPEN, 1=AWAITING_TRACE, 2=AWAITING_APPROVAL, 3=APPROVED, 4=EXECUTING, 5=RESOLVED, 6=REJECTED, 7=EXPIRED, 8=CANCELLED
-- Severity values: 0=INFO, 1=WARN, 2=CRITICAL

IF OBJECT_ID(N'teams.teams_case', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.fn_listextendedproperty(N'MS_Description', N'SCHEMA', N'teams', N'TABLE', N'teams_case', NULL, NULL))
BEGIN
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Teams case tracking for payment operations. Each case maps to a Teams channel thread.',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_case';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'KoreNet internal transaction identifier',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_case', @level2type=N'COLUMN', @level2name=N'kore_id';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Universal End-to-end Transaction Reference (SWIFT)',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_case', @level2type=N'COLUMN', @level2name=N'uetr';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Transaction Reference Number',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_case', @level2type=N'COLUMN', @level2name=N'trn';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Case state: 0=OPEN, 1=AWAITING_TRACE, 2=AWAITING_APPROVAL, 3=APPROVED, 4=EXECUTING, 5=RESOLVED, 6=REJECTED, 7=EXPIRED, 8=CANCELLED',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_case', @level2type=N'COLUMN', @level2name=N'state';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Case severity: 0=INFO, 1=WARN, 2=CRITICAL',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_case', @level2type=N'COLUMN', @level2name=N'severity';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Payment milestone: EXECUTED, CLEARED, RECEIVED, POSTED, CREDITED, VISIBLE, SPENDABLE',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_case', @level2type=N'COLUMN', @level2name=N'current_milestone';
END
GO

-- Indexes for teams_case
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_kore_id' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_kore_id] ON teams.teams_case ([kore_id]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_uetr' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_uetr] ON teams.teams_case ([uetr]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_trn' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_trn] ON teams.teams_case ([trn]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_bank_state' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_bank_state] ON teams.teams_case ([bank], [state]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_channel_message' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_channel_message] ON teams.teams_case ([teams_channel_id], [teams_message_id]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_state_created' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_state_created] ON teams.teams_case ([state], [created_at]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_correlation_id' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_correlation_id] ON teams.teams_case ([correlation_id]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_case_created_at' AND object_id = OBJECT_ID(N'teams.teams_case'))
    CREATE INDEX [IX_teams_case_created_at] ON teams.teams_case ([created_at]);
GO

-- =====================================================
-- TEAMS_APPROVAL - Approval Request Tracking
-- =====================================================
-- Tracks dual-control approval workflows for release/execute actions.
-- Requires Treasury Exec + Compliance Exec approval (2-person rule).
IF OBJECT_ID(N'teams.teams_approval', N'U') IS NULL
CREATE TABLE teams.teams_approval (
    [id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_approval PRIMARY KEY DEFAULT NEWID(),
    [case_id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT FK_teams_approval_teams_case REFERENCES teams.teams_case([id]) ON DELETE CASCADE,
    [action_name] NVARCHAR(64) NOT NULL,
    [action_hash] NVARCHAR(128) NOT NULL,
    [required_groups] NVARCHAR(1024) NOT NULL,
    [status] INT NOT NULL CONSTRAINT DF_teams_approval_status DEFAULT 0,
    [requested_by_aad_id] NVARCHAR(128) NULL,
    [requested_by_display_name] NVARCHAR(256) NULL,
    [correlation_id] UNIQUEIDENTIFIER NULL,
    [context_json] NVARCHAR(MAX) NULL,
    [created_at] DATETIME2 NOT NULL CONSTRAINT DF_teams_approval_created_at DEFAULT SYSUTCDATETIME(),
    [expires_at] DATETIME2 NULL,
    [completed_at] DATETIME2 NULL,
    [final_status_reason] NVARCHAR(1024) NULL,
    [row_version] ROWVERSION NOT NULL,
    CONSTRAINT [CK_teams_approval_valid_status] CHECK ([status] IN (0, 1, 2, 3, 4))
);
GO

-- Status values: 0=PENDING, 1=APPROVED, 2=REJECTED, 3=EXPIRED, 4=CANCELLED

IF OBJECT_ID(N'teams.teams_approval', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.fn_listextendedproperty(N'MS_Description', N'SCHEMA', N'teams', N'TABLE', N'teams_approval', NULL, NULL))
BEGIN
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Approval requests for dual-control workflows. Requires Treasury + Compliance approval.',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_approval';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Comma-separated list of required AAD groups for approval',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_approval', @level2type=N'COLUMN', @level2name=N'required_groups';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Approval status: 0=PENDING, 1=APPROVED, 2=REJECTED, 3=EXPIRED, 4=CANCELLED',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_approval', @level2type=N'COLUMN', @level2name=N'status';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'SHA256 hash of action payload for integrity verification',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_approval', @level2type=N'COLUMN', @level2name=N'action_hash';
END
GO

-- Indexes for teams_approval
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_case_status' AND object_id = OBJECT_ID(N'teams.teams_approval'))
    CREATE INDEX [IX_teams_approval_case_status] ON teams.teams_approval ([case_id], [status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_status_created' AND object_id = OBJECT_ID(N'teams.teams_approval'))
    CREATE INDEX [IX_teams_approval_status_created] ON teams.teams_approval ([status], [created_at]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_expires' AND object_id = OBJECT_ID(N'teams.teams_approval'))
    CREATE INDEX [IX_teams_approval_expires] ON teams.teams_approval ([expires_at]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_correlation_id' AND object_id = OBJECT_ID(N'teams.teams_approval'))
    CREATE INDEX [IX_teams_approval_correlation_id] ON teams.teams_approval ([correlation_id]);
GO

-- =====================================================
-- TEAMS_APPROVAL_DECISION - Individual Approval Decisions
-- =====================================================
-- Records individual approval/rejection decisions from approvers.
-- Each approver can only vote once per approval request.
IF OBJECT_ID(N'teams.teams_approval_decision', N'U') IS NULL
CREATE TABLE teams.teams_approval_decision (
    [id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_approval_decision PRIMARY KEY DEFAULT NEWID(),
    [approval_id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT FK_teams_approval_decision_teams_approval REFERENCES teams.teams_approval([id]) ON DELETE CASCADE,
    [actor_aad_id] NVARCHAR(128) NOT NULL,
    [actor_display_name] NVARCHAR(256) NOT NULL,
    [actor_group] NVARCHAR(128) NOT NULL,
    [decision] INT NOT NULL,
    [reason] NVARCHAR(1024) NULL,
    [correlation_id] UNIQUEIDENTIFIER NULL,
    [timestamp] DATETIME2 NOT NULL CONSTRAINT DF_teams_approval_decision_timestamp DEFAULT SYSUTCDATETIME(),
    [row_version] ROWVERSION NOT NULL,
    CONSTRAINT [CK_teams_approval_decision_valid] CHECK ([decision] IN (1, 2)),
    CONSTRAINT [UQ_teams_approval_decision_actor] UNIQUE ([approval_id], [actor_aad_id])
);
GO

-- Decision values: 1=APPROVE, 2=REJECT

IF OBJECT_ID(N'teams.teams_approval_decision', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.fn_listextendedproperty(N'MS_Description', N'SCHEMA', N'teams', N'TABLE', N'teams_approval_decision', NULL, NULL))
BEGIN
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Individual approval decisions from Treasury and Compliance approvers.',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_approval_decision';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'AAD group of the approver (APPROVER_TREASURY or APPROVER_COMPLIANCE)',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_approval_decision', @level2type=N'COLUMN', @level2name=N'actor_group';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Decision: 1=APPROVE, 2=REJECT',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_approval_decision', @level2type=N'COLUMN', @level2name=N'decision';
END
GO

-- Indexes for teams_approval_decision
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_decision_approval' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
    CREATE INDEX [IX_teams_approval_decision_approval] ON teams.teams_approval_decision ([approval_id]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_decision_actor' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
    CREATE INDEX [IX_teams_approval_decision_actor] ON teams.teams_approval_decision ([actor_aad_id]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_decision_group_decision' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
    CREATE INDEX [IX_teams_approval_decision_group_decision] ON teams.teams_approval_decision ([actor_group], [decision]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_approval_decision_timestamp' AND object_id = OBJECT_ID(N'teams.teams_approval_decision'))
    CREATE INDEX [IX_teams_approval_decision_timestamp] ON teams.teams_approval_decision ([timestamp]);
GO

-- =====================================================
-- TEAMS_AUDIT_LOG - Audit Trail for All Actions
-- =====================================================
-- Records all actions taken through Teams integration.
-- Immutable audit trail with correlation IDs for traceability.
IF OBJECT_ID(N'teams.teams_audit_log', N'U') IS NULL
CREATE TABLE teams.teams_audit_log (
    [id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_audit_log PRIMARY KEY DEFAULT NEWID(),
    [case_id] UNIQUEIDENTIFIER NULL CONSTRAINT FK_teams_audit_log_teams_case REFERENCES teams.teams_case([id]) ON DELETE SET NULL,
    [actor_aad_id] NVARCHAR(128) NULL,
    [actor_display_name] NVARCHAR(256) NULL,
    [actor_role] NVARCHAR(64) NULL,
    [action] NVARCHAR(128) NOT NULL,
    [action_category] NVARCHAR(64) NULL,
    [payload_json] NVARCHAR(MAX) NULL,
    [response_json] NVARCHAR(MAX) NULL,
    [correlation_id] UNIQUEIDENTIFIER NOT NULL,
    [success] BIT NOT NULL,
    [error] NVARCHAR(MAX) NULL,
    [error_code] NVARCHAR(64) NULL,
    [duration_ms] INT NULL,
    [source_ip] NVARCHAR(64) NULL,
    [user_agent] NVARCHAR(512) NULL,
    [teams_channel_id] NVARCHAR(128) NULL,
    [teams_message_id] NVARCHAR(128) NULL,
    [timestamp] DATETIME2 NOT NULL CONSTRAINT DF_teams_audit_log_timestamp DEFAULT SYSUTCDATETIME()
);
GO

IF OBJECT_ID(N'teams.teams_audit_log', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.fn_listextendedproperty(N'MS_Description', N'SCHEMA', N'teams', N'TABLE', N'teams_audit_log', NULL, NULL))
BEGIN
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Immutable audit trail for all Teams integration actions.',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_audit_log';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Category: CASE, TRACE, ESCALATION, APPROVAL, EXECUTION, MESSAGE, CARD, RBAC, SYSTEM',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_audit_log', @level2type=N'COLUMN', @level2name=N'action_category';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Correlation ID for request tracing across services',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_audit_log', @level2type=N'COLUMN', @level2name=N'correlation_id';
END
GO

-- Indexes for teams_audit_log
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_case_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
    CREATE INDEX [IX_teams_audit_log_case_timestamp] ON teams.teams_audit_log ([case_id], [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_correlation' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
    CREATE INDEX [IX_teams_audit_log_correlation] ON teams.teams_audit_log ([correlation_id]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_actor_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
    CREATE INDEX [IX_teams_audit_log_actor_timestamp] ON teams.teams_audit_log ([actor_aad_id], [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_action_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
    CREATE INDEX [IX_teams_audit_log_action_timestamp] ON teams.teams_audit_log ([action], [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_success_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
    CREATE INDEX [IX_teams_audit_log_success_timestamp] ON teams.teams_audit_log ([success], [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_action_category' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
    CREATE INDEX [IX_teams_audit_log_action_category] ON teams.teams_audit_log ([action_category]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_audit_log_timestamp' AND object_id = OBJECT_ID(N'teams.teams_audit_log'))
    CREATE INDEX [IX_teams_audit_log_timestamp] ON teams.teams_audit_log ([timestamp]);
GO

-- =====================================================
-- TEAMS_ESCALATION_PACK - Bank Technician Packs
-- =====================================================
-- Stores metadata for generated bank technician packs.
-- Packs are stored in Azure Blob Storage with SHA256 integrity hash.
IF OBJECT_ID(N'teams.teams_escalation_pack', N'U') IS NULL
CREATE TABLE teams.teams_escalation_pack (
    [id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_escalation_pack PRIMARY KEY DEFAULT NEWID(),
    [case_id] UNIQUEIDENTIFIER NOT NULL CONSTRAINT FK_teams_escalation_pack_teams_case REFERENCES teams.teams_case([id]) ON DELETE CASCADE,
    [kore_id] UNIQUEIDENTIFIER NULL,
    [uetr] UNIQUEIDENTIFIER NULL,
    [trn] NVARCHAR(64) NULL,
    [bank] NVARCHAR(64) NOT NULL,
    [storage_uri] NVARCHAR(2048) NOT NULL,
    [hash_sha256] NVARCHAR(128) NOT NULL,
    [file_size_bytes] BIGINT NOT NULL CONSTRAINT DF_teams_escalation_pack_file_size DEFAULT 0,
    [content_type] NVARCHAR(64) NOT NULL CONSTRAINT DF_teams_escalation_pack_content_type DEFAULT 'application/zip',
    [file_name] NVARCHAR(256) NULL,
    [components_json] NVARCHAR(MAX) NULL,
    [generated_by_aad_id] NVARCHAR(128) NULL,
    [generated_by_display_name] NVARCHAR(256) NULL,
    [correlation_id] UNIQUEIDENTIFIER NULL,
    [download_count] INT NOT NULL CONSTRAINT DF_teams_escalation_pack_download_count DEFAULT 0,
    [last_downloaded_at] DATETIME2 NULL,
    [expires_at] DATETIME2 NULL,
    [created_at] DATETIME2 NOT NULL CONSTRAINT DF_teams_escalation_pack_created_at DEFAULT SYSUTCDATETIME(),
    [row_version] ROWVERSION NOT NULL
);
GO

IF OBJECT_ID(N'teams.teams_escalation_pack', N'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.fn_listextendedproperty(N'MS_Description', N'SCHEMA', N'teams', N'TABLE', N'teams_escalation_pack', NULL, NULL))
BEGIN
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Bank technician escalation packs stored in Azure Blob Storage.',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_escalation_pack';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'Azure Blob Storage URI for the pack ZIP file',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_escalation_pack', @level2type=N'COLUMN', @level2name=N'storage_uri';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'SHA256 hash of the pack file for integrity verification',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_escalation_pack', @level2type=N'COLUMN', @level2name=N'hash_sha256';
    EXEC sys.sp_addextendedproperty @name=N'MS_Description', @value=N'JSON array of pack components: Summary.txt, TransactionEvidence.json, LedgerMap.json, ActionRequest.txt, ComplianceSummary.txt, AuditTrail.json',
        @level0type=N'SCHEMA', @level0name=N'teams', @level1type=N'TABLE', @level1name=N'teams_escalation_pack', @level2type=N'COLUMN', @level2name=N'components_json';
END
GO

-- Indexes for teams_escalation_pack
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_case_created' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
    CREATE INDEX [IX_teams_escalation_pack_case_created] ON teams.teams_escalation_pack ([case_id], [created_at]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_hash' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
    CREATE INDEX [IX_teams_escalation_pack_hash] ON teams.teams_escalation_pack ([hash_sha256]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_bank_created' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
    CREATE INDEX [IX_teams_escalation_pack_bank_created] ON teams.teams_escalation_pack ([bank], [created_at]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_kore_id' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
    CREATE INDEX [IX_teams_escalation_pack_kore_id] ON teams.teams_escalation_pack ([kore_id]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_uetr' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
    CREATE INDEX [IX_teams_escalation_pack_uetr] ON teams.teams_escalation_pack ([uetr]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_teams_escalation_pack_expires' AND object_id = OBJECT_ID(N'teams.teams_escalation_pack'))
    CREATE INDEX [IX_teams_escalation_pack_expires] ON teams.teams_escalation_pack ([expires_at]);
GO

-- =====================================================
-- GRANTS - Schema Permissions
-- =====================================================
-- Grant permissions to the application role (adjust role name as needed)
-- GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::teams TO korenet_app;

-- =====================================================
-- MIGRATION METADATA
-- =====================================================
-- Record migration in a migrations tracking table if it exists
IF OBJECT_ID(N'dbo.__EFMigrationsHistory', N'U') IS NOT NULL
    IF NOT EXISTS (SELECT 1 FROM dbo.__EFMigrationsHistory WHERE MigrationId = N'20260115000000_TeamsIntegrationSchema')
        INSERT INTO dbo.__EFMigrationsHistory (MigrationId, ProductVersion)
        VALUES (N'20260115000000_TeamsIntegrationSchema', N'9.0.0');
GO

-- =====================================================
-- VERIFICATION QUERIES
-- =====================================================
-- Run these queries to verify the migration was successful:
-- SELECT t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id WHERE s.name = 'teams';
-- SELECT i.name FROM sys.indexes i JOIN sys.tables t ON t.object_id = i.object_id JOIN sys.schemas s ON s.schema_id = t.schema_id WHERE s.name = 'teams';
