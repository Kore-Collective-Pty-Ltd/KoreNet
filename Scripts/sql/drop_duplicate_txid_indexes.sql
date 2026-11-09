-- Remove duplicate UNIQUE constraints on public."Transactions"(txid).
--
-- A migration loop created Transactions_txid_key1 .. Transactions_txid_key11550,
-- each backed by its own unique index. Every INSERT maintained all of them.
--
-- EXECUTED 2026-10-05 against korenet_fabric (via psycopg2, autocommit=False,
-- batched commits of 1000). Before: 11,551 txid_key constraints. After: 1.
--
-- Notes learned on the live run:
--   * The objects are CONSTRAINTS (pg_constraint), not bare indexes. DROP INDEX
--     fails with "constraint ... requires it"; use ALTER TABLE ... DROP CONSTRAINT.
--   * One foreign key (Confirmations_txid_fkey) was bound to a duplicate index
--     (Transactions_txid_key11079). FKs depending on a duplicate must be dropped
--     first and re-created after, at which point they bind to the canonical
--     Transactions_txid_key (same column set).
--   * Keep exactly: Transactions_pkey and Transactions_txid_key.

\set ON_ERROR_STOP on
BEGIN;

-- 0. Before count
SELECT count(*) AS before_count
FROM pg_constraint c
JOIN pg_class t ON t.oid = c.conrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public' AND t.relname = 'Transactions'
  AND c.conname LIKE 'Transactions\_txid\_key%';

-- 1. Capture FKs that depend on a duplicate's index, drop them (recreated in step 3).
CREATE TEMP TABLE _fk_rebind AS
SELECT fk.conname, fk.conrelid::regclass::text AS tbl, pg_get_constraintdef(fk.oid) AS defn
FROM pg_depend d
JOIN pg_constraint fk ON fk.oid = d.objid AND fk.contype = 'f'
JOIN pg_constraint uq ON uq.conindid = d.refobjid
JOIN pg_class t ON t.oid = uq.conrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE d.classid = 'pg_constraint'::regclass AND d.refclassid = 'pg_class'::regclass
  AND n.nspname = 'public' AND t.relname = 'Transactions'
  AND uq.conname LIKE 'Transactions\_txid\_key%' AND uq.conname <> 'Transactions_txid_key';

DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT * FROM _fk_rebind LOOP
    EXECUTE format('ALTER TABLE %s DROP CONSTRAINT IF EXISTS %I', r.tbl, r.conname);
  END LOOP;
END $$;

-- 2. Drop every duplicate unique constraint, keeping the canonical one.
DO $$
DECLARE r record;
BEGIN
  FOR r IN
    SELECT c.conname
    FROM pg_constraint c
    JOIN pg_class t ON t.oid = c.conrelid
    JOIN pg_namespace n ON n.oid = t.relnamespace
    WHERE n.nspname = 'public' AND t.relname = 'Transactions'
      AND c.conname LIKE 'Transactions\_txid\_key%'
      AND c.conname <> 'Transactions_txid_key'
  LOOP
    EXECUTE format('ALTER TABLE public."Transactions" DROP CONSTRAINT IF EXISTS %I', r.conname);
  END LOOP;
END $$;

-- 3. Recreate the FKs; they now bind to Transactions_txid_key.
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT * FROM _fk_rebind LOOP
    EXECUTE format('ALTER TABLE %s ADD CONSTRAINT %I %s', r.tbl, r.conname, r.defn);
  END LOOP;
END $$;

-- 4. After count (expect 1)
SELECT count(*) AS after_count
FROM pg_constraint c
JOIN pg_class t ON t.oid = c.conrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public' AND t.relname = 'Transactions'
  AND c.conname LIKE 'Transactions\_txid\_key%';

COMMIT;
