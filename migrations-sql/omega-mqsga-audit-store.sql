-- omega-mqsga-audit-store.sql
-- Durable store for sealed MQSGA audit reports (IMqsgaAuditStore -> SqlMqsgaAuditStore).
-- Idempotent: safe to run repeatedly.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'omega_mqsga')
    EXEC('CREATE SCHEMA omega_mqsga');
GO

IF OBJECT_ID('omega_mqsga.audits', 'U') IS NULL
BEGIN
    -- One row per sealed MQSGA audit report. Insert-only: the harmonic seal
    -- inside report_json commits to the report's content, and there is no
    -- update path — an audit record is written once, never amended.
    CREATE TABLE omega_mqsga.audits
    (
        audit_id         NVARCHAR(128)   NOT NULL CONSTRAINT PK_omega_mqsga_audits PRIMARY KEY,
        kind             NVARCHAR(64)    NOT NULL,
        subject_id       NVARCHAR(128)   NOT NULL,
        auditor_identity NVARCHAR(256)   NOT NULL,
        outcome          NVARCHAR(64)    NOT NULL,
        audit_complete   BIT             NOT NULL,
        completed_at     DATETIMEOFFSET  NOT NULL,
        report_json      NVARCHAR(MAX)   NOT NULL,
        recorded_at      DATETIMEOFFSET  NOT NULL
    );

    CREATE INDEX IX_omega_mqsga_audits_subject ON omega_mqsga.audits (subject_id, completed_at);
END
GO
