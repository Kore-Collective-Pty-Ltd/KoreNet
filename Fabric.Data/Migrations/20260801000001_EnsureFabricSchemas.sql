-- 20260801000001_EnsureFabricSchemas
--
-- Declares the complete final-state schema set of the KoreNet Fabric database
-- (korenet_fabric). Prior to this migration only 5 of the 37 live schemas were
-- declared in any tracked migration, so the database's final state was not
-- reproducible from source.
--
-- Structural and idempotent: CREATE SCHEMA IF NOT EXISTS only. It creates no
-- tables, moves no data, and is a no-op against a database where the schemas
-- already exist. Safe to re-run.

CREATE SCHEMA IF NOT EXISTS card_issuance;
CREATE SCHEMA IF NOT EXISTS dashboard;
CREATE SCHEMA IF NOT EXISTS finality;
CREATE SCHEMA IF NOT EXISTS genesis_audit;
CREATE SCHEMA IF NOT EXISTS genesis_core;
CREATE SCHEMA IF NOT EXISTS genesis_finalization;
CREATE SCHEMA IF NOT EXISTS genesis_ledger;
CREATE SCHEMA IF NOT EXISTS genesis_remediation;
CREATE SCHEMA IF NOT EXISTS genesis_reports;
CREATE SCHEMA IF NOT EXISTS genesis_topology;
CREATE SCHEMA IF NOT EXISTS gssc;
CREATE SCHEMA IF NOT EXISTS invariants;
CREATE SCHEMA IF NOT EXISTS koreid_control;
CREATE SCHEMA IF NOT EXISTS kors;
CREATE SCHEMA IF NOT EXISTS ledger;
CREATE SCHEMA IF NOT EXISTS ledger_finality;
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS payments_sa;
CREATE SCHEMA IF NOT EXISTS railsync;
CREATE SCHEMA IF NOT EXISTS readiness_audit;
CREATE SCHEMA IF NOT EXISTS readiness_core;
CREATE SCHEMA IF NOT EXISTS readiness_exceptions;
CREATE SCHEMA IF NOT EXISTS readiness_reports;
CREATE SCHEMA IF NOT EXISTS reconcile;
CREATE SCHEMA IF NOT EXISTS reconciliation;
CREATE SCHEMA IF NOT EXISTS sa_visibility;
CREATE SCHEMA IF NOT EXISTS sentinel;
CREATE SCHEMA IF NOT EXISTS sentinel_internal;
CREATE SCHEMA IF NOT EXISTS settlement;
CREATE SCHEMA IF NOT EXISTS settlement_authority;
CREATE SCHEMA IF NOT EXISTS teams;
CREATE SCHEMA IF NOT EXISTS treasury;
CREATE SCHEMA IF NOT EXISTS treasury_crypto;
CREATE SCHEMA IF NOT EXISTS verification_audit;
CREATE SCHEMA IF NOT EXISTS verification_checks;
CREATE SCHEMA IF NOT EXISTS verification_core;
CREATE SCHEMA IF NOT EXISTS verification_reports;

INSERT INTO public."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260801000001_EnsureFabricSchemas', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
