-- RETIRED (PostgreSQL retirement): superseded by Azure SQL enforcement in
-- infra/sql/003_create_triggers.sql. KoreNetProd is authoritative; provenance only - do not run.
BEGIN;

LOCK TABLE ledger."GenesisAnchors", ledger."ForensicEvents" IN SHARE ROW EXCLUSIVE MODE;

DO $$
DECLARE
    audit_table text;
    operation text;
    expected_type smallint;
    trigger_suffix text;
BEGIN
    FOREACH audit_table IN ARRAY ARRAY['GenesisAnchors', 'ForensicEvents'] LOOP
        FOREACH operation IN ARRAY ARRAY['UPDATE', 'DELETE', 'TRUNCATE'] LOOP
            expected_type := CASE operation WHEN 'UPDATE' THEN 18 WHEN 'DELETE' THEN 10 ELSE 34 END;
            trigger_suffix := CASE operation WHEN 'UPDATE' THEN 'Update' WHEN 'DELETE' THEN 'Delete' ELSE 'Truncate' END;
            IF NOT EXISTS (
                SELECT 1 FROM pg_trigger trigger_definition
                JOIN pg_class relation ON relation.oid = trigger_definition.tgrelid
                JOIN pg_namespace namespace ON namespace.oid = relation.relnamespace
                WHERE namespace.nspname = 'ledger' AND relation.relname = audit_table
                  AND trigger_definition.tgname = 'TR_' || audit_table || '_Prevent' || trigger_suffix
                  AND trigger_definition.tgtype = expected_type
                  AND trigger_definition.tgenabled = 'A'
                  AND trigger_definition.tgfoid = to_regprocedure('ledger.reject_audit_record_mutation()')
                  AND NOT trigger_definition.tgisinternal
            ) THEN
                RAISE EXCEPTION 'Append-only trigger missing, disabled or incompatible: %.%', audit_table, operation;
            END IF;
        END LOOP;

        -- Zero-row statements test statement-level enforcement without modifying audit records.
        BEGIN
            EXECUTE format('UPDATE ledger.%I SET "Id" = "Id" WHERE false', audit_table);
            RAISE EXCEPTION 'Append-only UPDATE enforcement failed: %', audit_table;
        EXCEPTION WHEN SQLSTATE 'P7501' THEN
            NULL;
        END;
        BEGIN
            EXECUTE format('DELETE FROM ledger.%I WHERE false', audit_table);
            RAISE EXCEPTION 'Append-only DELETE enforcement failed: %', audit_table;
        EXCEPTION WHEN SQLSTATE 'P7501' THEN
            NULL;
        END;
    END LOOP;
END;
$$;

ROLLBACK;