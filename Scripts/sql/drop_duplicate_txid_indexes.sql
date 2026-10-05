-- drop_duplicate_txid_indexes.sql
-- Removes duplicate unique indexes accumulated on public."Transactions"(txid).
-- A migration loop created Transactions_txid_key1 .. _keyNNNNN — all enforcing
-- the same uniqueness, each paid for on every write.
--
-- Strategy: keep the lexicographically smallest index name (canonical
-- "Transactions_txid_key" if present, else the first _keyN), drop the rest.
-- Run inside a transaction; index drops take locks but are fast.
-- Usage: psql "<dsn>" -f drop_duplicate_txid_indexes.sql

BEGIN;

-- Preview what will be kept / dropped before committing:
SELECT indexname,
       CASE WHEN indexname = (
            SELECT min(indexname) FROM pg_indexes
            WHERE schemaname='public' AND tablename='Transactions'
              AND indexname LIKE 'Transactions\_txid\_key%')
            THEN 'KEEP' ELSE 'DROP' END AS action
FROM pg_indexes
WHERE schemaname='public' AND tablename='Transactions'
  AND indexname LIKE 'Transactions\_txid\_key%'
ORDER BY indexname;

DO $$
DECLARE
    survivor text;
    idx      text;
    dropped  int := 0;
BEGIN
    SELECT min(indexname) INTO survivor
    FROM pg_indexes
    WHERE schemaname='public' AND tablename='Transactions'
      AND indexname LIKE 'Transactions\_txid\_key%';

    FOR idx IN
        SELECT indexname FROM pg_indexes
        WHERE schemaname='public' AND tablename='Transactions'
          AND indexname LIKE 'Transactions\_txid\_key%'
          AND indexname <> survivor
        ORDER BY indexname
    LOOP
        EXECUTE format('DROP INDEX IF EXISTS public.%I', idx);
        dropped := dropped + 1;
    END LOOP;

    RAISE NOTICE 'Dropped % duplicate indexes; kept %', dropped, survivor;
END $$;

-- Verify exactly one txid index remains, then COMMIT:
SELECT count(*) AS txid_indexes_remaining
FROM pg_indexes
WHERE schemaname='public' AND tablename='Transactions'
  AND indexname LIKE 'Transactions\_txid\_key%';

COMMIT;
