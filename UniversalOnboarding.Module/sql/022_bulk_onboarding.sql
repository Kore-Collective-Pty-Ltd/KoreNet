-- =====================================================================
-- §63 Bulk Onboarding — onboarding.bulk_batches
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on schema 'onboarding' created by 001_universal_onboarding_mssql.sql.
-- Mirrors BulkBatchEntity (Entities/LifecycleEntities.cs) — one row per
-- submitted batch; per-record outcomes live in results_json.
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- onboarding.bulk_batches ----------
CREATE TABLE onboarding.bulk_batches (
    batch_id       uniqueidentifier NOT NULL CONSTRAINT PK_bulk_batches PRIMARY KEY DEFAULT NEWID(),
    kind           nvarchar(32)   NOT NULL,
    entry_channel  nvarchar(64)   NOT NULL CONSTRAINT DF_bulk_channel DEFAULT 'bulk',
    submitted_by   nvarchar(256)  NOT NULL,
    correlation_id nvarchar(64)   NOT NULL,
    total          int            NOT NULL CONSTRAINT DF_bulk_total DEFAULT 0,
    succeeded      int            NOT NULL CONSTRAINT DF_bulk_succeeded DEFAULT 0,
    failed         int            NOT NULL CONSTRAINT DF_bulk_failed DEFAULT 0,
    -- [{index, status, onboardingId|error}] — one entry per submitted record.
    results_json   nvarchar(max)  NOT NULL CONSTRAINT DF_bulk_results DEFAULT '[]',
    created_at     datetime2      NOT NULL CONSTRAINT DF_bulk_created DEFAULT SYSUTCDATETIME(),
    completed_at   datetime2      NULL
);
CREATE INDEX IX_bulk_kind_created ON onboarding.bulk_batches (kind, created_at DESC);
CREATE INDEX IX_bulk_correlation ON onboarding.bulk_batches (correlation_id);
GO
