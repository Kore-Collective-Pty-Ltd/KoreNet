-- KoreNet Teams Integration Schema Migration (Azure SQL / SQL Server)
-- Generated: 2026-11-08
-- Description: MSSQL twin of 20260115_AddTeamsIntegrationSchema.sql.
-- The Teams R1 review release runbook executes migrations through the mssql
-- facade against Azure SQL (KoreNetProd); the PostgreSQL variant remains the
-- reference for the PG-backed test suite. Idempotent: every object is guarded.
-- Single batch: no GO separators (the facade sends the artifact as one request).

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'teams')
    EXEC('CREATE SCHEMA teams');

-- =====================================================
-- TEAMS_CASE - Teams Case Tracking (Root Thread)
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'teams' AND t.name = 'teams_case')
CREATE TABLE teams.teams_case (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_teams_case_id DEFAULT NEWID(),
    kore_id UNIQUEIDENTIFIER NOT NULL,
    uetr UNIQUEIDENTIFIER NULL,
    trn NVARCHAR(64) NULL,
    bank NVARCHAR(64) NOT NULL,
    severity INT NOT NULL CONSTRAINT DF_teams_case_severity DEFAULT 1,
    state INT NOT NULL CONSTRAINT DF_teams_case_state DEFAULT 0,
    current_milestone NVARCHAR(32) NULL,
    teams_team_id NVARCHAR(128) NOT NULL,
    teams_channel_id NVARCHAR(128) NOT NULL,
    teams_message_id NVARCHAR(128) NULL,
    teams_web_url NVARCHAR(1024) NULL,
    amount DECIMAL(18,4) NOT NULL CONSTRAINT DF_teams_case_amount DEFAULT 0,
    currency NVARCHAR(3) NOT NULL CONSTRAINT DF_teams_case_currency DEFAULT 'ZAR',
    human_summary NVARCHAR(2000) NULL,
    next_action NVARCHAR(500) NULL,
    pack_url NVARCHAR(1024) NULL,
    case_url NVARCHAR(1024) NULL,
    correlation_id UNIQUEIDENTIFIER NULL,
    event_type NVARCHAR(64) NULL,
    metadata_json NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT DF_teams_case_created DEFAULT SYSDATETIMEOFFSET(),
    updated_at DATETIMEOFFSET NULL,
    resolved_at DATETIMEOFFSET NULL,
    resolved_by NVARCHAR(256) NULL,
    resolution_proof NVARCHAR(1024) NULL,
    row_version VARBINARY(MAX) NULL,
    CONSTRAINT PK_teams_case PRIMARY KEY (id),
    CONSTRAINT CK_teams_case_valid_state CHECK (state IN (0, 1, 2, 3, 4, 5, 6, 7, 8)),
    CONSTRAINT CK_teams_case_valid_severity CHECK (severity IN (0, 1, 2))
);

-- State values: 0=OPEN, 1=AWAITING_TRACE, 2=AWAITING_APPROVAL, 3=APPROVED, 4=EXECUTING, 5=RESOLVED, 6=REJECTED, 7=EXPIRED, 8=CANCELLED
-- Severity values: 0=INFO, 1=WARN, 2=CRITICAL

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_kore_id' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_kore_id ON teams.teams_case (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_uetr' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_uetr ON teams.teams_case (uetr);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_trn' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_trn ON teams.teams_case (trn);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_bank_state' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_bank_state ON teams.teams_case (bank, state);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_channel_message' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_channel_message ON teams.teams_case (teams_channel_id, teams_message_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_state_created' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_state_created ON teams.teams_case (state, created_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_correlation_id' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_correlation_id ON teams.teams_case (correlation_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_case_created_at' AND object_id = OBJECT_ID('teams.teams_case'))
    CREATE INDEX IX_teams_case_created_at ON teams.teams_case (created_at);

-- =====================================================
-- TEAMS_APPROVAL - Approval Request Tracking
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'teams' AND t.name = 'teams_approval')
CREATE TABLE teams.teams_approval (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_teams_approval_id DEFAULT NEWID(),
    case_id UNIQUEIDENTIFIER NOT NULL,
    action_name NVARCHAR(64) NOT NULL,
    action_hash NVARCHAR(128) NOT NULL,
    required_groups NVARCHAR(1024) NOT NULL,
    status INT NOT NULL CONSTRAINT DF_teams_approval_status DEFAULT 0,
    requested_by_aad_id NVARCHAR(128) NULL,
    requested_by_display_name NVARCHAR(256) NULL,
    correlation_id UNIQUEIDENTIFIER NULL,
    context_json NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT DF_teams_approval_created DEFAULT SYSDATETIMEOFFSET(),
    expires_at DATETIMEOFFSET NULL,
    completed_at DATETIMEOFFSET NULL,
    final_status_reason NVARCHAR(1024) NULL,
    row_version VARBINARY(MAX) NULL,
    CONSTRAINT PK_teams_approval PRIMARY KEY (id),
    CONSTRAINT FK_teams_approval_case FOREIGN KEY (case_id) REFERENCES teams.teams_case(id) ON DELETE CASCADE,
    CONSTRAINT CK_teams_approval_valid_status CHECK (status IN (0, 1, 2, 3, 4))
);

