-- Migration: AddTreasuryGrantStores
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.TreasuryGrant â€” development
--   grants, milestones, disbursements, allocation budgets/lines,
--   cost-of-capital history and engine configuration. Replaces
--   process-local ConcurrentDictionary state in DevelopmentGrantEngine,
--   AllocationSegmentationEngine and CostOfCapitalEngine.
-- Required by: EfDevelopmentGrantEngine, EfAllocationSegmentationEngine,
--   EfCostOfCapitalEngine

IF OBJECT_ID(N'dbo.TreasuryGrants', N'U') IS NULL
CREATE TABLE [dbo].[TreasuryGrants] (
    [GrantId] nvarchar(64) NOT NULL,
    [GrantType] nvarchar(64) NOT NULL,
    [Title] nvarchar(500) NOT NULL,
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [ApplicantId] nvarchar(64) NOT NULL,
    [ApplicantName] nvarchar(256) NOT NULL DEFAULT '',
    [RequestedAmount] decimal(18,8) NOT NULL DEFAULT 0,
    [ApprovedAmount] decimal(18,8) NOT NULL DEFAULT 0,
    [Currency] nvarchar(8) NOT NULL DEFAULT 'USD',
    [Status] nvarchar(32) NOT NULL DEFAULT 'Draft',
    [Segment] nvarchar(64) NOT NULL DEFAULT '',
    [DisbursementSchedule] nvarchar(64) NOT NULL DEFAULT '',
    [EvaluationCriteria] nvarchar(max) NOT NULL DEFAULT '',
    [CostOfCapitalRate] float NOT NULL DEFAULT 0,
    [CostMethod] nvarchar(64) NOT NULL DEFAULT '',
    [ApplicationDateUtc] datetimeoffset(7) NOT NULL,
    [ApprovalDateUtc] datetimeoffset(7),
    [CompletionDateUtc] datetimeoffset(7),
    [ApprovedBy] nvarchar(128) NOT NULL DEFAULT '',
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TreasuryGrants] PRIMARY KEY ([GrantId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryGrants_Status' AND object_id = OBJECT_ID(N'dbo.TreasuryGrants'))
CREATE INDEX [IX_TreasuryGrants_Status] ON [dbo].[TreasuryGrants] ([Status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryGrants_Segment' AND object_id = OBJECT_ID(N'dbo.TreasuryGrants'))
CREATE INDEX [IX_TreasuryGrants_Segment] ON [dbo].[TreasuryGrants] ([Segment]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryGrants_ApplicantId' AND object_id = OBJECT_ID(N'dbo.TreasuryGrants'))
CREATE INDEX [IX_TreasuryGrants_ApplicantId] ON [dbo].[TreasuryGrants] ([ApplicantId]);

IF OBJECT_ID(N'dbo.TreasuryGrantMilestones', N'U') IS NULL
CREATE TABLE [dbo].[TreasuryGrantMilestones] (
    [MilestoneId] nvarchar(80) NOT NULL,
    [GrantId] nvarchar(64) NOT NULL,
    [Title] nvarchar(500) NOT NULL,
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [SequenceNumber] integer NOT NULL DEFAULT 0,
    [AllocatedAmount] decimal(18,8) NOT NULL DEFAULT 0,
    [CompletionPercentage] float NOT NULL DEFAULT 0,
    [IsCompleted] bit NOT NULL DEFAULT 0,
    [TargetDateUtc] datetimeoffset(7),
    [CompletedDateUtc] datetimeoffset(7),
    [DeliverablesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TreasuryGrantMilestones] PRIMARY KEY ([MilestoneId]),
    CONSTRAINT [FK_TreasuryGrantMilestones_Grant] FOREIGN KEY ([GrantId])
        REFERENCES [TreasuryGrants] ([GrantId]) ON DELETE CASCADE
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryGrantMilestones_GrantId' AND object_id = OBJECT_ID(N'dbo.TreasuryGrantMilestones'))
CREATE INDEX [IX_TreasuryGrantMilestones_GrantId] ON [dbo].[TreasuryGrantMilestones] ([GrantId]);

IF OBJECT_ID(N'dbo.TreasuryGrantDisbursements', N'U') IS NULL
CREATE TABLE [dbo].[TreasuryGrantDisbursements] (
    [DisbursementId] nvarchar(80) NOT NULL,
    [GrantId] nvarchar(64) NOT NULL,
    [MilestoneId] nvarchar(80) NOT NULL DEFAULT '',
    [Amount] decimal(18,8) NOT NULL DEFAULT 0,
    [Currency] nvarchar(8) NOT NULL DEFAULT 'USD',
    [DisbursedAtUtc] datetimeoffset(7) NOT NULL,
    [DisbursedTo] nvarchar(256) NOT NULL DEFAULT '',
    [TransactionReference] nvarchar(128) NOT NULL DEFAULT '',
    [ApprovedBy] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TreasuryGrantDisbursements] PRIMARY KEY ([DisbursementId]),
    CONSTRAINT [FK_TreasuryGrantDisbursements_Grant] FOREIGN KEY ([GrantId])
        REFERENCES [TreasuryGrants] ([GrantId]) ON DELETE CASCADE
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryGrantDisbursements_GrantId' AND object_id = OBJECT_ID(N'dbo.TreasuryGrantDisbursements'))
CREATE INDEX [IX_TreasuryGrantDisbursements_GrantId] ON [dbo].[TreasuryGrantDisbursements] ([GrantId]);

IF OBJECT_ID(N'dbo.TreasuryAllocationBudgets', N'U') IS NULL
CREATE TABLE [dbo].[TreasuryAllocationBudgets] (
    [BudgetId] nvarchar(64) NOT NULL,
    [FiscalPeriod] nvarchar(32) NOT NULL,
    [TotalBudget] decimal(18,8) NOT NULL DEFAULT 0,
    [Currency] nvarchar(8) NOT NULL DEFAULT 'USD',
    [TotalAllocated] decimal(18,8) NOT NULL DEFAULT 0,
    [TotalDisbursed] decimal(18,8) NOT NULL DEFAULT 0,
    [RemainingBudget] decimal(18,8) NOT NULL DEFAULT 0,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TreasuryAllocationBudgets] PRIMARY KEY ([BudgetId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryAllocationBudgets_FiscalPeriod' AND object_id = OBJECT_ID(N'dbo.TreasuryAllocationBudgets'))
CREATE INDEX [IX_TreasuryAllocationBudgets_FiscalPeriod] ON [dbo].[TreasuryAllocationBudgets] ([FiscalPeriod]);

IF OBJECT_ID(N'dbo.TreasuryAllocationLines', N'U') IS NULL
CREATE TABLE [dbo].[TreasuryAllocationLines] (
    [BudgetId] nvarchar(64) NOT NULL,
    [Segment] nvarchar(64) NOT NULL,
    [AllocationPercentage] float NOT NULL DEFAULT 0,
    [AllocatedAmount] decimal(18,8) NOT NULL DEFAULT 0,
    [DisbursedAmount] decimal(18,8) NOT NULL DEFAULT 0,
    [RemainingAmount] decimal(18,8) NOT NULL DEFAULT 0,
    [GrantCount] integer NOT NULL DEFAULT 0,
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TreasuryAllocationLines] PRIMARY KEY ([BudgetId], [Segment]),
    CONSTRAINT [FK_TreasuryAllocationLines_Budget] FOREIGN KEY ([BudgetId])
        REFERENCES [TreasuryAllocationBudgets] ([BudgetId]) ON DELETE CASCADE
);

IF OBJECT_ID(N'dbo.TreasuryCostOfCapitalCalculations', N'U') IS NULL
CREATE TABLE [dbo].[TreasuryCostOfCapitalCalculations] (
    [CalculationId] nvarchar(80) NOT NULL,
    [Method] nvarchar(64) NOT NULL,
    [RiskFreeRate] float NOT NULL DEFAULT 0,
    [CreditSpread] float NOT NULL DEFAULT 0,
    [EquityRiskPremium] float NOT NULL DEFAULT 0,
    [DebtWeight] float NOT NULL DEFAULT 0,
    [EquityWeight] float NOT NULL DEFAULT 0,
    [CostOfDebt] float NOT NULL DEFAULT 0,
    [CostOfEquity] float NOT NULL DEFAULT 0,
    [TaxRate] float NOT NULL DEFAULT 0,
    [SocialDiscountRate] float NOT NULL DEFAULT 0,
    [CalculatedRate] float NOT NULL DEFAULT 0,
    [RateDescription] nvarchar(max) NOT NULL DEFAULT '',
    [CalculatedAtUtc] datetimeoffset(7) NOT NULL,
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [InputParametersJson] nvarchar(max) NOT NULL DEFAULT '{}',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TreasuryCostOfCapitalCalculations] PRIMARY KEY ([CalculationId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryCostOfCapitalCalculations_Method' AND object_id = OBJECT_ID(N'dbo.TreasuryCostOfCapitalCalculations'))
CREATE INDEX [IX_TreasuryCostOfCapitalCalculations_Method] ON [dbo].[TreasuryCostOfCapitalCalculations] ([Method]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TreasuryCostOfCapitalCalculations_CalculatedAtUtc' AND object_id = OBJECT_ID(N'dbo.TreasuryCostOfCapitalCalculations'))
CREATE INDEX [IX_TreasuryCostOfCapitalCalculations_CalculatedAtUtc] ON [dbo].[TreasuryCostOfCapitalCalculations] ([CalculatedAtUtc]);

IF OBJECT_ID(N'dbo.TreasuryGrantEngineConfig', N'U') IS NULL
CREATE TABLE [dbo].[TreasuryGrantEngineConfig] (
    [ConfigKey] nvarchar(64) NOT NULL,
    [MaxGrantAmount] decimal(18,8) NOT NULL DEFAULT 10000000,
    [MinGrantAmount] decimal(18,8) NOT NULL DEFAULT 1000,
    [MaxMilestones] integer NOT NULL DEFAULT 20,
    [DefaultCostOfCapitalRate] float NOT NULL DEFAULT 0.08,
    [DefaultSupermajorityThreshold] float NOT NULL DEFAULT 0.667,
    [MaxDisbursementsPerGrant] integer NOT NULL DEFAULT 50,
    [GrantSequence] integer NOT NULL DEFAULT 0,
    [DefaultSegmentPercentagesJson] nvarchar(max) NOT NULL DEFAULT '{}',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    [UpdatedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_TreasuryGrantEngineConfig] PRIMARY KEY ([ConfigKey])
);
