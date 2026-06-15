-- =============================================================================
-- PostgreSQL Migration Validation Checks
-- =============================================================================
-- Run these queries on BOTH source and target databases to validate migration.
-- Compare results to ensure data integrity.
--
-- Usage:
--   psql -h <host> -U <user> -d <database> -f validation_checks.sql > results.txt
--
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. DATABASE OVERVIEW
-- -----------------------------------------------------------------------------
\echo '=============================================='
\echo '1. DATABASE OVERVIEW'
\echo '=============================================='

-- Database size
SELECT 
    current_database() AS database_name,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;

-- PostgreSQL version
SELECT version();

-- Current timestamp (for comparison reference)
SELECT NOW() AS validation_timestamp;

-- -----------------------------------------------------------------------------
-- 2. SCHEMA AND TABLE INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '2. SCHEMA AND TABLE INVENTORY'
\echo '=============================================='

-- Count of schemas
SELECT 
    'Total Schemas' AS metric,
    COUNT(*)::text AS value
FROM information_schema.schemata
WHERE schema_name NOT IN ('pg_catalog', 'information_schema', 'pg_toast');

-- Count of tables per schema
SELECT 
    table_schema,
    COUNT(*) AS table_count
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
  AND table_type = 'BASE TABLE'
GROUP BY table_schema
ORDER BY table_schema;

-- Total table count
SELECT 
    'Total Tables' AS metric,
    COUNT(*)::text AS value
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
  AND table_type = 'BASE TABLE';

-- -----------------------------------------------------------------------------
-- 3. TABLE SIZES AND ROW COUNTS
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '3. TABLE SIZES AND ROW COUNTS (Top 50)'
\echo '=============================================='

SELECT 
    schemaname,
    relname AS table_name,
    pg_size_pretty(pg_relation_size(relid)) AS table_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
    n_live_tup AS estimated_row_count,
    n_dead_tup AS dead_tuples,
    last_vacuum,
    last_analyze
FROM pg_stat_all_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 50;

-- -----------------------------------------------------------------------------
-- 4. EXACT ROW COUNTS (for critical tables)
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '4. EXACT ROW COUNTS (Public Schema Tables)'
\echo '=============================================='

-- Generate and execute count queries for all public tables
-- Note: This can be slow for large tables
DO $$
DECLARE
    r RECORD;
    row_count BIGINT;
BEGIN
    RAISE NOTICE 'Table Name | Row Count';
    RAISE NOTICE '-----------|----------';
    
    FOR r IN 
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public' 
          AND table_type = 'BASE TABLE'
        ORDER BY table_name
    LOOP
        EXECUTE format('SELECT COUNT(*) FROM public.%I', r.table_name) INTO row_count;
        RAISE NOTICE '% | %', rpad(r.table_name, 40), row_count;
    END LOOP;
END $$;

-- Alternative: Static query for row counts (requires manual table list)
-- Uncomment and modify as needed:
/*
SELECT 'vaults' AS table_name, COUNT(*) AS row_count FROM public.vaults
UNION ALL
SELECT 'cards', COUNT(*) FROM public.cards
UNION ALL
SELECT 'transactions', COUNT(*) FROM public.transactions
UNION ALL
SELECT 'users', COUNT(*) FROM public.users
ORDER BY table_name;
*/

-- -----------------------------------------------------------------------------
-- 5. INDEX INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '5. INDEX INVENTORY'
\echo '=============================================='

-- Count of indexes
SELECT 
    'Total Indexes' AS metric,
    COUNT(*)::text AS value
FROM pg_indexes
WHERE schemaname NOT IN ('pg_catalog', 'information_schema', 'pg_toast');

-- Index details
SELECT 
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
ORDER BY schemaname, tablename, indexname
LIMIT 100;

-- -----------------------------------------------------------------------------
-- 6. CONSTRAINT INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '6. CONSTRAINT INVENTORY'
\echo '=============================================='

-- Primary keys
SELECT 
    'Primary Keys' AS constraint_type,
    COUNT(*)::text AS count
FROM pg_constraint
WHERE contype = 'p';

-- Foreign keys
SELECT 
    'Foreign Keys' AS constraint_type,
    COUNT(*)::text AS count
FROM pg_constraint
WHERE contype = 'f';

-- Unique constraints
SELECT 
    'Unique Constraints' AS constraint_type,
    COUNT(*)::text AS count
FROM pg_constraint
WHERE contype = 'u';

-- Check constraints
SELECT 
    'Check Constraints' AS constraint_type,
    COUNT(*)::text AS count
FROM pg_constraint
WHERE contype = 'c';

-- Foreign key details
SELECT 
    conrelid::regclass AS table_from,
    conname AS constraint_name,
    confrelid::regclass AS references_table
FROM pg_constraint
WHERE contype = 'f'
ORDER BY conrelid::regclass::text
LIMIT 50;

-- -----------------------------------------------------------------------------
-- 7. SEQUENCE VALIDATION
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '7. SEQUENCE VALIDATION'
\echo '=============================================='

-- List all sequences with current values
SELECT 
    schemaname,
    sequencename,
    last_value,
    start_value,
    increment_by,
    max_value,
    cycle
FROM pg_sequences
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY schemaname, sequencename;

-- -----------------------------------------------------------------------------
-- 8. VIEW INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '8. VIEW INVENTORY'
\echo '=============================================='

SELECT 
    'Total Views' AS metric,
    COUNT(*)::text AS value
FROM information_schema.views
WHERE table_schema NOT IN ('pg_catalog', 'information_schema');

SELECT 
    table_schema,
    table_name AS view_name,
    is_updatable
FROM information_schema.views
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;

