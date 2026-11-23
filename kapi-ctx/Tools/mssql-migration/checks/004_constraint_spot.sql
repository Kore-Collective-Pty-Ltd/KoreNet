-- =====================================================================
-- 004_constraint_spot.sql — NULL / NOT NULL + unique spot checks
-- KoreNet PostgreSQL -> MSSQL migration validation library.
--
-- Rendered once per declared constraint in the manifest:
--   * `not_null: [col, ...]`  -> one null-violation query per column
--   * `unique: [[c1], [c2, c3]]` -> one duplicate-group query per column set
--
-- Placeholders:
--   {schema}.{table}   target table (source render = pre-migration baseline)
--   {col}              single column for the NOT NULL spot check
--   {col_list}         comma-separated column list for the UNIQUE spot check
--
-- Expected: null_violations = 0; duplicate-group result set empty.
-- =====================================================================

-- ---------- NOT NULL spot check ----------
-- Any non-zero count means migrated data violates a declared NOT NULL
-- expectation (usually a default/backfill gap in the data pump).
-- >>> mssql
SELECT COUNT_BIG(*) AS null_violations
FROM {schema}.{table}
WHERE {col} IS NULL;
-- >>> end
-- >>> postgres
SELECT COUNT(*) AS null_violations
FROM {schema}.{table}
WHERE {col} IS NULL;
-- >>> end

-- ---------- UNIQUE spot check ----------
-- Returns groups that violate a declared unique constraint; the result
-- set must be empty. For multi-column uniques {col_list} is the full
-- comma-separated column list.
-- >>> mssql
SELECT {col_list}, COUNT_BIG(*) AS dup_count
FROM {schema}.{table}
GROUP BY {col_list}
HAVING COUNT_BIG(*) > 1;
-- >>> end
-- >>> postgres
SELECT {col_list}, COUNT(*) AS dup_count
FROM {schema}.{table}
GROUP BY {col_list}
HAVING COUNT(*) > 1;
-- >>> end
