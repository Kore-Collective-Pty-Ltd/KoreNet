-- ============================================================================
-- KoreNet Business Suite Event-Store Indexes
-- ----------------------------------------------------------------------------
-- The Business Suite (BPM, Workspace, Intranet, Neobank, Ticketing, HR,
-- Accounting, Finance, Fleet, Driver) is event-sourced: it owns no per-module
-- tables and projects module state from the shared `audit_trail` event log,
-- read-through cached in Redis.
--
-- Every module dashboard issues:
--     SELECT * FROM audit_trail WHERE module = %s ORDER BY timestamp DESC LIMIT %s
--
-- `audit_trail` previously carried indexes on `id` (pkey) and `entity_id` only,
-- so that read was a sequential scan plus a sort. Harmless at current volume,
-- but every suite module projects its whole stream on cache miss, so this must
-- land before the suite carries real traffic.
--
-- Source of truth: korenet_infrastructure/persistence/pg_database.py
--                  (get_audit_trail) and
--                  korenet_infrastructure/api/business_suite/core.py (read_events)
--
-- Idempotent: IF NOT EXISTS so re-application is safe.
-- ============================================================================

-- Primary suite read path: filter by module, newest first.
CREATE INDEX IF NOT EXISTS idx_audit_trail_module_timestamp
    ON audit_trail (module, timestamp DESC);

-- Entity-scoped reads within a module (get_audit_trail(entity_id=..., module=...)).
-- idx_audit_entity alone cannot serve the composite predicate without a filter step.
CREATE INDEX IF NOT EXISTS idx_audit_trail_entity_module
    ON audit_trail (entity_id, module);
