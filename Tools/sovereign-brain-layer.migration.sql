-- KoreNet Sovereign Intelligence Brain Layer — consolidated schema migration.
--
-- Applies every Brain-layer server schema in dependency order against the
-- consolidated Azure SQL database (KoreNetProd). Uses sqlcmd :r
-- (include-relative) so each server's sql/schema.sql remains the single
-- source of truth (no duplication).
--
-- Usage (run from the Tools/ directory — paths are relative to THIS file):
--   sqlcmd -S korenet-sql-san-prod.database.windows.net -d KoreNetProd -G -b \
--       -i Tools/sovereign-brain-layer.migration.sql
--
-- Idempotent: every DDL uses IF OBJECT_ID / sys.indexes existence guards and
-- IF NOT EXISTS seeds, so re-running is safe. Azure SQL has no extensions —
-- embeddings are stored as NVARCHAR(MAX) JSON arrays and crypto hashing uses
-- HASHBYTES('SHA2_256', ...).
--
-- Governance: these schemas store agent COGNITION only — no account numbers,
-- secrets, tokens, PII, or value. See each server README for the posture.

PRINT '== Brain Layer migration: memory_fabric =='
:r mcp-memory-server/sql/schema.sql

PRINT '== Brain Layer migration: genesis_block =='
:r mcp-genesis-server/sql/schema.sql

PRINT '== Brain Layer migration: economic_brain =='
:r mcp-economic-brain-server/sql/schema.sql

PRINT '== Brain Layer migration: dream_fabric (depends on memory_fabric) =='
:r mcp-dream-server/sql/schema.sql

PRINT '== Brain Layer migration: coord_mesh =='
:r mcp-coordinator-server/sql/schema.sql

PRINT '== Brain Layer migration: knowledge_graph =='
:r mcp-knowledge-graph-server/sql/schema.sql

PRINT '== Brain Layer migration: presence_mesh =='
:r mcp-presence-server/sql/schema.sql

PRINT '== Brain Layer migration: intent_mesh =='
:r mcp-intent-server/sql/schema.sql

PRINT '== Brain Layer migration: sim_lab =='
:r mcp-simulation-server/sql/schema.sql

-- mcp-sovereign-signing-server is stateless (no schema).
-- mcp-vectormesh-server data lives on the vectormesh corpus store; its DDL is
-- maintained alongside that store, not here.

PRINT '== Brain Layer migration complete =='
