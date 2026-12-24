-- KoreNet Card Program Human-Approval Gates (Azure SQL / SQL Server)
-- Generated: 2026-12-13
-- Description: Durable state for the KoreOne Gate A (BIN production go-live) and
-- Gate B (card activation) human-approval gates. One row per gate kind and card
-- program binds the M365 approval decision to the immutable readiness report,
-- the approved configuration SHA-256 and the runtime execution receipts.
-- Idempotent.

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;

IF SCHEMA_ID('teams') IS NULL
    EXEC('CREATE SCHEMA teams');

IF OBJECT_ID('teams.card_program_gate', 'U') IS NULL
BEGIN
    CREATE TABLE teams.card_program_gate (
        id                              UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_card_program_gate PRIMARY KEY,
        gate_kind                       NVARCHAR(32)     NOT NULL,
        program_id                      NVARCHAR(64)     NOT NULL,
        readiness_status                NVARCHAR(16)     NOT NULL,
        readiness_report_sha256         NVARCHAR(64)     NULL,
        readiness_report_json           NVARCHAR(MAX)    NULL,
        evaluated_at                    DATETIME2        NULL,
        attempt_number                  INT              NOT NULL,
        approval_request_id             UNIQUEIDENTIFIER NULL,
        approval_reference              NVARCHAR(32)     NULL,
        bound_configuration_id          NVARCHAR(128)    NULL,
        bound_configuration_sha256      NVARCHAR(64)     NULL,
        bound_scope_sha256              NVARCHAR(64)     NULL,
        approved_change_scope_json      NVARCHAR(MAX)    NULL,
        bound_readiness_report_sha256   NVARCHAR(64)     NULL,
        approval_state                  NVARCHAR(24)     NOT NULL,
        approval_state_reason           NVARCHAR(512)    NULL,
        approval_requested_at           DATETIME2        NULL,
        approval_expires_at             DATETIME2        NULL,
        execution_state                 NVARCHAR(32)     NOT NULL,
        production_status               NVARCHAR(24)     NOT NULL,
        execution_started_at            DATETIME2        NULL,
        execution_completed_at          DATETIME2        NULL,
        execution_receipt_json          NVARCHAR(MAX)    NULL,
        execution_idempotency_key       NVARCHAR(256)    NULL,
        execution_approval_reference    NVARCHAR(32)     NULL,
        execution_configuration_sha256  NVARCHAR(64)     NULL,
        last_correlation_id             UNIQUEIDENTIFIER NOT NULL,
        updated_at                      DATETIME2        NOT NULL,
        version                         INT              NOT NULL
    );
END;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_card_program_gate_kind_program'
               AND object_id = OBJECT_ID('teams.card_program_gate'))
    CREATE UNIQUE INDEX UX_card_program_gate_kind_program
        ON teams.card_program_gate (gate_kind, program_id);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_card_program_gate_approval_reference'
               AND object_id = OBJECT_ID('teams.card_program_gate'))
    CREATE INDEX IX_card_program_gate_approval_reference
        ON teams.card_program_gate (approval_reference);
