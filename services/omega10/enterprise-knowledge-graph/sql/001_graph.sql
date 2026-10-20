SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.ekg_node', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.ekg_node (
        id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        type nvarchar(64) NOT NULL,
        name nvarchar(512) NULL,
        name_lower AS LOWER(name) PERSISTED,
        labels nvarchar(max) NOT NULL DEFAULT '[]' CHECK (ISJSON(labels)=1),
        properties nvarchar(max) NOT NULL DEFAULT '{}' CHECK (ISJSON(properties)=1),
        source nvarchar(max) NULL,
        updated_at datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
    );
    CREATE INDEX ix_ekg_node_type ON dbo.ekg_node(type);
    CREATE INDEX ix_ekg_node_name ON dbo.ekg_node(name_lower);
END;
IF OBJECT_ID(N'dbo.ekg_edge', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.ekg_edge (
        id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL PRIMARY KEY,
        type nvarchar(64) NOT NULL,
        source_id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL REFERENCES dbo.ekg_node(id),
        target_id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL REFERENCES dbo.ekg_node(id),
        weight float NOT NULL DEFAULT 1.0,
        properties nvarchar(max) NOT NULL DEFAULT '{}' CHECK (ISJSON(properties)=1)
    );
    CREATE INDEX ix_ekg_edge_source ON dbo.ekg_edge(source_id);
    CREATE INDEX ix_ekg_edge_target ON dbo.ekg_edge(target_id);
    CREATE INDEX ix_ekg_edge_type ON dbo.ekg_edge(type);
END;
COMMIT TRANSACTION;