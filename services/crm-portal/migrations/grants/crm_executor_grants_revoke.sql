-- Revokes the time-boxed CRM cutover grants (see crm_executor_grants.sql).
SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF DATABASE_PRINCIPAL_ID(N'uami-mcp-eventbus-korenet-prod') IS NOT NULL
BEGIN
    REVOKE CREATE TABLE FROM [uami-mcp-eventbus-korenet-prod];
    REVOKE ALTER ON SCHEMA::crm FROM [uami-mcp-eventbus-korenet-prod];
    REVOKE SELECT, INSERT, UPDATE ON SCHEMA::crm FROM [uami-mcp-eventbus-korenet-prod];
END;

COMMIT TRANSACTION;
