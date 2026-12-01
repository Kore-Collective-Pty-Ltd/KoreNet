-- KoreNet Knowledge Graph — schema
-- Backing store for the Knowledge Graph MCP server.
--
-- GOVERNANCE: knowledge relationships only. No financial execution. Nodes are
-- archived (soft) rather than hard-deleted. Every mutation emits an event.
--
-- Enhancements: #6 knowledge graph (replacing isolated stores), #40 recursive
-- thought graphs, #58 global awareness map, #96 historical consciousness graph,
-- #99 distributed canonical memory.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE SCHEMA IF NOT EXISTS knowledge_graph;

CREATE TABLE IF NOT EXISTS knowledge_graph.nodes (
    node_id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind         text NOT NULL,                       -- e.g. agent, concept, corridor, decision, memory
    label        text NOT NULL,
    properties   jsonb NOT NULL DEFAULT '{}'::jsonb,
    status       text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    agent_id     text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (kind, label)
);
CREATE INDEX IF NOT EXISTS ix_nodes_kind   ON knowledge_graph.nodes (kind);
CREATE INDEX IF NOT EXISTS ix_nodes_status ON knowledge_graph.nodes (status);
CREATE INDEX IF NOT EXISTS ix_nodes_props  ON knowledge_graph.nodes USING gin (properties);

CREATE TABLE IF NOT EXISTS knowledge_graph.edges (
    edge_id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    from_node    uuid NOT NULL REFERENCES knowledge_graph.nodes(node_id) ON DELETE CASCADE,
    to_node      uuid NOT NULL REFERENCES knowledge_graph.nodes(node_id) ON DELETE CASCADE,
    rel_type     text NOT NULL,
    weight       double precision NOT NULL DEFAULT 1.0,
    properties   jsonb NOT NULL DEFAULT '{}'::jsonb,
    agent_id     text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (from_node, to_node, rel_type)
);
CREATE INDEX IF NOT EXISTS ix_edges_from ON knowledge_graph.edges (from_node);
CREATE INDEX IF NOT EXISTS ix_edges_to   ON knowledge_graph.edges (to_node);
CREATE INDEX IF NOT EXISTS ix_edges_type ON knowledge_graph.edges (rel_type);

CREATE OR REPLACE FUNCTION knowledge_graph.touch_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_nodes_touch ON knowledge_graph.nodes;
CREATE TRIGGER trg_nodes_touch BEFORE UPDATE ON knowledge_graph.nodes FOR EACH ROW EXECUTE FUNCTION knowledge_graph.touch_updated_at();
