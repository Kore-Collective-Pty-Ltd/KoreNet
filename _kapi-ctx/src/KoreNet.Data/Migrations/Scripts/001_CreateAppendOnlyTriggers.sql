-- RETIRED (PostgreSQL retirement): superseded by infra/sql/003_create_triggers.sql
-- (Azure SQL / T-SQL append-only enforcement). KoreNetProd is authoritative; provenance only - do not run.
BEGIN;

-- Fail before altering enforcement if the owning EF migrations have not run.
LOCK TABLE ledger."GenesisAnchors", ledger."ForensicEvents" IN ACCESS EXCLUSIVE MODE;

CREATE OR REPLACE FUNCTION ledger.reject_audit_record_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
    RAISE EXCEPTION USING
        ERRCODE = 'P7501',
        MESSAGE = format('APPEND-ONLY VIOLATION: %s is not permitted on %I.%I', TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME);
END;
$$;

DROP TRIGGER IF EXISTS "TR_GenesisAnchors_PreventUpdate" ON ledger."GenesisAnchors";
DROP TRIGGER IF EXISTS "TR_GenesisAnchors_PreventDelete" ON ledger."GenesisAnchors";
DROP TRIGGER IF EXISTS "TR_GenesisAnchors_PreventTruncate" ON ledger."GenesisAnchors";
CREATE TRIGGER "TR_GenesisAnchors_PreventUpdate"
    BEFORE UPDATE ON ledger."GenesisAnchors"
    FOR EACH STATEMENT EXECUTE FUNCTION ledger.reject_audit_record_mutation();
CREATE TRIGGER "TR_GenesisAnchors_PreventDelete"
    BEFORE DELETE ON ledger."GenesisAnchors"
    FOR EACH STATEMENT EXECUTE FUNCTION ledger.reject_audit_record_mutation();
CREATE TRIGGER "TR_GenesisAnchors_PreventTruncate"
    BEFORE TRUNCATE ON ledger."GenesisAnchors"
    FOR EACH STATEMENT EXECUTE FUNCTION ledger.reject_audit_record_mutation();
ALTER TABLE ledger."GenesisAnchors" ENABLE ALWAYS TRIGGER "TR_GenesisAnchors_PreventUpdate";
ALTER TABLE ledger."GenesisAnchors" ENABLE ALWAYS TRIGGER "TR_GenesisAnchors_PreventDelete";
ALTER TABLE ledger."GenesisAnchors" ENABLE ALWAYS TRIGGER "TR_GenesisAnchors_PreventTruncate";

DROP TRIGGER IF EXISTS "TR_ForensicEvents_PreventUpdate" ON ledger."ForensicEvents";
DROP TRIGGER IF EXISTS "TR_ForensicEvents_PreventDelete" ON ledger."ForensicEvents";
DROP TRIGGER IF EXISTS "TR_ForensicEvents_PreventTruncate" ON ledger."ForensicEvents";
CREATE TRIGGER "TR_ForensicEvents_PreventUpdate"
    BEFORE UPDATE ON ledger."ForensicEvents"
    FOR EACH STATEMENT EXECUTE FUNCTION ledger.reject_audit_record_mutation();
CREATE TRIGGER "TR_ForensicEvents_PreventDelete"
    BEFORE DELETE ON ledger."ForensicEvents"
    FOR EACH STATEMENT EXECUTE FUNCTION ledger.reject_audit_record_mutation();
CREATE TRIGGER "TR_ForensicEvents_PreventTruncate"
    BEFORE TRUNCATE ON ledger."ForensicEvents"
    FOR EACH STATEMENT EXECUTE FUNCTION ledger.reject_audit_record_mutation();
ALTER TABLE ledger."ForensicEvents" ENABLE ALWAYS TRIGGER "TR_ForensicEvents_PreventUpdate";
ALTER TABLE ledger."ForensicEvents" ENABLE ALWAYS TRIGGER "TR_ForensicEvents_PreventDelete";
ALTER TABLE ledger."ForensicEvents" ENABLE ALWAYS TRIGGER "TR_ForensicEvents_PreventTruncate";

COMMIT;