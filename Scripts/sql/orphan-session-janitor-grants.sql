-- orphan-session-janitor-grants.sql
-- ONE-TIME setup — run as a database owner / user with CONTROL on KoreNetProd.
-- APPLIED 2026-12-31 by korenet_svc_login (db_owner, migration-runner-sql).
--
-- Grants the permissions the session janitor and the verification suite need:
--   1. KILL DATABASE CONNECTION  -> Azure SQL Database database-level
--      permission that allows the service principal to KILL orphaned sessions
--      (sleeping with an open transaction). NOTE: ALTER ANY CONNECTION is a
--      server-level securable and is NOT grantable inside Azure SQL Database.
--   2. VIEW DATABASE PERFORMANCE STATE -> full DMV visibility (dm_exec_sessions,
--      dm_os_waiting_tasks, dm_tran_locks) for the janitor AND for the
--      no_blocking_locks verification control.
--
-- Principals (actual database principal names on KoreNetProd):
--   [KoreNet Email Service]  EXTERNAL_USER whose sid maps to the service
--                            principal 806affba-91cf-427b-b5bd-2442e24b4961
--                            (KORENET_MSSQL_SP_CONNECTION_STRING)
--   [wi-fa3e9230-7400]       managed-identity database user used by the
--                            posting/verification workloads and sql-mcp
--
-- Safe to re-run: GRANT is idempotent.

GRANT KILL DATABASE CONNECTION TO [KoreNet Email Service];
GRANT VIEW DATABASE PERFORMANCE STATE TO [KoreNet Email Service];
GRANT VIEW DATABASE PERFORMANCE STATE TO [wi-fa3e9230-7400];
GO

-- Verify (expected: three rows, all GRANT):
SELECT dp.name AS principal, p.permission_name, p.state_desc
FROM sys.database_permissions p
JOIN sys.database_principals dp ON dp.principal_id = p.grantee_principal_id
WHERE dp.name IN (N'KoreNet Email Service', N'wi-fa3e9230-7400')
  AND p.permission_name IN (N'KILL DATABASE CONNECTION', N'VIEW DATABASE PERFORMANCE STATE');
GO
