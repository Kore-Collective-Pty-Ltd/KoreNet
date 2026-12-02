-- 155_knowledge_graph.sql — KoreNet Knowledge Graph (Tools/mcp-knowledge-graph-server).
--
-- The tables already exist on Azure SQL as brain_knowledge_graph.nodes/edges
-- (010_consolidated.sql, columns copied verbatim from PostgreSQL with no
-- defaults, keys or indexes). This migration evolves them, idempotently, to
-- the semantics the server relies on. Safe to re-run. Not applied by the
-- porting change — apply through the governed migration path.
--
-- GOVERNANCE: knowledge relationships only. No financial execution. Nodes are
-- archived (soft-delete: status = 'archived'); the server never hard-deletes.
--
-- Port notes:
--   * kind/label/rel_type/status are narrowed from NVARCHAR(MAX) to indexable
--     lengths (matching the tool input limits) with a case-sensitive collation,
--     so UNIQUE (kind, label) and UNIQUE (from_node, to_node, rel_type) keep the
--     PostgreSQL semantics. The ALTERs fail loudly (no truncation) if existing
--     data is longer than the new length.
--   * edges -> nodes foreign keys are NO ACTION: SQL Server rejects two
--     ON DELETE CASCADE paths from one table to the same parent, and nodes are
--     soft-deleted only, so cascading never applies.
--   * jsonb -> NVARCHAR(MAX) JSON with ISJSON checks; the GIN index on
--     properties has no equivalent (kg_query filters with OPENJSON).
--   * The PostgreSQL BEFORE UPDATE touch trigger is NOT recreated: the server
--     uses OUTPUT without INTO, which SQL Server forbids on tables with enabled
--     triggers (Msg 334). Every UPDATE issued by the server sets updated_at.
--   * kg_traverse / kg_findPath run recursive CTEs with OPTION (MAXRECURSION 12),
--     matching the tools' HARD_MAX_DEPTH.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'brain_knowledge_graph')
    EXEC('CREATE SCHEMA [brain_knowledge_graph]');
GO

-- Same shape as 010_consolidated.sql when that file has not been applied; the
-- evolution steps below then apply uniformly.
IF OBJECT_ID(N'brain_knowledge_graph.nodes', 'U') IS NULL
CREATE TABLE [brain_knowledge_graph].[nodes] (
    [node_id] uniqueidentifier NOT NULL,
    [kind] nvarchar(max) NOT NULL,
    [label] nvarchar(max) NOT NULL,
    [properties] nvarchar(max) NOT NULL,
    [status] nvarchar(max) NOT NULL,
    [agent_id] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    [updated_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_nodes] PRIMARY KEY ([node_id])
);
GO

IF OBJECT_ID(N'brain_knowledge_graph.edges', 'U') IS NULL
CREATE TABLE [brain_knowledge_graph].[edges] (
    [edge_id] uniqueidentifier NOT NULL,
    [from_node] uniqueidentifier NOT NULL,
    [to_node] uniqueidentifier NOT NULL,
    [rel_type] nvarchar(max) NOT NULL,
    [weight] float NOT NULL,
    [properties] nvarchar(max) NOT NULL,
    [agent_id] nvarchar(max) NOT NULL,
    [created_at] datetime2(6) NOT NULL,
    CONSTRAINT [PK_edges] PRIMARY KEY ([edge_id])
);
GO

-- ---------------------------------------------------------------------------
-- Column narrowing + case-sensitive collation (required for keys/indexes).
-- ---------------------------------------------------------------------------
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND name = 'kind'
           AND (max_length = -1 OR collation_name <> 'Latin1_General_100_CS_AS_SC'))
    ALTER TABLE [brain_knowledge_graph].[nodes] ALTER COLUMN [kind] NVARCHAR(128) COLLATE Latin1_General_100_CS_AS_SC NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND name = 'label'
           AND (max_length = -1 OR collation_name <> 'Latin1_General_100_CS_AS_SC'))
    ALTER TABLE [brain_knowledge_graph].[nodes] ALTER COLUMN [label] NVARCHAR(512) COLLATE Latin1_General_100_CS_AS_SC NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND name = 'status' AND max_length = -1)
    ALTER TABLE [brain_knowledge_graph].[nodes] ALTER COLUMN [status] NVARCHAR(16) NOT NULL;
GO
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'brain_knowledge_graph.edges') AND name = 'rel_type'
           AND (max_length = -1 OR collation_name <> 'Latin1_General_100_CS_AS_SC'))
    ALTER TABLE [brain_knowledge_graph].[edges] ALTER COLUMN [rel_type] NVARCHAR(128) COLLATE Latin1_General_100_CS_AS_SC NOT NULL;
GO

