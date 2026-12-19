-- Migration: AddGlAccountMappings (SQL Server)
-- Created: 2026-12-18
-- Description: Registered GL account mappings used by tiered settlement posting.
-- Required by: KoreNet.API Services/GlAccountResolutionService

IF OBJECT_ID(N'fabric.gl_account_mappings', N'U') IS NULL
CREATE TABLE [fabric].[gl_account_mappings] (
    [id] nvarchar(100) NOT NULL,
    [payment_reference] nvarchar(100) NULL,
    [bank_code] nvarchar(100) NULL,
    [currency] nvarchar(10) NOT NULL,
    [account_code] nvarchar(100) NOT NULL,
    [account_name] nvarchar(200) NOT NULL,
    [mapping_type] nvarchar(30) NOT NULL,
    [priority] int NOT NULL CONSTRAINT [DF_gl_account_mappings_priority] DEFAULT 0,
    [is_active] bit NOT NULL CONSTRAINT [DF_gl_account_mappings_is_active] DEFAULT 1,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_gl_account_mappings] PRIMARY KEY ([id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_gl_account_mappings_type_currency_active' AND object_id = OBJECT_ID(N'fabric.gl_account_mappings'))
CREATE INDEX [ix_gl_account_mappings_type_currency_active]
    ON [fabric].[gl_account_mappings] ([mapping_type], [currency], [is_active]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_gl_account_mappings_payment_currency_active' AND object_id = OBJECT_ID(N'fabric.gl_account_mappings'))
CREATE INDEX [ix_gl_account_mappings_payment_currency_active]
    ON [fabric].[gl_account_mappings] ([payment_reference], [currency], [is_active]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_gl_account_mappings_bank_currency_active' AND object_id = OBJECT_ID(N'fabric.gl_account_mappings'))
CREATE INDEX [ix_gl_account_mappings_bank_currency_active]
    ON [fabric].[gl_account_mappings] ([bank_code], [currency], [is_active]);

-- Global suspense registration. Internal GL/clearing account code, not a secret.
IF NOT EXISTS (SELECT 1 FROM [fabric].[gl_account_mappings] WHERE [id] = 'GLMAP-SUSPENSE-GLOBAL')
INSERT INTO [fabric].[gl_account_mappings]
    ([id], [payment_reference], [bank_code], [currency], [account_code], [account_name],
     [mapping_type], [priority], [is_active], [created_at], [updated_at])
VALUES
    ('GLMAP-SUSPENSE-GLOBAL', NULL, NULL, '*', 'GL-SUSPENSE-UNALLOCATED',
     'GL suspense / unallocated settlement postings', 'SUSPENSE', 0, 1,
     SYSUTCDATETIME(), SYSUTCDATETIME());
