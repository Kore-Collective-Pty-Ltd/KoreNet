-- =====================================================================
-- Fragment 039 — Module Enrichment Queue (§13)
-- registry.module_enrichment_queue: incomplete modules enter the queue;
-- no orphan modules in production resolutions.
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: 001_universal_onboarding_mssql.sql (registry schema,
--             registry.modules, registry.capabilities).
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- registry.module_enrichment_queue ----------
CREATE TABLE registry.module_enrichment_queue (
    item_id              uniqueidentifier NOT NULL CONSTRAINT PK_module_enrichment PRIMARY KEY DEFAULT NEWID(),
    module_key           nvarchar(128)  NOT NULL,
    capability_key       nvarchar(128)  NULL,
    missing_fields_json  nvarchar(max)  NOT NULL CONSTRAINT DF_enrichment_missing DEFAULT '[]',
    reason               nvarchar(512)  NOT NULL CONSTRAINT DF_enrichment_reason DEFAULT '',
    detected_by          nvarchar(64)   NOT NULL CONSTRAINT DF_enrichment_detected DEFAULT 'scan',
    state                nvarchar(16)   NOT NULL CONSTRAINT DF_enrichment_state DEFAULT 'QUEUED'
                         CONSTRAINT CK_enrichment_state CHECK (state IN ('QUEUED','ENRICHING','RESOLVED','WAIVED')),
    requested_by         nvarchar(128)  NOT NULL CONSTRAINT DF_enrichment_requested DEFAULT '',
    created_at           datetime2      NOT NULL CONSTRAINT DF_enrichment_created DEFAULT SYSUTCDATETIME(),
    resolved_at          datetime2      NULL,
    resolution_notes     nvarchar(1024) NULL,
    row_version          rowversion     NOT NULL
);
-- Spec index: module_key + state for per-module queue lookups and scans.
CREATE INDEX IX_enrichment_module_state ON registry.module_enrichment_queue (module_key, state);
-- At most one open item per module — enforced at the engine level by this filtered unique index.
CREATE UNIQUE INDEX UX_enrichment_open ON registry.module_enrichment_queue (module_key)
    WHERE state IN ('QUEUED','ENRICHING');
-- Audit-trail lookups: which onboarding resolutions detected which items.
CREATE INDEX IX_enrichment_detected_by ON registry.module_enrichment_queue (detected_by);
GO
