-- Ledger Truth Mesh discrepancy writer: least-privilege, append-only role.
-- Requires 20261102_ledger_discrepancies_v1.sql. Idempotent; apply via the governed DB change path
-- (pipelines/deploy-finality-truth-mesh.yml). The PCF ledger writer principal is added separately:
--   ALTER ROLE pcf_ledger_discrepancy_writer ADD MEMBER [<pcf-ledger-writer>];
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF DATABASE_PRINCIPAL_ID(N'pcf_ledger_discrepancy_writer') IS NULL
    CREATE ROLE pcf_ledger_discrepancy_writer AUTHORIZATION dbo;
-- Duplicate-key (2627/2601) on INSERT is the idempotent-replay signal, so INSERT alone suffices.
GRANT INSERT ON OBJECT::ledger.LedgerDiscrepancies TO pcf_ledger_discrepancy_writer;
GRANT INSERT ON OBJECT::ledger.LedgerDiscrepancyResolutions TO pcf_ledger_discrepancy_writer;
DENY UPDATE, DELETE ON OBJECT::ledger.LedgerDiscrepancies TO pcf_ledger_discrepancy_writer;
DENY UPDATE, DELETE ON OBJECT::ledger.LedgerDiscrepancyResolutions TO pcf_ledger_discrepancy_writer;
COMMIT TRANSACTION;