-- -----------------------------------------------------------------------------
-- 9. FUNCTION AND PROCEDURE INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '9. FUNCTION AND PROCEDURE INVENTORY'
\echo '=============================================='

SELECT 
    'Total Functions' AS metric,
    COUNT(*)::text AS value
FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema');

SELECT 
    n.nspname AS schema_name,
    p.proname AS function_name,
    pg_get_function_arguments(p.oid) AS arguments,
    CASE p.prokind
        WHEN 'f' THEN 'function'
        WHEN 'p' THEN 'procedure'
        WHEN 'a' THEN 'aggregate'
        WHEN 'w' THEN 'window'
    END AS type
FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY n.nspname, p.proname
LIMIT 50;

-- -----------------------------------------------------------------------------
-- 10. TRIGGER INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '10. TRIGGER INVENTORY'
\echo '=============================================='

SELECT 
    'Total Triggers' AS metric,
    COUNT(*)::text AS value
FROM information_schema.triggers
WHERE trigger_schema NOT IN ('pg_catalog', 'information_schema');

SELECT 
    trigger_schema,
    trigger_name,
    event_manipulation,
    event_object_table,
    action_timing
FROM information_schema.triggers
WHERE trigger_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY trigger_schema, event_object_table, trigger_name;

-- -----------------------------------------------------------------------------
-- 11. EXTENSION INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '11. EXTENSION INVENTORY'
\echo '=============================================='

SELECT 
    extname AS extension_name,
    extversion AS version,
    n.nspname AS schema
FROM pg_extension e
JOIN pg_namespace n ON e.extnamespace = n.oid
ORDER BY extname;

-- -----------------------------------------------------------------------------
-- 12. USER AND ROLE INVENTORY
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '12. USER AND ROLE INVENTORY'
\echo '=============================================='

SELECT 
    rolname AS role_name,
    rolsuper AS is_superuser,
    rolinherit AS can_inherit,
    rolcreaterole AS can_create_role,
    rolcreatedb AS can_create_db,
    rolcanlogin AS can_login,
    rolreplication AS can_replicate,
    rolconnlimit AS connection_limit
FROM pg_roles
WHERE rolname NOT LIKE 'pg_%'
ORDER BY rolname;

-- -----------------------------------------------------------------------------
-- 13. TABLE CHECKSUMS (Sample)
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '13. TABLE CHECKSUMS (Sample - First 1000 rows)'
\echo '=============================================='

-- Note: This is a sample checksum approach. For production, use specific tables.
-- Requires pgcrypto extension for md5 aggregation

-- Example checksum query (uncomment and modify for specific tables):
/*
-- Enable pgcrypto if not already enabled
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Calculate checksum for a specific table
SELECT 
    'your_table' AS table_name,
    md5(string_agg(md5(t::text), '' ORDER BY id)) AS table_checksum
FROM (
    SELECT * FROM public.your_table ORDER BY id LIMIT 1000
) t;
*/

-- Generic approach using row counts and sample data
SELECT 
    'Checksum validation requires table-specific queries' AS note,
    'Compare row counts and sample data between source and target' AS recommendation;

-- -----------------------------------------------------------------------------
-- 14. DATA DISTRIBUTION CHECK
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '14. DATA DISTRIBUTION CHECK'
\echo '=============================================='

-- Check for NULL values in key columns (modify table/column names as needed)
-- This helps identify data quality issues

-- Example:
/*
SELECT 
    'vaults' AS table_name,
    'id' AS column_name,
    COUNT(*) FILTER (WHERE id IS NULL) AS null_count,
    COUNT(*) AS total_count
FROM public.vaults;
*/

SELECT 
    'Run table-specific NULL checks for critical columns' AS recommendation;

-- -----------------------------------------------------------------------------
-- 15. REPLICATION STATUS (if applicable)
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '15. REPLICATION STATUS'
\echo '=============================================='

-- Check replication slots
SELECT 
    slot_name,
    plugin,
    slot_type,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots;

-- Check WAL position
SELECT 
    pg_current_wal_lsn() AS current_wal_lsn,
    pg_walfile_name(pg_current_wal_lsn()) AS current_wal_file;

-- -----------------------------------------------------------------------------
-- 16. SUMMARY STATISTICS
-- -----------------------------------------------------------------------------
\echo ''
\echo '=============================================='
\echo '16. SUMMARY STATISTICS'
\echo '=============================================='

SELECT 
    'Database Size' AS metric,
    pg_size_pretty(pg_database_size(current_database())) AS value
UNION ALL
SELECT 
    'Total Tables',
    COUNT(*)::text
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
  AND table_type = 'BASE TABLE'
UNION ALL
SELECT 
    'Total Indexes',
    COUNT(*)::text
FROM pg_indexes
WHERE schemaname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
UNION ALL
SELECT 
    'Total Sequences',
    COUNT(*)::text
FROM pg_sequences
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
UNION ALL
SELECT 
    'Total Views',
    COUNT(*)::text
FROM information_schema.views
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
UNION ALL
SELECT 
    'Total Functions',
    COUNT(*)::text
FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
UNION ALL
SELECT 
    'Total Triggers',
    COUNT(*)::text
FROM information_schema.triggers
WHERE trigger_schema NOT IN ('pg_catalog', 'information_schema')
UNION ALL
SELECT 
    'Total Extensions',
    COUNT(*)::text
FROM pg_extension;

\echo ''
\echo '=============================================='
\echo 'VALIDATION COMPLETE'
\echo '=============================================='
\echo 'Compare these results between source and target databases.'
\echo 'Pay special attention to:'
\echo '  - Row counts for all tables'
\echo '  - Sequence values'
\echo '  - Index and constraint counts'
\echo '  - Extension availability'
\echo '=============================================='
