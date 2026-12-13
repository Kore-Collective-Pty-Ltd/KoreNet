-- 186_fabric_vaults_defaults.sql
-- Remediation azure-sql-schema-gaps (gap 1): DEFAULT constraints for
-- [fabric].[Vaults] NOT NULL columns that RB-BANK-VAULT-CREATE-001
-- (Scripts/rb_bank_vault_create_001.py INSERT_VAULT_SQL) does not supply.
--
-- Both Azure SQL shapes of this table declare these columns NOT NULL with no
-- default: db/azure-sql/010_consolidated.sql:2911-2919 and
-- db/azure-sql/_model_fabric.sql:5566-5573 (the live drift pack
-- db/azure-sql/_drift_pack.json reports SecondaryCustodians, JointOwners,
-- OwnershipTier and OwnershipEvidenceRef as "extra_required" on live).
-- A default is added ONLY where the PostgreSQL schema evidences it; each
-- value below is the PG default carried over verbatim (PG text[] '{}' is
-- stored as the JSON array '[]' on Azure SQL, exactly as the EF SqlServer
-- baseline does for the same columns: Fabric.Data/Migrations/
-- 20261005092932_SqlServerBaseline.cs:7729 defaultValueSql "'[]'").
-- The CLR initialisers in Fabric.Data/Data/Models/VaultRecord.cs agree.
--
--   Column                     Default   PG evidence
--   EnableInfinityFeatures     0         migrations-sql/fabric-data-update.sql:938  (DEFAULT FALSE)   VaultRecord.cs:22
--   EnableDrawdownManagement   0         migrations-sql/fabric-data-update.sql:945  (DEFAULT FALSE)   VaultRecord.cs:23
--   EnableImmediateSettlement  0         migrations-sql/fabric-data-update.sql:952  (DEFAULT FALSE)   VaultRecord.cs:24
--   Custodian                  N''       migrations-sql/fabric-data-update.sql:959  (DEFAULT '')      VaultRecord.cs:25
--   SecondaryCustodians        N'[]'     Fabric.Data/Migrations/20260813000001_AddVaultOwnershipStructure.sql:18 (DEFAULT '{}')
--   JointOwners                N'[]'     Fabric.Data/Migrations/20260813000001_AddVaultOwnershipStructure.sql:19 (DEFAULT '{}')
--   OwnershipTier              0         Fabric.Data/Migrations/20260813000001_AddVaultOwnershipStructure.sql:20 (DEFAULT 0 = Unassigned, OwnershipTier.cs)
--   OwnershipEvidenceRef       N''       Fabric.Data/Migrations/20260813000001_AddVaultOwnershipStructure.sql:21 (DEFAULT '' = unevidenced)
--   EncryptedOwnerId           N''       create_fabric_database_schema.sql:14       (DEFAULT '')      VaultRecord.cs:10
--   CallableInsuranceBondId    N''       create_fabric_database_schema.sql:22       (DEFAULT '')      VaultRecord.cs:19
--
-- EncryptedOwnerId / CallableInsuranceBondId are NOT NULL in _model_fabric.sql
-- (:5554, :5563) but NULL in 010_consolidated.sql (:2890, :2898). Every
-- statement below is guarded on "column exists AND is NOT NULL AND has no
-- default", so a nullable column keeps its NULL-on-omit behaviour and an
-- existing default is never replaced.
--
-- NOT changed here (financial policy; owner decision): CK_Vault_Limits_Positive
-- (WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0, _model_fabric.sql:5585)
-- versus the runbook's deliberate zero limits. No existing row is modified.
--
-- NOT APPLIED by the authoring worker. Apply through the normal db/azure-sql
-- path (apply_sql.py) after review.

IF COL_LENGTH(N'fabric.Vaults', N'EnableInfinityFeatures') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'EnableInfinityFeatures'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_EnableInfinityFeatures] DEFAULT (CAST(0 AS bit)) FOR [EnableInfinityFeatures];
GO

IF COL_LENGTH(N'fabric.Vaults', N'EnableDrawdownManagement') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'EnableDrawdownManagement'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_EnableDrawdownManagement] DEFAULT (CAST(0 AS bit)) FOR [EnableDrawdownManagement];
GO

IF COL_LENGTH(N'fabric.Vaults', N'EnableImmediateSettlement') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'EnableImmediateSettlement'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_EnableImmediateSettlement] DEFAULT (CAST(0 AS bit)) FOR [EnableImmediateSettlement];
GO

IF COL_LENGTH(N'fabric.Vaults', N'Custodian') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'Custodian'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_Custodian] DEFAULT (N'') FOR [Custodian];
GO

IF COL_LENGTH(N'fabric.Vaults', N'SecondaryCustodians') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'SecondaryCustodians'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_SecondaryCustodians] DEFAULT (N'[]') FOR [SecondaryCustodians];
GO

IF COL_LENGTH(N'fabric.Vaults', N'JointOwners') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'JointOwners'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_JointOwners] DEFAULT (N'[]') FOR [JointOwners];
GO

IF COL_LENGTH(N'fabric.Vaults', N'OwnershipTier') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'OwnershipTier'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_OwnershipTier] DEFAULT (0) FOR [OwnershipTier];
GO

IF COL_LENGTH(N'fabric.Vaults', N'OwnershipEvidenceRef') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'OwnershipEvidenceRef'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_OwnershipEvidenceRef] DEFAULT (N'') FOR [OwnershipEvidenceRef];
GO

IF COL_LENGTH(N'fabric.Vaults', N'EncryptedOwnerId') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'EncryptedOwnerId'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_EncryptedOwnerId] DEFAULT (N'') FOR [EncryptedOwnerId];
GO

IF COL_LENGTH(N'fabric.Vaults', N'CallableInsuranceBondId') IS NOT NULL
   AND EXISTS (SELECT 1 FROM sys.columns c
               WHERE c.object_id = OBJECT_ID(N'fabric.Vaults')
                 AND c.name = N'CallableInsuranceBondId'
                 AND c.is_nullable = 0 AND c.default_object_id = 0)
    ALTER TABLE [fabric].[Vaults]
        ADD CONSTRAINT [DF_Vaults_CallableInsuranceBondId] DEFAULT (N'') FOR [CallableInsuranceBondId];
GO
