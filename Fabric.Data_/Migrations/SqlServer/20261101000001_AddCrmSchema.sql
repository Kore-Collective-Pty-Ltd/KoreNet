-- Migration: AddCrmSchema
-- Created: 2026-11-01
-- Description: Durable store for KoreCRM.Module. Replaces the in-process
--   ConcurrentDictionary state in KoreCRMService (contacts, interactions,
--   notes, relationships, beneficiary links, CRM audit trail).
-- Required by: EfKoreCRMService (IKoreCRMService implementation)

IF OBJECT_ID(N'dbo.CrmContacts', N'U') IS NULL
CREATE TABLE [dbo].[CrmContacts] (
    [ContactId] nvarchar(64) NOT NULL,
    [ContactType] nvarchar(32) NOT NULL DEFAULT 'INDIVIDUAL',
    [Status] nvarchar(32) NOT NULL DEFAULT 'ACTIVE',
    [FullName] nvarchar(500) NOT NULL,
    [OrganizationName] nvarchar(500) NOT NULL DEFAULT '',
    [Email] nvarchar(320) NOT NULL DEFAULT '',
    [Phone] nvarchar(64) NOT NULL DEFAULT '',
    [Mobile] nvarchar(64) NOT NULL DEFAULT '',
    [Country] nvarchar(8) NOT NULL DEFAULT 'ZA',
    [PrimaryBic] nvarchar(11) NOT NULL DEFAULT '',
    [PrimaryAccount] nvarchar(64) NOT NULL DEFAULT '',
    [PrimaryBankName] nvarchar(500) NOT NULL DEFAULT '',
    [PrimaryBranchCode] nvarchar(32) NOT NULL DEFAULT '',
    [PrimaryCurrency] nvarchar(3) NOT NULL DEFAULT 'ZAR',
    [KycStatus] nvarchar(32) NOT NULL DEFAULT 'NOT_STARTED',
    [KycVerifiedAtUtc] datetimeoffset(7),
    [RiskRating] nvarchar(32) NOT NULL DEFAULT 'UNRATED',
    [SanctionsStatus] nvarchar(32) NOT NULL DEFAULT 'CLEAR',
    [PepStatus] nvarchar(32) NOT NULL DEFAULT 'NOT_CHECKED',
    [Segment] nvarchar(64) NOT NULL DEFAULT '',
    [Tier] nvarchar(32) NOT NULL DEFAULT '',
    [Tags] nvarchar(max) NOT NULL DEFAULT '[]',
    [TenantId] nvarchar(64) NOT NULL DEFAULT '',
    [AssignedTo] nvarchar(256) NOT NULL DEFAULT '',
    [TotalPayments] integer NOT NULL DEFAULT 0,
    [TotalPaymentValueZar] decimal(38,18) NOT NULL DEFAULT 0,
    [TotalSettlements] integer NOT NULL DEFAULT 0,
    [InteractionCount] integer NOT NULL DEFAULT 0,
    [LastInteractionAtUtc] datetimeoffset(7),
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [UpdatedAtUtc] datetimeoffset(7),
    [CreatedBy] nvarchar(256) NOT NULL DEFAULT 'system',
    [LickSignature] nvarchar(128) NOT NULL DEFAULT '',
    CONSTRAINT [PK_CrmContacts] PRIMARY KEY ([ContactId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmContacts_Email' AND object_id = OBJECT_ID(N'dbo.CrmContacts'))
CREATE INDEX [IX_CrmContacts_Email] ON [dbo].[CrmContacts] ([Email]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmContacts_TenantId' AND object_id = OBJECT_ID(N'dbo.CrmContacts'))
CREATE INDEX [IX_CrmContacts_TenantId] ON [dbo].[CrmContacts] ([TenantId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmContacts_Status' AND object_id = OBJECT_ID(N'dbo.CrmContacts'))
CREATE INDEX [IX_CrmContacts_Status] ON [dbo].[CrmContacts] ([Status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmContacts_PrimaryBic' AND object_id = OBJECT_ID(N'dbo.CrmContacts'))
CREATE INDEX [IX_CrmContacts_PrimaryBic] ON [dbo].[CrmContacts] ([PrimaryBic]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmContacts_CreatedAtUtc' AND object_id = OBJECT_ID(N'dbo.CrmContacts'))
CREATE INDEX [IX_CrmContacts_CreatedAtUtc] ON [dbo].[CrmContacts] ([CreatedAtUtc]);

IF OBJECT_ID(N'dbo.CrmInteractions', N'U') IS NULL
CREATE TABLE [dbo].[CrmInteractions] (
    [InteractionId] nvarchar(64) NOT NULL,
    [ContactId] nvarchar(64) NOT NULL,
    [InteractionType] nvarchar(32) NOT NULL DEFAULT 'NOTE',
    [Subject] nvarchar(500) NOT NULL DEFAULT '',
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [Outcome] nvarchar(500) NOT NULL DEFAULT '',
    [PerformedBy] nvarchar(256) NOT NULL DEFAULT 'system',
    [ReferenceId] nvarchar(256) NOT NULL DEFAULT '',
    [ReferenceType] nvarchar(64) NOT NULL DEFAULT '',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_CrmInteractions] PRIMARY KEY ([InteractionId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmInteractions_ContactId' AND object_id = OBJECT_ID(N'dbo.CrmInteractions'))
CREATE INDEX [IX_CrmInteractions_ContactId] ON [dbo].[CrmInteractions] ([ContactId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmInteractions_ContactId_InteractionType' AND object_id = OBJECT_ID(N'dbo.CrmInteractions'))
CREATE INDEX [IX_CrmInteractions_ContactId_InteractionType] ON [dbo].[CrmInteractions] ([ContactId], [InteractionType]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmInteractions_CreatedAtUtc' AND object_id = OBJECT_ID(N'dbo.CrmInteractions'))
CREATE INDEX [IX_CrmInteractions_CreatedAtUtc] ON [dbo].[CrmInteractions] ([CreatedAtUtc]);

IF OBJECT_ID(N'dbo.CrmNotes', N'U') IS NULL
CREATE TABLE [dbo].[CrmNotes] (
    [NoteId] nvarchar(64) NOT NULL,
    [ContactId] nvarchar(64) NOT NULL,
    [Title] nvarchar(500) NOT NULL DEFAULT '',
    [Body] nvarchar(max) NOT NULL DEFAULT '',
    [Author] nvarchar(256) NOT NULL DEFAULT 'system',
    [Pinned] bit NOT NULL DEFAULT 0,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_CrmNotes] PRIMARY KEY ([NoteId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmNotes_ContactId' AND object_id = OBJECT_ID(N'dbo.CrmNotes'))
CREATE INDEX [IX_CrmNotes_ContactId] ON [dbo].[CrmNotes] ([ContactId]);

IF OBJECT_ID(N'dbo.CrmRelationships', N'U') IS NULL
CREATE TABLE [dbo].[CrmRelationships] (
    [RelationshipId] nvarchar(64) NOT NULL,
    [SourceContactId] nvarchar(64) NOT NULL,
    [TargetContactId] nvarchar(64) NOT NULL,
    [RelationshipType] nvarchar(64) NOT NULL DEFAULT 'PARTNER',
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [EffectiveFrom] nvarchar(64) NOT NULL DEFAULT '',
    [EffectiveTo] nvarchar(64) NOT NULL DEFAULT '',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_CrmRelationships] PRIMARY KEY ([RelationshipId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmRelationships_SourceContactId' AND object_id = OBJECT_ID(N'dbo.CrmRelationships'))
CREATE INDEX [IX_CrmRelationships_SourceContactId] ON [dbo].[CrmRelationships] ([SourceContactId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmRelationships_TargetContactId' AND object_id = OBJECT_ID(N'dbo.CrmRelationships'))
CREATE INDEX [IX_CrmRelationships_TargetContactId] ON [dbo].[CrmRelationships] ([TargetContactId]);

IF OBJECT_ID(N'dbo.CrmBeneficiaryLinks', N'U') IS NULL
CREATE TABLE [dbo].[CrmBeneficiaryLinks] (
    [LinkId] nvarchar(64) NOT NULL,
    [ContactId] nvarchar(64) NOT NULL,
    [BeneficiaryId] nvarchar(64) NOT NULL,
    [IsPrimary] bit NOT NULL DEFAULT 0,
    [LinkedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_CrmBeneficiaryLinks] PRIMARY KEY ([LinkId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_CrmBeneficiaryLinks_Contact_Beneficiary' AND object_id = OBJECT_ID(N'dbo.CrmBeneficiaryLinks'))
CREATE UNIQUE INDEX [UX_CrmBeneficiaryLinks_Contact_Beneficiary] ON [dbo].[CrmBeneficiaryLinks] ([ContactId], [BeneficiaryId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmBeneficiaryLinks_BeneficiaryId' AND object_id = OBJECT_ID(N'dbo.CrmBeneficiaryLinks'))
CREATE INDEX [IX_CrmBeneficiaryLinks_BeneficiaryId] ON [dbo].[CrmBeneficiaryLinks] ([BeneficiaryId]);

IF OBJECT_ID(N'dbo.CrmDlqEntries', N'U') IS NULL
CREATE TABLE [dbo].[CrmDlqEntries] (
    [DlqId] nvarchar(64) NOT NULL,
    [Source] nvarchar(128) NOT NULL,
    [EventType] nvarchar(128) NOT NULL DEFAULT '',
    [ErrorMessage] nvarchar(max) NOT NULL DEFAULT '',
    [PayloadJson] nvarchar(max) NOT NULL DEFAULT '',
    [ContactId] nvarchar(64) NOT NULL DEFAULT '',
    [RelatedEntityId] nvarchar(64) NOT NULL DEFAULT '',
    [Status] nvarchar(32) NOT NULL DEFAULT 'ACTIVE',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [ResolvedAtUtc] datetimeoffset(7),
    [ReplayNote] nvarchar(1024) NOT NULL DEFAULT '',
    CONSTRAINT [PK_CrmDlqEntries] PRIMARY KEY ([DlqId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmDlqEntries_ContactId' AND object_id = OBJECT_ID(N'dbo.CrmDlqEntries'))
CREATE INDEX [IX_CrmDlqEntries_ContactId] ON [dbo].[CrmDlqEntries] ([ContactId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmDlqEntries_Status' AND object_id = OBJECT_ID(N'dbo.CrmDlqEntries'))
CREATE INDEX [IX_CrmDlqEntries_Status] ON [dbo].[CrmDlqEntries] ([Status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmDlqEntries_CreatedAtUtc' AND object_id = OBJECT_ID(N'dbo.CrmDlqEntries'))
CREATE INDEX [IX_CrmDlqEntries_CreatedAtUtc] ON [dbo].[CrmDlqEntries] ([CreatedAtUtc]);

IF OBJECT_ID(N'dbo.CrmApprovals', N'U') IS NULL
CREATE TABLE [dbo].[CrmApprovals] (
    [ApprovalId] nvarchar(64) NOT NULL,
    [ContactId] nvarchar(64) NOT NULL,
    [ApprovalType] nvarchar(64) NOT NULL DEFAULT '',
    [Title] nvarchar(500) NOT NULL DEFAULT '',
    [Description] nvarchar(max) NOT NULL DEFAULT '',
    [Status] nvarchar(32) NOT NULL DEFAULT 'PENDING',
    [Amount] decimal(38,18) NOT NULL DEFAULT 0,
    [Currency] nvarchar(3) NOT NULL DEFAULT 'ZAR',
    [RequestedBy] nvarchar(256) NOT NULL DEFAULT 'system',
    [RequiredApprovals] integer NOT NULL DEFAULT 1,
    [Approvers] nvarchar(max) NOT NULL DEFAULT '[]',
    [EligibleApprovers] nvarchar(max) NOT NULL DEFAULT '[]',
    [RelatedEntityId] nvarchar(64) NOT NULL DEFAULT '',
    [RelatedEntityType] nvarchar(64) NOT NULL DEFAULT '',
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [ExpiresAt] nvarchar(64) NOT NULL DEFAULT '',
    [ResolvedAtUtc] datetimeoffset(7),
    [ResolutionNote] nvarchar(1024) NOT NULL DEFAULT '',
    CONSTRAINT [PK_CrmApprovals] PRIMARY KEY ([ApprovalId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmApprovals_ContactId' AND object_id = OBJECT_ID(N'dbo.CrmApprovals'))
CREATE INDEX [IX_CrmApprovals_ContactId] ON [dbo].[CrmApprovals] ([ContactId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmApprovals_Status' AND object_id = OBJECT_ID(N'dbo.CrmApprovals'))
CREATE INDEX [IX_CrmApprovals_Status] ON [dbo].[CrmApprovals] ([Status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmApprovals_CreatedAtUtc' AND object_id = OBJECT_ID(N'dbo.CrmApprovals'))
CREATE INDEX [IX_CrmApprovals_CreatedAtUtc] ON [dbo].[CrmApprovals] ([CreatedAtUtc]);

-- CRM audit trail (was an in-process List<AuditEntry>; now durable)
IF OBJECT_ID(N'dbo.CrmAuditEntries', N'U') IS NULL
CREATE TABLE [dbo].[CrmAuditEntries] (
    [AuditId] nvarchar(64) NOT NULL,
    [EntityType] nvarchar(64) NOT NULL,
    [EntityId] nvarchar(64) NOT NULL,
    [Action] nvarchar(64) NOT NULL,
    [Actor] nvarchar(256) NOT NULL DEFAULT 'system',
    [TenantId] nvarchar(64) NOT NULL DEFAULT '',
    [OccurredAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_CrmAuditEntries] PRIMARY KEY ([AuditId])
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmAuditEntries_Entity' AND object_id = OBJECT_ID(N'dbo.CrmAuditEntries'))
CREATE INDEX [IX_CrmAuditEntries_Entity] ON [dbo].[CrmAuditEntries] ([EntityType], [EntityId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_CrmAuditEntries_OccurredAtUtc' AND object_id = OBJECT_ID(N'dbo.CrmAuditEntries'))
CREATE INDEX [IX_CrmAuditEntries_OccurredAtUtc] ON [dbo].[CrmAuditEntries] ([OccurredAtUtc]);
