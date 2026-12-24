-- KoreNet Card Program Evidence Register (Azure SQL / SQL Server)
-- Generated: 2026-12-13
-- Description: Append-only evidence register feeding the KoreOne Gate A / Gate B
-- readiness evaluation (spec §18 EVIDENCE_UPLOADED -> VALIDATE_EVIDENCE ->
-- UPDATE_REGISTER). Rows are superseded, never deleted. Recording evidence
-- never grants approval. Idempotent.

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;

IF SCHEMA_ID('teams') IS NULL
    EXEC('CREATE SCHEMA teams');

IF OBJECT_ID('teams.card_program_evidence', 'U') IS NULL
BEGIN
    CREATE TABLE teams.card_program_evidence (
        id                  UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_card_program_evidence PRIMARY KEY,
        program_id          NVARCHAR(64)     NOT NULL,
        gate_kind           NVARCHAR(32)     NOT NULL,
        requirement_code    NVARCHAR(64)     NOT NULL,
        outcome             NVARCHAR(16)     NOT NULL,
        evidence_reference  NVARCHAR(256)    NOT NULL,
        evidence_sha256     NVARCHAR(64)     NOT NULL,
        detail              NVARCHAR(1024)   NULL,
        document_json       NVARCHAR(MAX)    NULL,
        recorded_by         NVARCHAR(128)    NOT NULL,
        recorded_at         DATETIME2        NOT NULL,
        verified_at         DATETIME2        NULL,
        superseded_at       DATETIME2        NULL,
        correlation_id      UNIQUEIDENTIFIER NOT NULL
    );
END;

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_card_program_evidence_current'
               AND object_id = OBJECT_ID('teams.card_program_evidence'))
    CREATE INDEX IX_card_program_evidence_current
        ON teams.card_program_evidence (program_id, gate_kind, requirement_code, superseded_at);
