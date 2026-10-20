SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID(N'crm.crm_intelligence_records', N'U') IS NOT NULL
BEGIN
    IF EXISTS (SELECT 1 FROM crm.crm_intelligence_records WITH (TABLOCKX, HOLDLOCK))
        THROW 51000, 'Refusing to drop populated CRM intelligence records', 1;
    DROP TABLE crm.crm_intelligence_records;
END;

COMMIT TRANSACTION;