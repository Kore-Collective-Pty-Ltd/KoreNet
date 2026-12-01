-- KoreNet Universal M365 Approval Engine Schema (Azure SQL / MSSQL)
-- Generated: 2026-10-31
-- Description: MSSQL variant of 20261031_AddM365UniversalApprovalSchema.sql.
-- The deployed KoreNet data-access connection (ConnectionStrings__FabricDb ->
-- KoreNetProd on Azure SQL) is SqlClient format; these tables carry the
-- universal approval workflow plus the standard teams audit/outbox tables the
-- DbContext SaveChanges mirror writes to. JSON payloads use NVARCHAR(MAX).
-- Idempotent: guarded by IF NOT EXISTS on every object.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'teams')
    EXEC('CREATE SCHEMA teams');
GO

-- =====================================================
-- teams_audit_log - standard audit log (outbox mirror source)
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'teams_audit_log' AND schema_id = SCHEMA_ID('teams'))
CREATE TABLE teams.teams_audit_log (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_audit_log PRIMARY KEY,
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
    [timestamp] DATETIMEOFFSET NOT NULL
);
GO

-- =====================================================
-- teams_approval_outbox - notification fan-out queue
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'teams_approval_outbox' AND schema_id = SCHEMA_ID('teams'))
CREATE TABLE teams.teams_approval_outbox (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_teams_approval_outbox PRIMARY KEY
        CONSTRAINT FK_teams_approval_outbox_audit REFERENCES teams.teams_audit_log(id),
    correlation_id UNIQUEIDENTIFIER NOT NULL,
    event_type NVARCHAR(128) NOT NULL,
    is_error BIT NOT NULL,
    created_at DATETIMEOFFSET NOT NULL,
    next_attempt_at DATETIMEOFFSET NOT NULL,
    bus_delivered BIT NOT NULL CONSTRAINT DF_outbox_bus DEFAULT 0,
    teams_delivered BIT NOT NULL CONSTRAINT DF_outbox_teams DEFAULT 0,
    attempts INT NOT NULL CONSTRAINT DF_outbox_attempts DEFAULT 0,
    last_error NVARCHAR(256) NULL
);
GO

-- =====================================================
-- m365_approval_request - universal approval request root
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'm365_approval_request' AND schema_id = SCHEMA_ID('teams'))
CREATE TABLE teams.m365_approval_request (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_m365_request PRIMARY KEY CONSTRAINT DF_m365_request_id DEFAULT NEWID(),
    reference NVARCHAR(32) NOT NULL,
    dedup_key NVARCHAR(128) NOT NULL,
    title NVARCHAR(256) NOT NULL,
    details NVARCHAR(4000) NULL,
    configuration_id NVARCHAR(128) NOT NULL,
    configuration_sha256 NVARCHAR(64) NULL,
    environment NVARCHAR(32) NOT NULL CONSTRAINT DF_m365_request_env DEFAULT 'PRODUCTION',
    approval_type NVARCHAR(40) NOT NULL,
    four_eyes_required BIT NOT NULL CONSTRAINT DF_m365_request_four_eyes DEFAULT 0,
    requesting_agent_id NVARCHAR(64) NOT NULL,
    requesting_agent_name NVARCHAR(128) NULL,
    requested_by_aad_id NVARCHAR(128) NULL,
    requested_by_display_name NVARCHAR(256) NULL,
    conversation_ref_json NVARCHAR(4000) NULL,
    spec_json NVARCHAR(MAX) NOT NULL,
    current_stage_index INT NOT NULL CONSTRAINT DF_m365_request_stage DEFAULT 0,
    status INT NOT NULL CONSTRAINT DF_m365_request_status DEFAULT 0,
    request_hash NVARCHAR(64) NOT NULL,
    audit_head_hash NVARCHAR(64) NULL,
    resume_token NVARCHAR(128) NULL,
    correlation_id UNIQUEIDENTIFIER NULL,
    causation_id UNIQUEIDENTIFIER NULL,
    created_at DATETIMEOFFSET NOT NULL CONSTRAINT DF_m365_request_created DEFAULT SYSDATETIMEOFFSET(),
    expires_at DATETIMEOFFSET NULL,
    completed_at DATETIMEOFFSET NULL,
    final_status_reason NVARCHAR(1024) NULL,
    row_version VARBINARY(MAX) NULL,
    CONSTRAINT CK_m365_approval_request_status CHECK (status IN (0, 1, 2, 3, 4, 5, 6))
);
GO

