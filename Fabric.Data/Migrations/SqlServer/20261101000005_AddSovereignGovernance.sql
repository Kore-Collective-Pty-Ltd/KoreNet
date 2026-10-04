-- Migration: AddSovereignGovernance
-- Created: 2026-11-01
-- Description: Durable store for src/KoreNet.Sovereign governance engines â€”
--   constitutional articles, amendment proposals + votes, exemptions,
--   monetary guardrails, canon-block history, and genesis audit results.
--   Replaces the process-local ConcurrentDictionary/ConcurrentBag state in
--   ConstitutionalEngine, AmendmentEngine, SovereignExemptionEngine,
--   MonetaryGuardrailEngine and GenesisGlobalAuditEngine.
-- Required by: EfConstitutionalEngine, EfAmendmentEngine,
--   EfSovereignExemptionEngine, EfMonetaryGuardrailEngine,
--   EfSovereignAuditSink

-- DB sequence for article numbering (replaces Interlocked counter â€”
-- unique across replicas)
IF NOT EXISTS (SELECT 1 FROM sys.sequences WHERE name = N'SovereignArticleSeq' AND SCHEMA_NAME(schema_id) = N'dbo')
CREATE SEQUENCE [dbo].[SovereignArticleSeq] START WITH 1;

IF OBJECT_ID(N'dbo.SovereignArticles', N'U') IS NULL
CREATE TABLE [dbo].[SovereignArticles] (
    [ArticleId] nvarchar(64) NOT NULL,
    [ArticleType] nvarchar(64) NOT NULL,
    [Title] nvarchar(500) NOT NULL,
    [Content] nvarchar(max) NOT NULL,
    [Preamble] nvarchar(max) NOT NULL DEFAULT '',
    [Status] nvarchar(32) NOT NULL DEFAULT 'Draft',
    [Version] nvarchar(16) NOT NULL DEFAULT '7.7.7',
    [SequenceNumber] integer NOT NULL,
    [ParentArticleId] nvarchar(64) NOT NULL DEFAULT '',
    [CrossLinksJson] nvarchar(max) NOT NULL DEFAULT '[]',
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [RatifiedAtUtc] datetimeoffset(7) NOT NULL,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [LastModifiedAtUtc] datetimeoffset(7) NOT NULL,
    [RatifiedBy] nvarchar(256) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_SovereignArticles] PRIMARY KEY ([ArticleId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignArticles_ArticleType' AND object_id = OBJECT_ID(N'dbo.SovereignArticles'))
CREATE INDEX [IX_SovereignArticles_ArticleType] ON [dbo].[SovereignArticles] ([ArticleType]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignArticles_Status' AND object_id = OBJECT_ID(N'dbo.SovereignArticles'))
CREATE INDEX [IX_SovereignArticles_Status] ON [dbo].[SovereignArticles] ([Status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignArticles_SequenceNumber' AND object_id = OBJECT_ID(N'dbo.SovereignArticles'))
CREATE INDEX [IX_SovereignArticles_SequenceNumber] ON [dbo].[SovereignArticles] ([SequenceNumber]);

IF OBJECT_ID(N'dbo.SovereignAmendments', N'U') IS NULL
CREATE TABLE [dbo].[SovereignAmendments] (
    [ProposalId] nvarchar(64) NOT NULL,
    [TargetArticleId] nvarchar(64) NOT NULL,
    [ProposedChange] nvarchar(max) NOT NULL,
    [Rationale] nvarchar(max) NOT NULL DEFAULT '',
    [ProposedBy] nvarchar(256) NOT NULL DEFAULT '',
    [ProposedAtUtc] datetimeoffset(7) NOT NULL,
    [VotesFor] integer NOT NULL DEFAULT 0,
    [VotesAgainst] integer NOT NULL DEFAULT 0,
    [TotalEligibleVoters] integer NOT NULL,
    [SupermajorityThreshold] float NOT NULL DEFAULT 0.667,
    [Outcome] nvarchar(16) NOT NULL DEFAULT 'Pending',
    [ResolvedAtUtc] datetimeoffset(7),
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_SovereignAmendments] PRIMARY KEY ([ProposalId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignAmendments_TargetArticleId' AND object_id = OBJECT_ID(N'dbo.SovereignAmendments'))
CREATE INDEX [IX_SovereignAmendments_TargetArticleId] ON [dbo].[SovereignAmendments] ([TargetArticleId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignAmendments_Outcome' AND object_id = OBJECT_ID(N'dbo.SovereignAmendments'))
CREATE INDEX [IX_SovereignAmendments_Outcome] ON [dbo].[SovereignAmendments] ([Outcome]);

IF OBJECT_ID(N'dbo.SovereignAmendmentVotes', N'U') IS NULL
CREATE TABLE [dbo].[SovereignAmendmentVotes] (
    [ProposalId] nvarchar(64) NOT NULL,
    [VoterId] nvarchar(256) NOT NULL,
    [VoteFor] bit NOT NULL,
    [CastAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_SovereignAmendmentVotes] PRIMARY KEY ([ProposalId], [VoterId])
);

IF OBJECT_ID(N'dbo.SovereignExemptions', N'U') IS NULL
CREATE TABLE [dbo].[SovereignExemptions] (
    [ExemptionId] nvarchar(128) NOT NULL,
    [Category] nvarchar(64) NOT NULL,
    [EntityName] nvarchar(256) NOT NULL,
    [EntityIdentifier] nvarchar(256) NOT NULL DEFAULT '',
    [Jurisdiction] nvarchar(64) NOT NULL DEFAULT '',
    [ExemptionScope] nvarchar(max) NOT NULL DEFAULT '',
    [LegalBasis] nvarchar(max) NOT NULL DEFAULT '',
    [IsActive] bit NOT NULL DEFAULT 1,
    [GrantedAtUtc] datetimeoffset(7) NOT NULL,
    [ExpiresAtUtc] datetimeoffset(7),
    [GrantedBy] nvarchar(256) NOT NULL DEFAULT '',
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_SovereignExemptions] PRIMARY KEY ([ExemptionId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignExemptions_EntityIdentifier' AND object_id = OBJECT_ID(N'dbo.SovereignExemptions'))
CREATE INDEX [IX_SovereignExemptions_EntityIdentifier] ON [dbo].[SovereignExemptions] ([EntityIdentifier]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignExemptions_Category' AND object_id = OBJECT_ID(N'dbo.SovereignExemptions'))
CREATE INDEX [IX_SovereignExemptions_Category] ON [dbo].[SovereignExemptions] ([Category]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignExemptions_IsActive' AND object_id = OBJECT_ID(N'dbo.SovereignExemptions'))
CREATE INDEX [IX_SovereignExemptions_IsActive] ON [dbo].[SovereignExemptions] ([IsActive]);

IF OBJECT_ID(N'dbo.SovereignGuardrails', N'U') IS NULL
CREATE TABLE [dbo].[SovereignGuardrails] (
    [GuardrailId] nvarchar(64) NOT NULL,
    [GuardrailType] nvarchar(64) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [EnforcementRule] nvarchar(max) NOT NULL DEFAULT '',
    [ViolationConsequence] nvarchar(max) NOT NULL DEFAULT '',
    [IsEnforced] bit NOT NULL DEFAULT 1,
    [EffectiveFromUtc] datetimeoffset(7) NOT NULL,
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_SovereignGuardrails] PRIMARY KEY ([GuardrailId])
);

IF OBJECT_ID(N'dbo.SovereignCanonBlocks', N'U') IS NULL
CREATE TABLE [dbo].[SovereignCanonBlocks] (
    [BlockId] nvarchar(64) NOT NULL,
    [ViolationType] nvarchar(128) NOT NULL,
    [BlockedContent] nvarchar(max) NOT NULL,
    [DetectedBy] nvarchar(256) NOT NULL DEFAULT '',
    [BlockReason] nvarchar(max) NOT NULL DEFAULT '',
    [ViolatedGuardrail] nvarchar(64) NOT NULL DEFAULT '',
    [BlockedAtUtc] datetimeoffset(7) NOT NULL,
    [IsResolved] bit NOT NULL DEFAULT 0,
    [ResolutionNotes] nvarchar(max) NOT NULL DEFAULT '',
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [MetadataJson] nvarchar(max) NOT NULL DEFAULT '{}',
    CONSTRAINT [PK_SovereignCanonBlocks] PRIMARY KEY ([BlockId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignCanonBlocks_BlockedAtUtc' AND object_id = OBJECT_ID(N'dbo.SovereignCanonBlocks'))
CREATE INDEX [IX_SovereignCanonBlocks_BlockedAtUtc] ON [dbo].[SovereignCanonBlocks] ([BlockedAtUtc]);

IF OBJECT_ID(N'dbo.SovereignAuditResults', N'U') IS NULL
CREATE TABLE [dbo].[SovereignAuditResults] (
    [AuditId] nvarchar(64) NOT NULL,
    [AuditType] nvarchar(64) NOT NULL DEFAULT '',
    [OperationId] nvarchar(64) NOT NULL DEFAULT '',
    [Initiator] nvarchar(256) NOT NULL DEFAULT '',
    [Version] nvarchar(16) NOT NULL DEFAULT '',
    [StartTimeUtc] datetimeoffset(7) NOT NULL,
    [EndTimeUtc] datetimeoffset(7) NOT NULL,
    [OverallPass] bit NOT NULL,
    [AllDomainsPass] bit NOT NULL,
    [AllLickVariantsPass] bit NOT NULL,
    [AllCompliancePass] bit NOT NULL,
    [TotalDomainsAudited] integer NOT NULL DEFAULT 0,
    [TotalLickVariantsVerified] integer NOT NULL DEFAULT 0,
    [TotalComplianceChecks] integer NOT NULL DEFAULT 0,
    [ResultsJson] nvarchar(max) NOT NULL DEFAULT '{}',
    [GenesisAnchorHash] nvarchar(128) NOT NULL DEFAULT '',
    [QuantumSignature] nvarchar(256) NOT NULL DEFAULT '',
    CONSTRAINT [PK_SovereignAuditResults] PRIMARY KEY ([AuditId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SovereignAuditResults_StartTimeUtc' AND object_id = OBJECT_ID(N'dbo.SovereignAuditResults'))
CREATE INDEX [IX_SovereignAuditResults_StartTimeUtc] ON [dbo].[SovereignAuditResults] ([StartTimeUtc]);
