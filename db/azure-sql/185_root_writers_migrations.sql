-- 185_root_writers_migrations.sql
-- pg2sql wave 2 (package p20-root-writers-migrations-misc).
--
-- W19-MICRO honesty floor for [fabric].[ledger_sync_status]: drift_score and
-- unreconciled_count were historically seeded as literal 0/0, asserting "zero
-- drift, fully reconciled" for services that were never measured. NULL means
-- "never measured" (fail-closed; consumers must treat NULL as not-synced).
-- The PostgreSQL seeder (_seed_sync_tables.py) ran
--   ALTER TABLE ledger_sync_status ALTER COLUMN drift_score DROP NOT NULL;
--   ALTER TABLE ledger_sync_status ALTER COLUMN unreconciled_count DROP NOT NULL;
-- but 010_consolidated.sql created both columns NOT NULL on Azure SQL. This
-- script carries that relaxation over. Idempotent; no data is changed.
--
-- NOT APPLIED by the authoring worker. Apply through the normal db/azure-sql
-- path (apply_sql.py) after review.

IF EXISTS (
    SELECT 1 FROM sys.columns c
    WHERE c.object_id = OBJECT_ID('fabric.ledger_sync_status')
      AND c.name = 'drift_score' AND c.is_nullable = 0
)
BEGIN
    ALTER TABLE fabric.ledger_sync_status
        ALTER COLUMN drift_score decimal(10,6) NULL;
END
GO

IF EXISTS (
    SELECT 1 FROM sys.columns c
    WHERE c.object_id = OBJECT_ID('fabric.ledger_sync_status')
      AND c.name = 'unreconciled_count' AND c.is_nullable = 0
)
BEGIN
    ALTER TABLE fabric.ledger_sync_status
        ALTER COLUMN unreconciled_count int NULL;
END
GO
