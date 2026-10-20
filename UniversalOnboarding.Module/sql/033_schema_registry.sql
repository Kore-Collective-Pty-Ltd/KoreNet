-- =====================================================================
-- Fragment 033 — Schema Registry (§52)
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Depends on: 001_universal_onboarding_mssql.sql (registry schema).
-- Tables:
--   registry.schema_definitions — versioned JSON Schema documents keyed by
--     (schema_key, version). Rows are immutable once PUBLISHED: evolution is
--     expressed as a new version row gated by the declared compatibility mode
--     (backward | forward | full | none — enforced in SchemaRegistryService).
-- =====================================================================
SET NOCOUNT ON;
GO

-- ---------- registry.schema_definitions ----------
CREATE TABLE registry.schema_definitions (
    schema_id      uniqueidentifier NOT NULL CONSTRAINT PK_schema_definitions PRIMARY KEY DEFAULT NEWID(),
    schema_key     nvarchar(128)  NOT NULL,
    version        int            NOT NULL CONSTRAINT DF_schema_def_version DEFAULT 1,
    domain         nvarchar(32)   NOT NULL CONSTRAINT DF_schema_def_domain DEFAULT 'onboarding'
                   CONSTRAINT CK_schema_definitions_domain CHECK
                   (domain IN ('onboarding','dsm','osm','api','event','module','capability','template','policy')),
    schema_json    nvarchar(max)  NOT NULL CONSTRAINT DF_schema_def_json DEFAULT '{}',
    compatibility  nvarchar(16)   NOT NULL CONSTRAINT DF_schema_def_compat DEFAULT 'backward'
                   CONSTRAINT CK_schema_definitions_compatibility CHECK
                   (compatibility IN ('backward','forward','full','none')),
    status         nvarchar(16)   NOT NULL CONSTRAINT DF_schema_def_status DEFAULT 'DRAFT'
                   CONSTRAINT CK_schema_definitions_status CHECK
                   (status IN ('DRAFT','PUBLISHED','DEPRECATED')),
    published_by   nvarchar(256)  NOT NULL CONSTRAINT DF_schema_def_pubby DEFAULT '',
    created_at     datetime2      NOT NULL CONSTRAINT DF_schema_def_created DEFAULT SYSUTCDATETIME(),
    row_version    rowversion     NOT NULL,
    -- Monotonic versioning: one row per (schema_key, version) — never reused.
    CONSTRAINT UQ_schema_definitions_key_version UNIQUE (schema_key, version)
);
CREATE INDEX IX_schema_definitions_domain_status ON registry.schema_definitions (domain, status);
GO
