-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- VectorMesh unified brain layer — pgvector embeddings store
--
-- Backs the read-only semantic-search surface of mcp-vectormesh-server.
-- The server (Tools/mcp-vectormesh-server/src/index.ts) reads this table via the
-- VECTORMESH_SCHEMA / VECTORMESH_TABLE / VECTORMESH_*_COLUMN config (defaults:
-- public.vectormesh_embeddings, columns id/content/embedding). The /readyz probe
-- only verifies database connectivity (SELECT 1), so the deployment can become
-- Ready without this table; however every semantic-search tool call
-- (knnSearch / describeCollection / getById) fails until this table exists, so
-- this migration is a hard prerequisite for the service to be functional.
--
-- Idempotent: safe to re-run. Requires the pgvector extension (>= 0.5) for the
-- vector type and the HNSW index operator class.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS public.vectormesh_embeddings (
    id         TEXT PRIMARY KEY,
    content    TEXT NOT NULL,
    embedding  vector(1536),
    metadata   JSONB       DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Approximate-nearest-neighbour index for cosine similarity search.
CREATE INDEX IF NOT EXISTS idx_vectormesh_embeddings_cosine
    ON public.vectormesh_embeddings
    USING hnsw (embedding vector_cosine_ops);
