-- =====================================================================
-- Universal Onboarding — Resilience fragment (§42/§43/§45)
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: sql/001_universal_onboarding_mssql.sql (dsm schema).
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- dsm.dr_test_records (append-only DR test evidence, §42) ----------
CREATE TABLE dsm.dr_test_records (
    record_id      uniqueidentifier NOT NULL CONSTRAINT PK_dr_test_records PRIMARY KEY DEFAULT NEWID(),
    onboarding_id  nvarchar(64)   NOT NULL,
    dsm_id         uniqueidentifier NULL CONSTRAINT FK_dr_tests_dsm
                   REFERENCES dsm.desired_state_manifests (dsm_id),
    result         nvarchar(8)    NOT NULL
                   CONSTRAINT CK_dr_tests_result CHECK (result IN ('pass','fail')),
    evidence_ref   nvarchar(1024) NOT NULL CONSTRAINT DF_dr_tests_evidence DEFAULT '',
    tested_by      nvarchar(256)  NOT NULL,
    tested_at      datetime2      NOT NULL CONSTRAINT DF_dr_tests_at DEFAULT SYSUTCDATETIME(),
    row_version    rowversion     NOT NULL
);
CREATE INDEX IX_dr_tests_onboarding ON dsm.dr_test_records (onboarding_id, tested_at DESC);
CREATE INDEX IX_dr_tests_dsm ON dsm.dr_test_records (dsm_id);
GO
