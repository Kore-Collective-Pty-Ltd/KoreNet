-- KoreNet Sovereign Intelligence Brain Layer — consolidated schema migration.
--
-- Applies every Brain-layer server schema in dependency order against a single
-- pgvector-enabled PostgreSQL database. Uses psql \ir (include-relative) so each
-- server's sql/schema.sql remains the single source of truth (no duplication).
--
-- Usage (from the Tools/ directory or anywhere — paths are relative to THIS file):
--   psql "$POSTGRES_CONNECTION_STRING" -v ON_ERROR_STOP=1 -f Tools/sovereign-brain-layer.migration.sql
--
-- Idempotent: every DDL uses IF NOT EXISTS / ON CONFLICT-safe seeds, so re-running
-- is safe. Requires the `vector` and `pgcrypto` extensions (created by the scripts).
--
-- Governance: these schemas store agent COGNITION only — no account numbers,
-- secrets, tokens, PII, or value. See each server README for the posture.

\echo '== Brain Layer migration: memory_fabric =='
\ir mcp-memory-server/sql/schema.sql

\echo '== Brain Layer migration: genesis_block =='
\ir mcp-genesis-server/sql/schema.sql

\echo '== Brain Layer migration: economic_brain =='
\ir mcp-economic-brain-server/sql/schema.sql

\echo '== Brain Layer migration: dream_fabric (depends on memory_fabric) =='
\ir mcp-dream-server/sql/schema.sql

\echo '== Brain Layer migration: coord_mesh =='
\ir mcp-coordinator-server/sql/schema.sql

\echo '== Brain Layer migration: knowledge_graph =='
\ir mcp-knowledge-graph-server/sql/schema.sql

\echo '== Brain Layer migration: presence_mesh =='
\ir mcp-presence-server/sql/schema.sql

\echo '== Brain Layer migration: intent_mesh =='
\ir mcp-intent-server/sql/schema.sql

\echo '== Brain Layer migration: sim_lab =='
\ir mcp-simulation-server/sql/schema.sql

-- mcp-sovereign-signing-server is stateless (no schema).

\echo '== Brain Layer migration complete =='
