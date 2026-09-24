-- KoreNet Omega 10 — Enterprise Knowledge Graph PostgreSQL schema
-- Owned schema: `ekg`. EKG stores only its own graph projection — never
-- KoreNet domain state. Idempotent.

CREATE SCHEMA IF NOT EXISTS ekg;

CREATE TABLE IF NOT EXISTS ekg.node (
    id           TEXT PRIMARY KEY,
    type         TEXT NOT NULL,
    name         TEXT,
    labels       JSONB NOT NULL DEFAULT '[]'::jsonb,
    properties   JSONB NOT NULL DEFAULT '{}'::jsonb,
    source       TEXT,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_ekg_node_type ON ekg.node (type);
CREATE INDEX IF NOT EXISTS ix_ekg_node_name ON ekg.node (lower(name));
CREATE INDEX IF NOT EXISTS ix_ekg_node_props ON ekg.node USING GIN (properties jsonb_path_ops);

CREATE TABLE IF NOT EXISTS ekg.edge (
    id           TEXT PRIMARY KEY,
    type         TEXT NOT NULL,
    source_id    TEXT NOT NULL,
    target_id    TEXT NOT NULL,
    weight       DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    properties   JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_ekg_edge_source ON ekg.edge (source_id);
CREATE INDEX IF NOT EXISTS ix_ekg_edge_target ON ekg.edge (target_id);
CREATE INDEX IF NOT EXISTS ix_ekg_edge_type ON ekg.edge (type);

-- Optional: entity-resolution audit ledger (who merged into whom, when, why).
CREATE TABLE IF NOT EXISTS ekg.resolution_audit (
    id            BIGSERIAL PRIMARY KEY,
    correlation_id UUID,
    canonical_id  TEXT NOT NULL,
    duplicate_id  TEXT NOT NULL,
    similarity    DOUBLE PRECISION,
    reason        TEXT,
    dry_run       BOOLEAN,
    resolved_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_ekg_resolution_canonical
    ON ekg.resolution_audit (canonical_id, resolved_at DESC);

-- Degree view: node connectivity (hubs first) for centrality-style analysis.
CREATE OR REPLACE VIEW ekg.v_node_degree AS
SELECT
    n.id,
    n.type,
    n.name,
    COALESCE(o.out_deg, 0) AS out_degree,
    COALESCE(i.in_deg, 0)  AS in_degree,
    COALESCE(o.out_deg, 0) + COALESCE(i.in_deg, 0) AS degree
FROM ekg.node n
LEFT JOIN (SELECT source_id, count(*) AS out_deg FROM ekg.edge GROUP BY source_id) o ON o.source_id = n.id
LEFT JOIN (SELECT target_id, count(*) AS in_deg FROM ekg.edge GROUP BY target_id) i ON i.target_id = n.id;
