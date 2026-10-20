-- =====================================================================
-- Safe Decommissioning (§44) — MSSQL / Azure SQL schema fragment.
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: sql/001_universal_onboarding_mssql.sql (schema onboarding).
-- Pipeline: REQUEST OFFBOARD → IMPACT ANALYSIS → RETENTION CHECK →
--   REGULATORY CHECK → MSSQL BACKUP → APPROVAL → REVOKE ACCESS →
--   DEACTIVATE → ARCHIVE → DECOMMISSION.
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- onboarding.decommissioning_cases (temporal) ----------
CREATE TABLE onboarding.decommissioning_cases (
    case_id          uniqueidentifier NOT NULL CONSTRAINT PK_decommissioning_cases PRIMARY KEY DEFAULT NEWID(),
    onboarding_id    nvarchar(64)   NOT NULL,
    tenant_id        nvarchar(64)   NOT NULL CONSTRAINT DF_dcase_tenant DEFAULT '',
    state            nvarchar(32)   NOT NULL CONSTRAINT DF_dcase_state DEFAULT 'REQUESTED'
                     CONSTRAINT CK_dcase_state CHECK (state IN
                        ('REQUESTED','IMPACT_ANALYSIS','RETENTION_CHECK','REGULATORY_CHECK',
                         'BACKUP_COMPLETE','AWAITING_APPROVAL','APPROVED','REVOKING',
                         'DEACTIVATED','ARCHIVED','DECOMMISSIONED','REJECTED')),
    impact_json      nvarchar(max)  NOT NULL CONSTRAINT DF_dcase_impact DEFAULT '{}',
    retention_json   nvarchar(max)  NOT NULL CONSTRAINT DF_dcase_retention DEFAULT '{}',
    regulatory_json  nvarchar(max)  NOT NULL CONSTRAINT DF_dcase_regulatory DEFAULT '{}',
    backup_ref       nvarchar(256)  NOT NULL CONSTRAINT DF_dcase_backup DEFAULT '',
    reason           nvarchar(1024) NOT NULL CONSTRAINT DF_dcase_reason DEFAULT '',
    requested_by     nvarchar(256)  NOT NULL,
    decided_by       nvarchar(256)  NULL,
    created_at       datetime2      NOT NULL CONSTRAINT DF_dcase_created DEFAULT SYSUTCDATETIME(),
    updated_at       datetime2      NOT NULL CONSTRAINT DF_dcase_updated DEFAULT SYSUTCDATETIME(),
    decided_at       datetime2      NULL,
    completed_at     datetime2      NULL,
    valid_from       datetime2 GENERATED ALWAYS AS ROW START NOT NULL,
    valid_to         datetime2 GENERATED ALWAYS AS ROW END   NOT NULL,
    row_version      rowversion     NOT NULL,
    CONSTRAINT CK_dcase_impact_json CHECK (ISJSON(impact_json) = 1),
    CONSTRAINT CK_dcase_retention_json CHECK (ISJSON(retention_json) = 1),
    CONSTRAINT CK_dcase_regulatory_json CHECK (ISJSON(regulatory_json) = 1),
    CONSTRAINT FK_dcase_application FOREIGN KEY (onboarding_id)
        REFERENCES onboarding.applications (onboarding_id),
    PERIOD FOR SYSTEM_TIME (valid_from, valid_to)
) WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = onboarding.decommissioning_cases_history));
CREATE INDEX IX_dcase_onboarding_state ON onboarding.decommissioning_cases (onboarding_id, state);
CREATE INDEX IX_dcase_tenant ON onboarding.decommissioning_cases (tenant_id);
GO
