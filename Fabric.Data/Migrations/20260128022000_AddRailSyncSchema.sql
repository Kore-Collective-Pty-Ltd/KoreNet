-- Migration: AddRailSyncSchema
-- Created: 2026-01-28
-- Description: Rail Sync reconciliation control plane (railsync schema, 7 tables)
-- Apply: Full DDL in Fabric.Data/Migrations/EF/20260128022000_AddRailSyncSchema.cs
-- Prod: Applied via EF; _apply_pending_migrations.py records history when railsync schema exists.

CREATE SCHEMA IF NOT EXISTS railsync;

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260128022000_AddRailSyncSchema', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
