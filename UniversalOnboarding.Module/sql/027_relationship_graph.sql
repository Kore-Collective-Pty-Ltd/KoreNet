-- =====================================================================
-- 027 — Authoritative Relationship Graph (§20 edge types, §62 graph view)
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- registry.relationship_edges — one row per typed relationship between two
-- onboarded parties. Temporal closure via valid_to (never hard delete) so
-- historical graph state is reconstructable and every change is auditable.
-- =====================================================================
SET NOCOUNT ON;
GO

IF SCHEMA_ID('registry') IS NULL
    EXEC('CREATE SCHEMA registry AUTHORIZATION dbo');
GO

-- ---------- registry.relationship_edges ----------
IF OBJECT_ID('registry.relationship_edges', 'U') IS NULL
BEGIN
    CREATE TABLE registry.relationship_edges (
        edge_id              uniqueidentifier NOT NULL CONSTRAINT PK_relationship_edges PRIMARY KEY DEFAULT NEWID(),
        from_onboarding_id   nvarchar(64)   NOT NULL,
        from_name            nvarchar(256)  NOT NULL,
        from_kind            nvarchar(32)   NOT NULL,
        to_onboarding_id     nvarchar(64)   NOT NULL,
        to_name              nvarchar(256)  NOT NULL,
        to_kind              nvarchar(32)   NOT NULL,
        edge_type            nvarchar(32)   NOT NULL
                             CONSTRAINT CK_relationship_edges_type CHECK (edge_type IN
                                 ('OWNS','CONTROLS','MANAGES','REGULATES','BANKS','FUNDS',
                                  'OPERATES','SERVICES','GUARANTEES','REPORTS_TO','MEMBER_OF')),
        attributes_json      nvarchar(max)  NOT NULL CONSTRAINT DF_relationship_edges_attrs DEFAULT '{}',
        valid_from           datetime2      NOT NULL CONSTRAINT DF_relationship_edges_from DEFAULT SYSUTCDATETIME(),
        valid_to             datetime2      NULL,
        created_by           nvarchar(256)  NOT NULL CONSTRAINT DF_relationship_edges_by DEFAULT '',
        correlation_id       nvarchar(64)   NOT NULL CONSTRAINT DF_relationship_edges_cor DEFAULT '',
        created_at           datetime2      NOT NULL CONSTRAINT DF_relationship_edges_created DEFAULT SYSUTCDATETIME(),
        row_version          rowversion     NOT NULL
    );

    CREATE INDEX IX_relationship_edges_from ON registry.relationship_edges (from_onboarding_id);
    CREATE INDEX IX_relationship_edges_to   ON registry.relationship_edges (to_onboarding_id);
    CREATE INDEX IX_relationship_edges_type ON registry.relationship_edges (edge_type);

    -- Dedupe support: at most one ACTIVE edge per (from, to, type) triple.
    CREATE UNIQUE INDEX UX_relationship_edges_active_triple
        ON registry.relationship_edges (from_onboarding_id, to_onboarding_id, edge_type)
        WHERE valid_to IS NULL;
END
GO
