-- =====================================================================
-- 002_fk_integrity.sql — Foreign-key orphan detection (target side)
-- KoreNet PostgreSQL -> MSSQL migration validation library.
--
-- Detects child rows whose foreign-key value has no matching parent row
-- in the migrated target. Run once per declared relation in the
-- manifest's `foreign_keys` list (relations are declared explicitly so
-- logical FKs that have no database constraint are still checked).
--
-- Placeholders:
--   {schema}.{table}             child table (fully qualified)
--   {fk_col}                     foreign-key column on the child
--   {parent_schema}.{parent_table}  referenced parent table
--   {parent_col}                 referenced column on the parent
--
-- Expected result: orphan_count = 0.
-- The SQL is ANSI and identical on both engines; the mssql block runs
-- against the migrated target, the postgres block against the source
-- for a pre-migration baseline.
-- =====================================================================

-- >>> mssql
SELECT COUNT_BIG(*) AS orphan_count
FROM {schema}.{table} AS c
LEFT JOIN {parent_schema}.{parent_table} AS p
    ON c.{fk_col} = p.{parent_col}
WHERE c.{fk_col} IS NOT NULL
  AND p.{parent_col} IS NULL;
-- >>> end

-- >>> postgres
SELECT COUNT(*) AS orphan_count
FROM {schema}.{table} AS c
LEFT JOIN {parent_schema}.{parent_table} AS p
    ON c.{fk_col} = p.{parent_col}
WHERE c.{fk_col} IS NOT NULL
  AND p.{parent_col} IS NULL;
-- >>> end
