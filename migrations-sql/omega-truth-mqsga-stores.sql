-- omega-truth-mqsga-stores.sql
-- Durable stores for KoreNet.OmegaEngine/TruthMesh (SqlTruthStore) and
-- KoreNet.OmegaEngine/Mqsga (SqlMqsgaAuditStore).
-- Idempotent: safe to run repeatedly.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'omega_truth')
    EXEC('CREATE SCHEMA omega_truth');
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'omega_mqsga')
    EXEC('CREATE SCHEMA omega_mqsga');
GO

-- omega_truth.objects — one row per committed TruthObject version.
-- PK on (event_id, version) makes a committed version immutable; the
-- commitment column is the cryptographic audit anchor.
IF OBJECT_ID('omega_truth.objects', 'U') IS NULL
BEGIN
    CREATE TABLE omega_truth.objects
    (
        event_id        NVARCHAR(128)   NOT NULL,
        version         INT             NOT NULL,
        transaction_id  NVARCHAR(128)   NOT NULL,
        commitment      NVARCHAR(64)    NOT NULL,
        object_json     NVARCHAR(MAX)   NOT NULL,
        recorded_at     DATETIMEOFFSET  NOT NULL,
        CONSTRAINT PK_omega_truth_objects PRIMARY KEY (event_id, version)
    );

    CREATE INDEX IX_omega_truth_objects_recorded
        ON omega_truth.objects (recorded_at, event_id, version);

    CREATE INDEX IX_omega_truth_objects_commitment
        ON omega_truth.objects (commitment);
END
GO

-- omega_mqsga.audits — one row per completed MQSGA audit report.
-- Reports are immutable: PK violation surfaces as an error; never upsert.
IF OBJECT_ID('omega_mqsga.audits', 'U') IS NULL
BEGIN
    CREATE TABLE omega_mqsga.audits
    (
        audit_id          NVARCHAR(128)   NOT NULL CONSTRAINT PK_omega_mqsga_audits PRIMARY KEY,
        kind              NVARCHAR(64)    NOT NULL,
        subject_id        NVARCHAR(256)   NOT NULL,
        auditor_identity  NVARCHAR(256)   NOT NULL,
        outcome           NVARCHAR(64)    NOT NULL,
        audit_complete    BIT             NOT NULL,
        completed_at      DATETIMEOFFSET  NOT NULL,
        report_json       NVARCHAR(MAX)   NOT NULL,
        recorded_at       DATETIMEOFFSET  NOT NULL
    );

    CREATE INDEX IX_omega_mqsga_audits_subject
        ON omega_mqsga.audits (subject_id, completed_at, audit_id);

    CREATE INDEX IX_omega_mqsga_audits_completed
        ON omega_mqsga.audits (completed_at DESC, audit_id);
END
GO
