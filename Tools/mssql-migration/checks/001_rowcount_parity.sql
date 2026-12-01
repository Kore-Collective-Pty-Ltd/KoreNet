-- =====================================================================
-- 001_rowcount_parity.sql — Row-count parity (source vs target)
-- KoreNet PostgreSQL -> MSSQL migration validation library.
--
-- Placeholders: {schema} = schema/owner, {table} = table name.
-- Render once per side (source uses the postgres block, target uses the
-- mssql block) and compare the scalar results — they must be equal.
--
-- Engine blocks are delimited by  -- >>> <engine>  /  -- >>> end
-- markers; validate_migration.py extracts the block matching the side
-- being rendered. The file is also runnable by hand after substituting
-- the placeholders.
-- =====================================================================

-- >>> postgres
-- Engine: PostgreSQL (source). Expected = source-of-truth row count.
SELECT COUNT(*) AS row_count
FROM {schema}.{table};
-- >>> end

-- >>> mssql
-- Engine: SQL Server / Azure SQL (target). Expected = migrated row count.
-- COUNT_BIG keeps parity with the bigint COUNT(*) returned by Postgres.
SELECT COUNT_BIG(*) AS row_count
FROM {schema}.{table};
-- >>> end
