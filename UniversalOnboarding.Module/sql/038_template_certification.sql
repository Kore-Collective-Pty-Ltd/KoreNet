-- =====================================================================
-- §38 Template Certification — certification run ledger
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: 001_universal_onboarding_mssql.sql (registry schema,
--             registry.templates for the template_key FK).
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- registry.template_certification_runs ----------
CREATE TABLE registry.template_certification_runs (
    run_id                 uniqueidentifier NOT NULL CONSTRAINT PK_template_certification_runs PRIMARY KEY DEFAULT NEWID(),
    template_key           nvarchar(128)  NOT NULL,
    run_at                 datetime2      NOT NULL CONSTRAINT DF_tcr_run_at DEFAULT SYSUTCDATETIME(),
    checks_json            nvarchar(max)  NOT NULL CONSTRAINT DF_tcr_checks DEFAULT '[]',
    passed                 bit            NOT NULL CONSTRAINT DF_tcr_passed DEFAULT 0,
    status                 nvarchar(32)   NOT NULL CONSTRAINT DF_tcr_status DEFAULT 'FAILED'
                           CONSTRAINT CK_tcr_status CHECK (status IN ('PASSED','FAILED')),
    run_by                 nvarchar(256)  NOT NULL CONSTRAINT DF_tcr_run_by DEFAULT '',
    row_version            rowversion     NOT NULL,
    CONSTRAINT FK_tcr_template FOREIGN KEY (template_key)
        REFERENCES registry.templates (template_key)
);
CREATE INDEX IX_tcr_template_run_at ON registry.template_certification_runs (template_key, run_at DESC);
GO
