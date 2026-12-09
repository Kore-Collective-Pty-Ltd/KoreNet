-- 178_tools_node_python.sql
-- pg2sql wave 2 (P13 tools-node-python): Azure SQL home for the Financial SSOT
-- read path used by Tools/financial_ssot.py.
--
-- Faithful T-SQL translation of the retired PostgreSQL DDL
-- db/migrations/20260524_financial_ssot.sql (database korenet_crm, schema public)
-- into the consolidated KoreNetProd database under the [crm] schema (the
-- korenet_crm public schema maps to [crm], see 010_consolidated.sql).
--
--   UUID gen_random_uuid()  -> UNIQUEIDENTIFIER DEFAULT NEWID()
--   TEXT                    -> NVARCHAR(n) for keyed/indexed columns, else NVARCHAR(MAX)
--   NUMERIC(24,4)           -> DECIMAL(24,4)   (exact; never float)
--   JSONB DEFAULT '{}'      -> NVARCHAR(MAX) DEFAULT N'{}' + ISJSON check
--   TIMESTAMPTZ DEFAULT NOW -> DATETIMEOFFSET DEFAULT SYSDATETIMEOFFSET()
--   CURRENT_DATE            -> CAST(SYSUTCDATETIME() AS DATE)
--   partial index (isin)    -> filtered index
--
-- Schema/DDL only. Idempotent. NOT applied by the porting worker; apply only via
-- the governed Azure SQL migration path. The SSOT import (write) path remains
-- fail-closed pending an owner decision (EXCLUDED-UNGATED-FINANCIAL-WRITE).

IF SCHEMA_ID(N'crm') IS NULL EXEC(N'CREATE SCHEMA [crm]');
GO

IF OBJECT_ID(N'crm.financial_ssot', N'U') IS NULL
BEGIN
    CREATE TABLE [crm].[financial_ssot] (
        [id]                  UNIQUEIDENTIFIER NOT NULL
            CONSTRAINT [DF_financial_ssot_id] DEFAULT NEWID(),
        [record_id]           NVARCHAR(400)    NOT NULL,
        [record_type]         NVARCHAR(64)     NOT NULL,
        [category]            NVARCHAR(64)     NOT NULL
            CONSTRAINT [DF_financial_ssot_category] DEFAULT N'instrument',
        [name]                NVARCHAR(MAX)    NULL,
        [issuer]              NVARCHAR(400)    NULL,
        [holder]              NVARCHAR(MAX)    NULL,
        [currency]            NVARCHAR(16)     NULL
            CONSTRAINT [DF_financial_ssot_currency] DEFAULT N'USD',
        [amount]              DECIMAL(24, 4)   NULL,
        [face_value]          DECIMAL(24, 4)   NULL,
        [isin]                NVARCHAR(64)     NULL,
        [cusip]               NVARCHAR(64)     NULL,
        [instrument_kore_id]  NVARCHAR(400)    NULL,
        [uetr]                NVARCHAR(64)     NULL,
        [status]              NVARCHAR(64)     NULL
            CONSTRAINT [DF_financial_ssot_status] DEFAULT N'ACTIVE',
        [issue_date]          DATE             NULL,
        [maturity_date]       DATE             NULL,
        [sector]              NVARCHAR(MAX)    NULL,
        [country]             NVARCHAR(64)     NULL,
        [source_system]       NVARCHAR(128)    NOT NULL,
        [source_path]         NVARCHAR(MAX)    NULL,
        [metadata]            NVARCHAR(MAX)    NULL
            CONSTRAINT [DF_financial_ssot_metadata] DEFAULT N'{}',
        [ssot_effective_from] DATE             NOT NULL
            CONSTRAINT [DF_financial_ssot_effective_from] DEFAULT CAST(SYSUTCDATETIME() AS DATE),
        [imported_at]         DATETIMEOFFSET   NULL
            CONSTRAINT [DF_financial_ssot_imported_at] DEFAULT SYSDATETIMEOFFSET(),
        [updated_at]          DATETIMEOFFSET   NULL
            CONSTRAINT [DF_financial_ssot_updated_at] DEFAULT SYSDATETIMEOFFSET(),
        CONSTRAINT [PK_financial_ssot] PRIMARY KEY ([id]),
        CONSTRAINT [UQ_financial_ssot_record_source] UNIQUE ([record_id], [source_system]),
        CONSTRAINT [CK_financial_ssot_metadata_json] CHECK ([metadata] IS NULL OR ISJSON([metadata]) = 1)
    );
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'crm.financial_ssot') AND name = N'financial_ssot_record_type_idx')
    CREATE INDEX [financial_ssot_record_type_idx] ON [crm].[financial_ssot] ([record_type]);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'crm.financial_ssot') AND name = N'financial_ssot_isin_idx')
    CREATE INDEX [financial_ssot_isin_idx] ON [crm].[financial_ssot] ([isin]) WHERE [isin] IS NOT NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'crm.financial_ssot') AND name = N'financial_ssot_category_idx')
    CREATE INDEX [financial_ssot_category_idx] ON [crm].[financial_ssot] ([category]);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'crm.financial_ssot') AND name = N'financial_ssot_source_idx')
    CREATE INDEX [financial_ssot_source_idx] ON [crm].[financial_ssot] ([source_system]);
GO
