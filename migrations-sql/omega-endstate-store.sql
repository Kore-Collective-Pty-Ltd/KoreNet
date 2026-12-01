-- omega-endstate-store.sql
-- Durable store for KoreNet.OmegaEngine/EndState (IEndStateEvidenceStore -> SqlEndStateEvidenceStore).
-- Idempotent: safe to run repeatedly.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'omega_endstate')
    EXEC('CREATE SCHEMA omega_endstate');
GO

IF OBJECT_ID('omega_endstate.evidence', 'U') IS NULL
BEGIN
    -- Append-only evidence record: every submission and every verification
    -- transition inserts a new row, so the table itself is the audit trail.
    -- LoadAsync reads the latest row per catalogue_id.
    -- source/submitted_by record provenance ("probe:<capabilityId>:<digest>"
    -- or "operator:<identity>"); verification/verified_by record the
    -- independent-verifier transition; mqsga_audit_id references the sealed
    -- MQSGA audit (omega_mqsga.audits) backing the certification criterion.
    CREATE TABLE omega_endstate.evidence
    (
        id                       BIGINT           IDENTITY(1,1) CONSTRAINT PK_omega_endstate_evidence PRIMARY KEY,
        catalogue_id             NVARCHAR(128)   NOT NULL,
        assessed                 BIT             NOT NULL,
        implementation           NVARCHAR(32)    NOT NULL,
        acceptance_json          NVARCHAR(MAX)   NOT NULL,
        external_blockers_json   NVARCHAR(MAX)   NOT NULL,
        compliance_findings_json NVARCHAR(MAX)   NOT NULL,
        failure_findings_json    NVARCHAR(MAX)   NOT NULL,
        source                   NVARCHAR(256)   NULL,
        submitted_by             NVARCHAR(256)   NULL,
        verification             NVARCHAR(32)    NOT NULL CONSTRAINT DF_omega_endstate_verification DEFAULT 'Asserted',
        verified_by              NVARCHAR(256)   NULL,
        verification_reason      NVARCHAR(MAX)   NULL,
        mqsga_audit_id           NVARCHAR(128)   NULL,
        recorded_at              DATETIMEOFFSET  NOT NULL
    );

    CREATE INDEX IX_omega_endstate_evidence_entry ON omega_endstate.evidence (catalogue_id, id DESC);
END
GO

IF OBJECT_ID('omega_endstate.remediation_actions', 'U') IS NULL
BEGIN
    -- §6 append-only remediation history: every repair attempt with actor and
    -- outcome, so the same unsuccessful repair is never silently repeated.
    CREATE TABLE omega_endstate.remediation_actions
    (
        id           BIGINT          IDENTITY(1,1) CONSTRAINT PK_omega_endstate_remediation PRIMARY KEY,
        action_id    NVARCHAR(128)   NOT NULL,
        catalogue_id NVARCHAR(128)   NOT NULL,
        action       NVARCHAR(512)   NOT NULL,
        actor        NVARCHAR(256)   NOT NULL,
        outcome      NVARCHAR(32)    NOT NULL,
        detail       NVARCHAR(MAX)   NULL,
        recorded_at  DATETIMEOFFSET  NOT NULL
    );

    CREATE INDEX IX_omega_endstate_remediation_entry ON omega_endstate.remediation_actions (catalogue_id, id DESC);
END
GO