-- Status: 0=PENDING, 1=APPROVED, 2=REJECTED, 3=EXPIRED, 4=CANCELLED,
--         5=CHANGES_REQUESTED, 6=REVOKED

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_m365_approval_request_reference')
    CREATE UNIQUE INDEX UX_m365_approval_request_reference ON teams.m365_approval_request(reference);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_m365_approval_request_dedup')
    CREATE UNIQUE INDEX UX_m365_approval_request_dedup ON teams.m365_approval_request(dedup_key);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_request_status_created')
    CREATE INDEX IX_m365_approval_request_status_created ON teams.m365_approval_request(status, created_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_request_expires')
    CREATE INDEX IX_m365_approval_request_expires ON teams.m365_approval_request(expires_at);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_request_configuration')
    CREATE INDEX IX_m365_approval_request_configuration ON teams.m365_approval_request(configuration_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_request_agent')
    CREATE INDEX IX_m365_approval_request_agent ON teams.m365_approval_request(requesting_agent_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_request_correlation')
    CREATE INDEX IX_m365_approval_request_correlation ON teams.m365_approval_request(correlation_id);
GO

-- =====================================================
-- m365_approval_stage - stage definitions per request
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'm365_approval_stage' AND schema_id = SCHEMA_ID('teams'))
CREATE TABLE teams.m365_approval_stage (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_m365_stage PRIMARY KEY CONSTRAINT DF_m365_stage_id DEFAULT NEWID(),
    request_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT FK_m365_stage_request
        REFERENCES teams.m365_approval_request(id) ON DELETE CASCADE,
    stage_index INT NOT NULL,
    name NVARCHAR(128) NOT NULL,
    mode NVARCHAR(16) NOT NULL CONSTRAINT DF_m365_stage_mode DEFAULT 'all',
    quorum INT NOT NULL CONSTRAINT DF_m365_stage_quorum DEFAULT 1,
    approvers_json NVARCHAR(MAX) NOT NULL CONSTRAINT DF_m365_stage_approvers DEFAULT '[]',
    condition_json NVARCHAR(MAX) NULL,
    status INT NOT NULL CONSTRAINT DF_m365_stage_status DEFAULT 0,
    activated_at DATETIMEOFFSET NULL,
    completed_at DATETIMEOFFSET NULL,
    teams_team_id NVARCHAR(128) NULL,
    teams_channel_id NVARCHAR(128) NULL,
    teams_message_id NVARCHAR(128) NULL,
    teams_web_url NVARCHAR(1024) NULL,
    CONSTRAINT CK_m365_approval_stage_status CHECK (status IN (0, 1, 2, 3, 4, 5, 6)),
    CONSTRAINT CK_m365_approval_stage_quorum CHECK (quorum >= 1)
);
GO

-- Stage status: 0=WAITING, 1=ACTIVE, 2=APPROVED, 3=REJECTED, 4=SKIPPED,
--               5=EXPIRED, 6=CHANGES_REQUESTED

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_stage_request_index')
    CREATE UNIQUE INDEX IX_m365_approval_stage_request_index ON teams.m365_approval_stage(request_id, stage_index);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_stage_status')
    CREATE INDEX IX_m365_approval_stage_status ON teams.m365_approval_stage(status);
GO

-- =====================================================
-- m365_approval_decision - authenticated approver decisions
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'm365_approval_decision' AND schema_id = SCHEMA_ID('teams'))
CREATE TABLE teams.m365_approval_decision (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_m365_decision PRIMARY KEY CONSTRAINT DF_m365_decision_id DEFAULT NEWID(),
    request_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT FK_m365_decision_request
        REFERENCES teams.m365_approval_request(id),
    stage_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT FK_m365_decision_stage
        REFERENCES teams.m365_approval_stage(id),
    actor_aad_id NVARCHAR(128) NOT NULL,
    actor_display_name NVARCHAR(256) NULL,
    decision INT NOT NULL,
    [comment] NVARCHAR(2000) NULL,
    delegated_for_aad_id NVARCHAR(128) NULL,
    decision_hash NVARCHAR(64) NOT NULL,
    decided_at DATETIMEOFFSET NOT NULL CONSTRAINT DF_m365_decision_decided DEFAULT SYSDATETIMEOFFSET(),
    correlation_id UNIQUEIDENTIFIER NULL,
    CONSTRAINT CK_m365_approval_decision_decision CHECK (decision IN (1, 2, 3))
);
GO

-- Decision: 1=APPROVE, 2=REJECT, 3=REQUEST_CHANGES
-- Note: request_id FK has no cascade (stage_id already cascades the request
-- chain; SQL Server forbids multiple cascade paths).

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_decision_unique_actor')
    CREATE UNIQUE INDEX IX_m365_approval_decision_unique_actor
        ON teams.m365_approval_decision(request_id, stage_id, actor_aad_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_decision_stage')
    CREATE INDEX IX_m365_approval_decision_stage ON teams.m365_approval_decision(stage_id);
GO

-- =====================================================
-- m365_approval_audit - hash-chained verifiable audit
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'm365_approval_audit' AND schema_id = SCHEMA_ID('teams'))
CREATE TABLE teams.m365_approval_audit (
    id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_m365_audit PRIMARY KEY CONSTRAINT DF_m365_audit_id DEFAULT NEWID(),
    request_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT FK_m365_audit_request
        REFERENCES teams.m365_approval_request(id) ON DELETE CASCADE,
    seq BIGINT NOT NULL,
    event_type NVARCHAR(64) NOT NULL,
    actor_aad_id NVARCHAR(128) NULL,
    payload_json NVARCHAR(MAX) NULL,
    prev_hash NVARCHAR(64) NOT NULL,
    event_hash NVARCHAR(64) NOT NULL,
    timestamp_utc DATETIMEOFFSET NOT NULL CONSTRAINT DF_m365_audit_ts DEFAULT SYSDATETIMEOFFSET(),
    correlation_id UNIQUEIDENTIFIER NULL
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_audit_request_seq')
    CREATE UNIQUE INDEX IX_m365_approval_audit_request_seq ON teams.m365_approval_audit(request_id, seq);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_m365_approval_audit_correlation')
    CREATE INDEX IX_m365_approval_audit_correlation ON teams.m365_approval_audit(correlation_id);
GO
