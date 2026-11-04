-- Least-privilege, time-boxed grants for the CRM SQL cutover (owner approval required:
-- RBAC scope change). Target: KoreNetProd on korenet-sql-san-prod.
-- Principal: uami-mcp-eventbus-korenet-prod (Workload Identity of
-- korenet-copilot/mcp-runbook-executor; already a database user, currently no roles).
--
-- Enables only:
--   RB-CRM-SQL-SCHEMA-ALIGN-001   ALTER on schema crm + CREATE TABLE (migrations 002 + 004)
--   RB-CRM-SQL-CUTOVER-RESYNC-001 SELECT/INSERT/UPDATE on schema crm (no DELETE)
-- Revoke with crm_executor_grants_revoke.sql immediately after the cutover verifies.

SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF DATABASE_PRINCIPAL_ID(N'uami-mcp-eventbus-korenet-prod') IS NULL
    THROW 50010, N'Executor principal uami-mcp-eventbus-korenet-prod is not a database user', 1;
IF SCHEMA_ID(N'crm') IS NULL
    THROW 50011, N'Schema crm does not exist', 1;

GRANT SELECT, INSERT, UPDATE ON SCHEMA::crm TO [uami-mcp-eventbus-korenet-prod];
GRANT ALTER ON SCHEMA::crm TO [uami-mcp-eventbus-korenet-prod];
GRANT CREATE TABLE TO [uami-mcp-eventbus-korenet-prod];

COMMIT TRANSACTION;