-- ---------------------------------------------------------------------------
-- Defaults (the server sets ids/timestamps explicitly; defaults keep other
-- writers consistent with the former schema).
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.nodes'), 'node_id', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[nodes] ADD CONSTRAINT [DF_kg_nodes_node_id] DEFAULT (NEWID()) FOR [node_id];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.nodes'), 'properties', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[nodes] ADD CONSTRAINT [DF_kg_nodes_properties] DEFAULT (N'{}') FOR [properties];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.nodes'), 'status', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[nodes] ADD CONSTRAINT [DF_kg_nodes_status] DEFAULT (N'active') FOR [status];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.nodes'), 'created_at', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[nodes] ADD CONSTRAINT [DF_kg_nodes_created_at] DEFAULT (SYSUTCDATETIME()) FOR [created_at];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.nodes') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.nodes'), 'updated_at', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[nodes] ADD CONSTRAINT [DF_kg_nodes_updated_at] DEFAULT (SYSUTCDATETIME()) FOR [updated_at];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.edges') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.edges'), 'edge_id', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[edges] ADD CONSTRAINT [DF_kg_edges_edge_id] DEFAULT (NEWID()) FOR [edge_id];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.edges') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.edges'), 'weight', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[edges] ADD CONSTRAINT [DF_kg_edges_weight] DEFAULT (1.0) FOR [weight];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.edges') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.edges'), 'properties', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[edges] ADD CONSTRAINT [DF_kg_edges_properties] DEFAULT (N'{}') FOR [properties];
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'brain_knowledge_graph.edges') AND parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'brain_knowledge_graph.edges'), 'created_at', 'ColumnId'))
    ALTER TABLE [brain_knowledge_graph].[edges] ADD CONSTRAINT [DF_kg_edges_created_at] DEFAULT (SYSUTCDATETIME()) FOR [created_at];
GO

-- ---------------------------------------------------------------------------
-- Check constraints
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'brain_knowledge_graph.CK_kg_nodes_status', 'C') IS NULL
    ALTER TABLE [brain_knowledge_graph].[nodes] WITH CHECK ADD CONSTRAINT [CK_kg_nodes_status] CHECK ([status] IN (N'active', N'archived'));
IF OBJECT_ID(N'brain_knowledge_graph.CK_kg_nodes_properties_json', 'C') IS NULL
    ALTER TABLE [brain_knowledge_graph].[nodes] WITH CHECK ADD CONSTRAINT [CK_kg_nodes_properties_json] CHECK (ISJSON([properties]) = 1);
IF OBJECT_ID(N'brain_knowledge_graph.CK_kg_edges_properties_json', 'C') IS NULL
    ALTER TABLE [brain_knowledge_graph].[edges] WITH CHECK ADD CONSTRAINT [CK_kg_edges_properties_json] CHECK (ISJSON([properties]) = 1);
GO

-- ---------------------------------------------------------------------------
-- Uniqueness (upsert keys) and foreign keys
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_kg_nodes_kind_label' AND object_id = OBJECT_ID(N'brain_knowledge_graph.nodes'))
    CREATE UNIQUE INDEX [UX_kg_nodes_kind_label] ON [brain_knowledge_graph].[nodes] ([kind], [label]);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_kg_edges_from_to_type' AND object_id = OBJECT_ID(N'brain_knowledge_graph.edges'))
    CREATE UNIQUE INDEX [UX_kg_edges_from_to_type] ON [brain_knowledge_graph].[edges] ([from_node], [to_node], [rel_type]);
GO
IF OBJECT_ID(N'brain_knowledge_graph.FK_kg_edges_from', 'F') IS NULL
    ALTER TABLE [brain_knowledge_graph].[edges] WITH CHECK ADD CONSTRAINT [FK_kg_edges_from] FOREIGN KEY ([from_node]) REFERENCES [brain_knowledge_graph].[nodes] ([node_id]);
IF OBJECT_ID(N'brain_knowledge_graph.FK_kg_edges_to', 'F') IS NULL
    ALTER TABLE [brain_knowledge_graph].[edges] WITH CHECK ADD CONSTRAINT [FK_kg_edges_to] FOREIGN KEY ([to_node]) REFERENCES [brain_knowledge_graph].[nodes] ([node_id]);
GO

-- ---------------------------------------------------------------------------
-- Secondary indexes
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_kg_nodes_status' AND object_id = OBJECT_ID(N'brain_knowledge_graph.nodes'))
    CREATE INDEX [IX_kg_nodes_status] ON [brain_knowledge_graph].[nodes] ([status], [updated_at] DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_kg_edges_from' AND object_id = OBJECT_ID(N'brain_knowledge_graph.edges'))
    CREATE INDEX [IX_kg_edges_from] ON [brain_knowledge_graph].[edges] ([from_node]) INCLUDE ([to_node], [rel_type], [weight]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_kg_edges_to' AND object_id = OBJECT_ID(N'brain_knowledge_graph.edges'))
    CREATE INDEX [IX_kg_edges_to] ON [brain_knowledge_graph].[edges] ([to_node]) INCLUDE ([from_node], [rel_type], [weight]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_kg_edges_type' AND object_id = OBJECT_ID(N'brain_knowledge_graph.edges'))
    CREATE INDEX [IX_kg_edges_type] ON [brain_knowledge_graph].[edges] ([rel_type]);
GO
