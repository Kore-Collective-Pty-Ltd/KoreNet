-- Migration: AddTerritorialGovernance
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.Territorial â€” acquisition
--   pathways, conflict-of-law rules, treaty templates, and the 20-year
--   recognition escalation plan + milestones. Replaces process-local
--   ConcurrentDictionary/singleton state in TerritorialEngine,
--   TreatyTemplateEngine and RecognitionEscalationEngine.
-- Required by: EfTerritorialEngine, EfTreatyTemplateEngine,
--   EfRecognitionEscalationEngine

IF OBJECT_ID(N'dbo.TerritorialPathways', N'U') IS NULL
CREATE TABLE [dbo].[TerritorialPathways] (
    [PathwayId] nvarchar(64) NOT NULL,
    [PathwayType] nvarchar(64) NOT NULL,
    [Name] nvarchar(500) NOT NULL,
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [TargetJurisdiction] nvarchar(64) NOT NULL DEFAULT '',
    [LegalFramework] nvarchar(max) NOT NULL DEFAULT '',
    [PrerequisitesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [RegulatoryRequirementsJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [EstimatedTimeline] nvarchar(256) NOT NULL DEFAULT '',
    [RiskAssessment] nvarchar(max) NOT NULL DEFAULT '',
    [RequiresHostConsent] bit NOT NULL DEFAULT 1,
    [IsUnilateral] bit NOT NULL DEFAULT 0,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TerritorialPathways] PRIMARY KEY ([PathwayId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialPathways_PathwayType' AND object_id = OBJECT_ID(N'dbo.TerritorialPathways'))
CREATE INDEX [IX_TerritorialPathways_PathwayType] ON [dbo].[TerritorialPathways] ([PathwayType]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialPathways_TargetJurisdiction' AND object_id = OBJECT_ID(N'dbo.TerritorialPathways'))
CREATE INDEX [IX_TerritorialPathways_TargetJurisdiction] ON [dbo].[TerritorialPathways] ([TargetJurisdiction]);

IF OBJECT_ID(N'dbo.TerritorialConflictRules', N'U') IS NULL
CREATE TABLE [dbo].[TerritorialConflictRules] (
    [RuleId] nvarchar(128) NOT NULL,
    [PrimaryJurisdiction] nvarchar(64) NOT NULL,
    [SecondaryJurisdiction] nvarchar(64) NOT NULL,
    [ResolutionMethod] nvarchar(64) NOT NULL,
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [PriorityOrder] integer NOT NULL DEFAULT 0,
    [HostLawPrevails] bit NOT NULL DEFAULT 1,
    [ApplicableTreatyId] nvarchar(128) NOT NULL DEFAULT '',
    [EscalationPath] nvarchar(max) NOT NULL DEFAULT '',
    [EffectiveFromUtc] datetimeoffset(7) NOT NULL,
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TerritorialConflictRules] PRIMARY KEY ([RuleId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialConflictRules_Primary' AND object_id = OBJECT_ID(N'dbo.TerritorialConflictRules'))
CREATE INDEX [IX_TerritorialConflictRules_Primary] ON [dbo].[TerritorialConflictRules] ([PrimaryJurisdiction]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialConflictRules_Secondary' AND object_id = OBJECT_ID(N'dbo.TerritorialConflictRules'))
CREATE INDEX [IX_TerritorialConflictRules_Secondary] ON [dbo].[TerritorialConflictRules] ([SecondaryJurisdiction]);

IF OBJECT_ID(N'dbo.TerritorialTreatyTemplates', N'U') IS NULL
CREATE TABLE [dbo].[TerritorialTreatyTemplates] (
    [TemplateId] nvarchar(64) NOT NULL,
    [TreatyType] nvarchar(64) NOT NULL,
    [Title] nvarchar(500) NOT NULL,
    [Preamble] nvarchar(max) NOT NULL DEFAULT '',
    [ArticlesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [CounterpartyPlaceholder] nvarchar(256) NOT NULL DEFAULT '',
    [GoverningLaw] nvarchar(max) NOT NULL DEFAULT '',
    [DisputeResolution] nvarchar(max) NOT NULL DEFAULT '',
    [TerminationClause] nvarchar(max) NOT NULL DEFAULT '',
    [DurationYears] integer NOT NULL DEFAULT 0,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [Version] nvarchar(16) NOT NULL DEFAULT '7.7.7',
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TerritorialTreatyTemplates] PRIMARY KEY ([TemplateId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialTreatyTemplates_TreatyType' AND object_id = OBJECT_ID(N'dbo.TerritorialTreatyTemplates'))
CREATE INDEX [IX_TerritorialTreatyTemplates_TreatyType] ON [dbo].[TerritorialTreatyTemplates] ([TreatyType]);

IF OBJECT_ID(N'dbo.TerritorialRecognitionPlans', N'U') IS NULL
CREATE TABLE [dbo].[TerritorialRecognitionPlans] (
    [PlanId] nvarchar(64) NOT NULL,
    [PlanName] nvarchar(500) NOT NULL,
    [TotalDurationYears] integer NOT NULL DEFAULT 20,
    [BaselineDateUtc] datetimeoffset(7) NOT NULL,
    [GoverningPrinciplesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TerritorialRecognitionPlans] PRIMARY KEY ([PlanId])
);

IF OBJECT_ID(N'dbo.TerritorialRecognitionMilestones', N'U') IS NULL
CREATE TABLE [dbo].[TerritorialRecognitionMilestones] (
    [MilestoneId] nvarchar(64) NOT NULL,
    [PlanId] nvarchar(64) NOT NULL,
    [Phase] nvarchar(64) NOT NULL,
    [Title] nvarchar(500) NOT NULL,
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [ObjectivesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [DeliverablesJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [TargetYearOffset] integer NOT NULL DEFAULT 0,
    [DurationMonths] integer NOT NULL DEFAULT 0,
    [Status] nvarchar(32) NOT NULL DEFAULT 'NotInitiated',
    [CompletionPercentage] float NOT NULL DEFAULT 0,
    [TargetDateUtc] datetimeoffset(7),
    [CompletedDateUtc] datetimeoffset(7),
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_TerritorialRecognitionMilestones] PRIMARY KEY ([MilestoneId]),
    CONSTRAINT [FK_TerritorialRecognitionMilestones_Plan] FOREIGN KEY ([PlanId])
        REFERENCES [TerritorialRecognitionPlans] ([PlanId]) ON DELETE CASCADE
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialRecognitionMilestones_PlanId' AND object_id = OBJECT_ID(N'dbo.TerritorialRecognitionMilestones'))
CREATE INDEX [IX_TerritorialRecognitionMilestones_PlanId] ON [dbo].[TerritorialRecognitionMilestones] ([PlanId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialRecognitionMilestones_Phase' AND object_id = OBJECT_ID(N'dbo.TerritorialRecognitionMilestones'))
CREATE INDEX [IX_TerritorialRecognitionMilestones_Phase] ON [dbo].[TerritorialRecognitionMilestones] ([Phase]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_TerritorialRecognitionMilestones_Status' AND object_id = OBJECT_ID(N'dbo.TerritorialRecognitionMilestones'))
CREATE INDEX [IX_TerritorialRecognitionMilestones_Status] ON [dbo].[TerritorialRecognitionMilestones] ([Status]);