-- Status values: 0=PENDING, 1=APPROVED, 2=REJECTED, 3=EXPIRED, 4=CANCELLED

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_case_status' AND object_id = OBJECT_ID('teams.teams_approval'))
    CREATE INDEX IX_teams_approval_case_status ON teams.teams_approval (case_id, status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_status_created' AND object_id = OBJECT_ID('teams.teams_approval'))
    CREATE INDEX IX_teams_approval_status_created ON teams.teams_approval (status, created_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_expires' AND object_id = OBJECT_ID('teams.teams_approval'))
    CREATE INDEX IX_teams_approval_expires ON teams.teams_approval (expires_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_correlation_id' AND object_id = OBJECT_ID('teams.teams_approval'))
    CREATE INDEX IX_teams_approval_correlation_id ON teams.teams_approval (correlation_id);

-- =====================================================
-- TEAMS_APPROVAL_DECISION - Individual Approval Decisions
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'teams' AND t.name = 'teams_approval_decision')
CREATE TABLE teams.teams_approval_decision (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_teams_approval_decision_id DEFAULT NEWID(),
    approval_id UNIQUEIDENTIFIER NOT NULL,
    actor_aad_id NVARCHAR(128) NOT NULL,
    actor_display_name NVARCHAR(256) NOT NULL,
    actor_group NVARCHAR(128) NOT NULL,
    decision INT NOT NULL,
    reason NVARCHAR(1024) NULL,
    correlation_id UNIQUEIDENTIFIER NULL,
    [timestamp] DATETIMEOFFSET NOT NULL CONSTRAINT DF_teams_approval_decision_ts DEFAULT SYSDATETIMEOFFSET(),
    row_version VARBINARY(MAX) NULL,
    actor_aad_id_norm AS LOWER(actor_aad_id) PERSISTED,
    actor_group_norm AS LOWER(actor_group) PERSISTED,
    CONSTRAINT PK_teams_approval_decision PRIMARY KEY (id),
    CONSTRAINT FK_teams_approval_decision_approval FOREIGN KEY (approval_id) REFERENCES teams.teams_approval(id) ON DELETE CASCADE,
    CONSTRAINT CK_teams_approval_decision_valid CHECK (decision IN (1, 2)),
    CONSTRAINT UQ_teams_approval_decision_actor UNIQUE (approval_id, actor_aad_id)
);

-- Decision values: 1=APPROVE, 2=REJECT

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_decision_approval' AND object_id = OBJECT_ID('teams.teams_approval_decision'))
    CREATE INDEX IX_teams_approval_decision_approval ON teams.teams_approval_decision (approval_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_decision_actor' AND object_id = OBJECT_ID('teams.teams_approval_decision'))
    CREATE INDEX IX_teams_approval_decision_actor ON teams.teams_approval_decision (actor_aad_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_decision_group_decision' AND object_id = OBJECT_ID('teams.teams_approval_decision'))
    CREATE INDEX IX_teams_approval_decision_group_decision ON teams.teams_approval_decision (actor_group, decision);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_decision_timestamp' AND object_id = OBJECT_ID('teams.teams_approval_decision'))
    CREATE INDEX IX_teams_approval_decision_timestamp ON teams.teams_approval_decision ([timestamp]);

-- =====================================================
-- TEAMS_AUDIT_LOG - Audit Trail for All Actions
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'teams' AND t.name = 'teams_audit_log')
CREATE TABLE teams.teams_audit_log (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_teams_audit_log_id DEFAULT NEWID(),
    case_id UNIQUEIDENTIFIER NULL,
    actor_aad_id NVARCHAR(128) NULL,
    actor_display_name NVARCHAR(256) NULL,
    actor_role NVARCHAR(64) NULL,
    action NVARCHAR(128) NOT NULL,
    action_category NVARCHAR(64) NULL,
    payload_json NVARCHAR(MAX) NULL,
    response_json NVARCHAR(MAX) NULL,
    correlation_id UNIQUEIDENTIFIER NOT NULL,
    success BIT NOT NULL,
    error NVARCHAR(MAX) NULL,
    error_code NVARCHAR(64) NULL,
    duration_ms INT NULL,
    source_ip NVARCHAR(64) NULL,
    user_agent NVARCHAR(512) NULL,
    teams_channel_id NVARCHAR(128) NULL,
    teams_message_id NVARCHAR(128) NULL,
    [timestamp] DATETIMEOFFSET NOT NULL CONSTRAINT DF_teams_audit_log_ts DEFAULT SYSDATETIMEOFFSET(),
    CONSTRAINT PK_teams_audit_log PRIMARY KEY (id),
    CONSTRAINT FK_teams_audit_log_case FOREIGN KEY (case_id) REFERENCES teams.teams_case(id) ON DELETE SET NULL
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_audit_log_case_timestamp' AND object_id = OBJECT_ID('teams.teams_audit_log'))
    CREATE INDEX IX_teams_audit_log_case_timestamp ON teams.teams_audit_log (case_id, [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_audit_log_correlation' AND object_id = OBJECT_ID('teams.teams_audit_log'))
    CREATE INDEX IX_teams_audit_log_correlation ON teams.teams_audit_log (correlation_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_audit_log_actor_timestamp' AND object_id = OBJECT_ID('teams.teams_audit_log'))
    CREATE INDEX IX_teams_audit_log_actor_timestamp ON teams.teams_audit_log (actor_aad_id, [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_audit_log_action_timestamp' AND object_id = OBJECT_ID('teams.teams_audit_log'))
    CREATE INDEX IX_teams_audit_log_action_timestamp ON teams.teams_audit_log (action, [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_audit_log_success_timestamp' AND object_id = OBJECT_ID('teams.teams_audit_log'))
    CREATE INDEX IX_teams_audit_log_success_timestamp ON teams.teams_audit_log (success, [timestamp]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_audit_log_action_category' AND object_id = OBJECT_ID('teams.teams_audit_log'))
    CREATE INDEX IX_teams_audit_log_action_category ON teams.teams_audit_log (action_category);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_audit_log_timestamp' AND object_id = OBJECT_ID('teams.teams_audit_log'))
    CREATE INDEX IX_teams_audit_log_timestamp ON teams.teams_audit_log ([timestamp]);

-- =====================================================
-- TEAMS_ESCALATION_PACK - Bank Technician Packs
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'teams' AND t.name = 'teams_escalation_pack')
CREATE TABLE teams.teams_escalation_pack (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_teams_escalation_pack_id DEFAULT NEWID(),
    case_id UNIQUEIDENTIFIER NOT NULL,
    kore_id UNIQUEIDENTIFIER NULL,
    uetr UNIQUEIDENTIFIER NULL,
    trn NVARCHAR(64) NULL,
    bank NVARCHAR(64) NOT NULL,
    storage_uri NVARCHAR(2048) NOT NULL,
    hash_sha256 NVARCHAR(128) NOT NULL,
    file_size_bytes BIGINT NOT NULL CONSTRAINT DF_teams_escalation_pack_size DEFAULT 0,
    content_type NVARCHAR(64) NOT NULL CONSTRAINT DF_teams_escalation_pack_ctype DEFAULT 'application/zip',
    file_name NVARCHAR(256) NULL,
    components_json NVARCHAR(MAX) NULL,
    generated_by_aad_id NVARCHAR(128) NULL,
    generated_by_display_name NVARCHAR(256) NULL,
    correlation_id UNIQUEIDENTIFIER NULL,
    download_count INT NOT NULL CONSTRAINT DF_teams_escalation_pack_dl DEFAULT 0,
    last_downloaded_at DATETIMEOFFSET NULL,
    expires_at DATETIMEOFFSET NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT DF_teams_escalation_pack_created DEFAULT SYSDATETIMEOFFSET(),
    row_version VARBINARY(MAX) NULL,
    CONSTRAINT PK_teams_escalation_pack PRIMARY KEY (id),
    CONSTRAINT FK_teams_escalation_pack_case FOREIGN KEY (case_id) REFERENCES teams.teams_case(id) ON DELETE CASCADE
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_escalation_pack_case_created' AND object_id = OBJECT_ID('teams.teams_escalation_pack'))
    CREATE INDEX IX_teams_escalation_pack_case_created ON teams.teams_escalation_pack (case_id, created_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_escalation_pack_hash' AND object_id = OBJECT_ID('teams.teams_escalation_pack'))
    CREATE INDEX IX_teams_escalation_pack_hash ON teams.teams_escalation_pack (hash_sha256);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_escalation_pack_bank_created' AND object_id = OBJECT_ID('teams.teams_escalation_pack'))
    CREATE INDEX IX_teams_escalation_pack_bank_created ON teams.teams_escalation_pack (bank, created_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_escalation_pack_kore_id' AND object_id = OBJECT_ID('teams.teams_escalation_pack'))
    CREATE INDEX IX_teams_escalation_pack_kore_id ON teams.teams_escalation_pack (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_escalation_pack_uetr' AND object_id = OBJECT_ID('teams.teams_escalation_pack'))
    CREATE INDEX IX_teams_escalation_pack_uetr ON teams.teams_escalation_pack (uetr);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_escalation_pack_expires' AND object_id = OBJECT_ID('teams.teams_escalation_pack'))
    CREATE INDEX IX_teams_escalation_pack_expires ON teams.teams_escalation_pack (expires_at);
