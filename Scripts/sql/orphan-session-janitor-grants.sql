-- orphan-session-janitor-grants.sql
-- ONE-TIME setup — run as a database owner / user with CONTROL on KoreNetProd.
--
-- Grants the permissions the session janitor and the verification suite need:
--   1. ALTER ANY CONNECTION  -> allows the service principal to KILL orphaned
--      sessions (sleeping with an open transaction) inside this database.
--   2. VIEW DATABASE PERFORMANCE STATE -> full DMV visibility (dm_exec_sessions,
--      dm_os_waiting_tasks, dm_tran_locks) for the janitor AND for the
--      no_blocking_locks verification control, which currently runs with
--      best-effort (self-only) visibility.
--
-- Principals:
--   [806affba-91cf-427b-b5bd-2442e24b4961]  service-principal database user
--                                           (KORENET_MSSQL_SP_CONNECTION_STRING)
--   [wi-fa3e9230-7400]                      managed-identity database user used by
--                                           the posting/verification workloads
--                                           (and sql-mcp read-only access)
--
-- Safe to re-run: GRANT is idempotent.

GRANT ALTER ANY CONNECTION TO [806affba-91cf-427b-b5bd-2442e24b4961];
GRANT VIEW DATABASE PERFORMANCE STATE TO [806affba-91cf-427b-b5bd-2442e24b4961];
GRANT VIEW DATABASE PERFORMANCE STATE TO [wi-fa3e9230-7400];
GO

-- Verify (expected: three rows, all GRANT):
SELECT dp.name AS principal, p.permission_name, p.state_desc
FROM sys.database_permissions p
JOIN sys.database_principals dp ON dp.principal_id = p.grantee_principal_id
WHERE dp.name IN (N'806affba-91cf-427b-b5bd-2442e24b4961', N'wi-fa3e9230-7400')
  AND p.permission_name IN (N'ALTER ANY CONNECTION', N'VIEW DATABASE PERFORMANCE STATE');
GO
