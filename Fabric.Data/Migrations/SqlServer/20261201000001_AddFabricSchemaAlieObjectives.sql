-- Migration: AddFabricSchemaAlieObjectives
-- Created: 2026-12-01
-- Description: ALIE liquidity objectives consolidated schema (alie.objectives).
--   Backs the v1 objectives API after the module-private AlieDbContext merge
--   regression was rewired to the shared FabricDbContext. Additive and
--   idempotent for Scripts/_apply_module_ddl_sqlserver.py.

IF SCHEMA_ID(N'alie') IS NULL
EXEC(N'CREATE SCHEMA [alie]');

IF OBJECT_ID(N'alie.objectives', N'U') IS NULL
CREATE TABLE [alie].[objectives] (
    [ObjectiveId] nvarchar(450) NOT NULL,
    [Entity] nvarchar(max) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [RegisteredAt] datetime2 NOT NULL,
    [UpdatedAt] datetime2 NOT NULL,
    [IdempotencyKey] nvarchar(max) NOT NULL,
    [Document] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_objectives] PRIMARY KEY ([ObjectiveId])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_objectives_IsActive' AND object_id = OBJECT_ID(N'alie.objectives'))
CREATE INDEX [IX_objectives_IsActive] ON [alie].[objectives] ([IsActive]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_objectives_RegisteredAt' AND object_id = OBJECT_ID(N'alie.objectives'))
CREATE INDEX [IX_objectives_RegisteredAt] ON [alie].[objectives] ([RegisteredAt]);
