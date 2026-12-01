SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF SCHEMA_ID(N'crm') IS NULL EXEC(N'CREATE SCHEMA crm');

IF OBJECT_ID(N'crm.crm_intelligence_records', N'U') IS NULL
BEGIN
    CREATE TABLE crm.crm_intelligence_records (
        tenant_id uniqueidentifier NOT NULL,
        collection nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
        record_id nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
        record_json nvarchar(max) NOT NULL,
        created_at datetime2(6) NOT NULL DEFAULT SYSUTCDATETIME(),
        updated_at datetime2(6) NOT NULL DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_crm_intelligence_records PRIMARY KEY (tenant_id, collection, record_id),
        CONSTRAINT CK_crm_intelligence_collection CHECK (
            collection IN (N'customers', N'accounts', N'contacts', N'opportunities',
                           N'communications', N'contracts', N'leads')
        ),
        CONSTRAINT CK_crm_intelligence_id CHECK (LEN(LTRIM(RTRIM(record_id))) > 0),
        CONSTRAINT CK_crm_intelligence_json CHECK (
            ISJSON(record_json) = 1
            AND JSON_VALUE(record_json, '$.id') IS NOT NULL
            AND JSON_VALUE(record_json, '$.id') COLLATE Latin1_General_100_BIN2 = record_id
        )
    );
END;

COMMIT TRANSACTION;