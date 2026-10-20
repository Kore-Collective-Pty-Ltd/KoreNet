-- KoreNet Knowledge Graph — schema
-- Backing store for the Knowledge Graph MCP server. Azure SQL / SQL Server (T-SQL).
--
-- GOVERNANCE: knowledge relationships only. No financial execution. Nodes are
-- archived (soft) rather than hard-deleted. Every mutation emits an event.
--
-- Enhancements: #6 knowledge graph (replacing isolated stores), #40 recursive
-- thought graphs, #58 global awareness map, #96 historical consciousness graph,
-- #99 distributed canonical memory.
--
-- sqlcmd-compatible: apply with
--   sqlcmd -S <server> -d KoreNetProd -G -i schema.sql

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'knowledge_graph')
    EXEC(N'CREATE SCHEMA knowledge_graph');
GO

-- ---------------------------------------------------------------------------
-- nodes: typed entities (agents, concepts, corridors, decisions, memories).
-- Soft-delete only (status -> 'archived'); unique on (kind, label) for upserts.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'knowledge_graph.nodes', N'U') IS NULL
CREATE TABLE knowledge_graph.nodes (
    node_id      UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    kind         NVARCHAR(128) NOT NULL,                -- e.g. agent, concept, corridor, decision, memory
    label        NVARCHAR(512) NOT NULL,
    properties   NVARCHAR(MAX) NOT NULL DEFAULT N'{}',  -- JSON document (jsonb equivalent)
    status       NVARCHAR(16) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    agent_id     NVARCHAR(128) NOT NULL,
    created_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_nodes PRIMARY KEY (node_id),
    CONSTRAINT uq_nodes_kind_label UNIQUE (kind, label)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_nodes_kind' AND object_id = OBJECT_ID(N'knowledge_graph.nodes'))
    CREATE INDEX ix_nodes_kind   ON knowledge_graph.nodes (kind);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_nodes_status' AND object_id = OBJECT_ID(N'knowledge_graph.nodes'))
    CREATE INDEX ix_nodes_status ON knowledge_graph.nodes (status);
GO
-- NOTE: the former GIN index on properties has no T-SQL equivalent; JSON
-- property predicates are evaluated via JSON_VALUE/JSON_QUERY at query time.

-- ---------------------------------------------------------------------------
-- edges: typed, weighted, directed relations between nodes.
-- UNIQUE on (from_node, to_node, rel_type) for upserts.
--
-- SQL Server forbids two ON DELETE CASCADE paths into the same table, so the
-- FKs are NO ACTION and cascade semantics are emulated by the INSTEAD OF
-- DELETE trigger below (edges touching a deleted node are removed first).
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'knowledge_graph.edges', N'U') IS NULL
CREATE TABLE knowledge_graph.edges (
    edge_id      UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    from_node    UNIQUEIDENTIFIER NOT NULL,
    to_node      UNIQUEIDENTIFIER NOT NULL,
    rel_type     NVARCHAR(128) NOT NULL,
    weight       FLOAT NOT NULL DEFAULT 1.0,
    properties   NVARCHAR(MAX) NOT NULL DEFAULT N'{}',  -- JSON document (jsonb equivalent)
    agent_id     NVARCHAR(128) NOT NULL,
    created_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_edges PRIMARY KEY (edge_id),
    CONSTRAINT uq_edges_triple UNIQUE (from_node, to_node, rel_type),
    CONSTRAINT fk_edges_from FOREIGN KEY (from_node) REFERENCES knowledge_graph.nodes (node_id),
    CONSTRAINT fk_edges_to   FOREIGN KEY (to_node)   REFERENCES knowledge_graph.nodes (node_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_edges_from' AND object_id = OBJECT_ID(N'knowledge_graph.edges'))
    CREATE INDEX ix_edges_from ON knowledge_graph.edges (from_node);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_edges_to' AND object_id = OBJECT_ID(N'knowledge_graph.edges'))
    CREATE INDEX ix_edges_to   ON knowledge_graph.edges (to_node);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_edges_type' AND object_id = OBJECT_ID(N'knowledge_graph.edges'))
    CREATE INDEX ix_edges_type ON knowledge_graph.edges (rel_type);
GO

-- Emulate PostgreSQL ON DELETE CASCADE on both edges FKs (multiple cascade
-- paths are not permitted in SQL Server). INSTEAD OF triggers cannot be
-- defined on a table referenced by a cascading FK, hence NO ACTION above.
CREATE OR ALTER TRIGGER knowledge_graph.trg_nodes_delete_cascade
ON knowledge_graph.nodes
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;
    DELETE e
    FROM knowledge_graph.edges e
    INNER JOIN deleted d ON e.from_node = d.node_id OR e.to_node = d.node_id;
    DELETE n
    FROM knowledge_graph.nodes n
    INNER JOIN deleted d ON n.node_id = d.node_id;
END
GO

-- Maintain updated_at on node updates (PostgreSQL touch_updated_at trigger).
CREATE OR ALTER TRIGGER knowledge_graph.trg_nodes_touch
ON knowledge_graph.nodes
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF TRIGGER_NESTLEVEL() > 1 RETURN;
    UPDATE n
    SET n.updated_at = SYSUTCDATETIME()
    FROM knowledge_graph.nodes n
    INNER JOIN inserted i ON n.node_id = i.node_id;
END
GO
