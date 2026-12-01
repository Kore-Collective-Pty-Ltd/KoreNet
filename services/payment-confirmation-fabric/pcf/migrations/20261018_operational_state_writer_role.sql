-- PCF operational-state writer: least-privilege role. NOT APPLIED — run only after an approved,
-- quiesced state export/import plan (see PCF-STATE-MSSQL.md). Requires 20261012_operational_state_v1.sql.
-- The Entra principal is created separately: CREATE USER [<pcf-state-writer-app>] FROM EXTERNAL PROVIDER;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF DATABASE_PRINCIPAL_ID(N'pcf_state_writer') IS NULL
    CREATE ROLE pcf_state_writer AUTHORIZATION dbo;
GRANT SELECT, INSERT, UPDATE ON OBJECT::pcf.StateRecords TO pcf_state_writer;
-- History is append-only; no UPDATE/DELETE.
GRANT SELECT, INSERT ON OBJECT::pcf.StateHistory TO pcf_state_writer;
DENY DELETE ON SCHEMA::pcf TO pcf_state_writer;
DENY UPDATE ON OBJECT::pcf.StateHistory TO pcf_state_writer;
COMMIT TRANSACTION;
-- ALTER ROLE pcf_state_writer ADD MEMBER [<pcf-state-writer-app>];
