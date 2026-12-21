-- Migration: AddFabricSchemaSovereignCore
-- Created: 2026-11-29
-- Description: KoreNet.Sovereign.Core consolidated schema (sovereign.*) -
--   generated from the EF Core SQL Server model (dotnet ef dbcontext script)
--   so column types, nullability, precision, defaults, keys and indexes match the
--   runtime mapping exactly (Sovereign* entities, FabricDbContext.Sovereign.cs / SovereignConfigurations.cs.)
--   Every statement is additive and idempotent: IF OBJECT_ID / IF NOT EXISTS
--   guards make re-application a no-op, and pre-existing tables left behind by the
--   module-private migrations are never touched. Splitter-safe for
--   Scripts/_apply_module_ddl_sqlserver.py: no interior line ends with a semicolon.

IF SCHEMA_ID(N'sovereign') IS NULL
EXEC(N'CREATE SCHEMA [sovereign]');


IF OBJECT_ID(N'sovereign.arbitration_courts', N'U') IS NULL
CREATE TABLE [sovereign].[arbitration_courts] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [ChiefArbitratorId] nvarchar(max) NOT NULL,
    [ChiefArbitratorName] nvarchar(max) NOT NULL,
    [ArbitrationRules] nvarchar(max) NOT NULL,
    [ArbitrationRulesHash] nvarchar(max) NOT NULL,
    [ArbitrationRulesVersion] int NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_arbitration_courts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.audit_authorities', N'U') IS NULL
CREATE TABLE [sovereign].[audit_authorities] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [ChiefAuditorId] nvarchar(max) NOT NULL,
    [ChiefAuditorName] nvarchar(max) NOT NULL,
    [HasUnrestrictedAccess] bit NOT NULL,
    [CannotBeOverridden] bit NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_audit_authorities] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.capital_rules', N'U') IS NULL
CREATE TABLE [sovereign].[capital_rules] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [RuleCode] nvarchar(64) NOT NULL,
    [RuleName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ApplicableTo] nvarchar(max) NOT NULL,
    [MinimumRatio] decimal(18,2) NOT NULL,
    [RatioType] nvarchar(max) NOT NULL,
    [BaselReference] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [SupersededDateUtc] datetime2 NULL,
    [RuleHash] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_capital_rules] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.central_banks', N'U') IS NULL
CREATE TABLE [sovereign].[central_banks] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [SupportedCurrencies] nvarchar(max) NOT NULL,
    [BaseInterestRate] decimal(18,2) NOT NULL,
    [ReserveRequirement] decimal(18,2) NOT NULL,
    [CapitalAdequacyMinimum] decimal(18,2) NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2 NOT NULL,
    [GovernorId] nvarchar(max) NOT NULL,
    [GovernorName] nvarchar(max) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_central_banks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.commonwealth_reserves', N'U') IS NULL
CREATE TABLE [sovereign].[commonwealth_reserves] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TotalReserveValue] decimal(18,2) NOT NULL,
    [ValuationCurrency] nvarchar(max) NOT NULL,
    [LastValuationUtc] datetime2 NOT NULL,
    [MinimumReserveRatio] decimal(18,2) NOT NULL,
    [CurrentReserveRatio] decimal(18,2) NOT NULL,
    [LiquidityBackstopLimit] decimal(18,2) NOT NULL,
    [IsActive] bit NOT NULL,
    [CustodianId] nvarchar(max) NOT NULL,
    [CustodianName] nvarchar(max) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_commonwealth_reserves] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.correspondent_relationships', N'U') IS NULL
CREATE TABLE [sovereign].[correspondent_relationships] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [RelationshipCode] nvarchar(64) NOT NULL,
    [PrincipalMemberId] uniqueidentifier NOT NULL,
    [CorrespondentMemberId] uniqueidentifier NOT NULL,
    [RelationshipType] nvarchar(max) NOT NULL,
    [ServicesProvided] nvarchar(max) NOT NULL,
    [CurrenciesSupported] nvarchar(max) NOT NULL,
    [NostroAccountNumber] nvarchar(max) NULL,
    [VostroAccountNumber] nvarchar(max) NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [TerminatedAtUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [RelationshipHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_correspondent_relationships] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.custodial_trusts', N'U') IS NULL
CREATE TABLE [sovereign].[custodial_trusts] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TrusteeId] nvarchar(max) NOT NULL,
    [TrusteeName] nvarchar(max) NOT NULL,
    [TrustDeed] nvarchar(max) NOT NULL,
    [TrustDeedHash] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_custodial_trusts] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.oversight_appointments', N'U') IS NULL
CREATE TABLE [sovereign].[oversight_appointments] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [ProposalId] uniqueidentifier NOT NULL,
    [Position] nvarchar(256) NOT NULL,
    [Authority] nvarchar(max) NOT NULL,
    [AppointeeId] nvarchar(max) NOT NULL,
    [AppointeeName] nvarchar(max) NOT NULL,
    [AppointedAtUtc] datetime2 NOT NULL,
    [TermStartUtc] datetime2 NOT NULL,
    [TermEndUtc] datetime2 NOT NULL,
    [IsActive] bit NOT NULL,
    [RemovedAtUtc] datetime2 NULL,
    [RemovalReason] nvarchar(max) NULL,
    [AppointmentHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_oversight_appointments] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.payout_automation_rules', N'U') IS NULL
CREATE TABLE [sovereign].[payout_automation_rules] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [RuleCode] nvarchar(64) NOT NULL,
    [RuleName] nvarchar(max) NOT NULL,
    [CoverageType] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AutoApprovalThreshold] decimal(18,2) NULL,
    [Currency] nvarchar(max) NULL,
    [MaxProcessingDays] int NULL,
    [RequiresDualApproval] bit NOT NULL,
    [TriggerConditions] nvarchar(max) NOT NULL,
    [PayoutCalculation] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [RuleHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_payout_automation_rules] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.peoples_bank_networks', N'U') IS NULL
CREATE TABLE [sovereign].[peoples_bank_networks] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [NetworkCharter] nvarchar(max) NOT NULL,
    [NetworkCharterHash] nvarchar(max) NOT NULL,
    [CharterVersion] int NOT NULL,
    [TotalNetworkAssets] decimal(18,2) NOT NULL,
    [TotalNetworkDeposits] decimal(18,2) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [NetworkDirectorId] nvarchar(max) NOT NULL,
    [NetworkDirectorName] nvarchar(max) NOT NULL,
    [EstablishedAtUtc] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_peoples_bank_networks] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.sovereign_daos', N'U') IS NULL
CREATE TABLE [sovereign].[sovereign_daos] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [ConstitutionHash] nvarchar(128) NOT NULL,
    [ConstitutionVersion] int NOT NULL,
    [FoundedAtUtc] datetime2 NOT NULL,
    [IsActive] bit NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    [ModifiedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_sovereign_daos] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.sovereign_treasuries', N'U') IS NULL
CREATE TABLE [sovereign].[sovereign_treasuries] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TotalBudget] decimal(18,2) NOT NULL,
    [AllocatedBudget] decimal(18,2) NOT NULL,
    [AvailableBudget] decimal(18,2) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [TreasuryCeiling] decimal(18,2) NOT NULL,
    [CurrentDebt] decimal(18,2) NOT NULL,
    [DebtCeiling] decimal(18,2) NOT NULL,
    [IsActive] bit NOT NULL,
    [TreasurerSecretaryId] nvarchar(max) NOT NULL,
    [TreasurerSecretaryName] nvarchar(max) NOT NULL,
    [FiscalYearStart] datetime2 NOT NULL,
    [FiscalYearEnd] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_sovereign_treasuries] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.standards_authorities', N'U') IS NULL
CREATE TABLE [sovereign].[standards_authorities] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [DirectorId] nvarchar(max) NOT NULL,
    [DirectorName] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [EstablishedAtUtc] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_standards_authorities] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.systemic_insurance_funds', N'U') IS NULL
CREATE TABLE [sovereign].[systemic_insurance_funds] (
    [Id] uniqueidentifier NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Code] nvarchar(16) NOT NULL,
    [LegalEntityId] nvarchar(max) NOT NULL,
    [TotalFundValue] decimal(18,2) NOT NULL,
    [AvailableFundValue] decimal(18,2) NOT NULL,
    [CommittedFundValue] decimal(18,2) NOT NULL,
    [PaidOutValue] decimal(18,2) NOT NULL,
    [BaseCurrency] nvarchar(max) NOT NULL,
    [TargetFundRatio] decimal(18,2) NOT NULL,
    [CurrentFundRatio] decimal(18,2) NOT NULL,
    [MinimumFundRatio] decimal(18,2) NOT NULL,
    [IsActive] bit NOT NULL,
    [DirectorId] nvarchar(max) NOT NULL,
    [DirectorName] nvarchar(max) NOT NULL,
    [EstablishedAtUtc] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_systemic_insurance_funds] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.waterfall_executions', N'U') IS NULL
CREATE TABLE [sovereign].[waterfall_executions] (
    [Id] uniqueidentifier NOT NULL,
    [WaterfallId] uniqueidentifier NOT NULL,
    [ClaimId] uniqueidentifier NULL,
    [ResolutionActionId] uniqueidentifier NULL,
    [ExecutionNumber] nvarchar(64) NOT NULL,
    [TriggerEvent] nvarchar(450) NOT NULL,
    [TriggerEntityId] nvarchar(450) NOT NULL,
    [TriggerEntityName] nvarchar(max) NOT NULL,
    [TotalLoss] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [TotalAbsorbed] decimal(18,2) NOT NULL,
    [Shortfall] decimal(18,2) NULL,
    [InitiatedAtUtc] datetime2 NOT NULL,
    [CompletedAtUtc] datetime2 NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [ExecutionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_waterfall_executions] PRIMARY KEY ([Id])
);

IF OBJECT_ID(N'sovereign.arbitration_rulings', N'U') IS NULL
CREATE TABLE [sovereign].[arbitration_rulings] (
    [Id] uniqueidentifier NOT NULL,
    [ArbitrationCourtId] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [RulingNumber] nvarchar(64) NOT NULL,
    [RulingType] nvarchar(max) NOT NULL,
    [IsFinal] bit NOT NULL,
    [IsBinding] bit NOT NULL,
    [Summary] nvarchar(max) NOT NULL,
    [FactualFindings] nvarchar(max) NOT NULL,
    [LegalAnalysis] nvarchar(max) NOT NULL,
    [Decision] nvarchar(max) NOT NULL,
    [Reasoning] nvarchar(max) NOT NULL,
    [DispositionForClaimant] nvarchar(max) NOT NULL,
    [DispositionForRespondent] nvarchar(max) NOT NULL,
    [AwardedAmount] decimal(18,2) NULL,
    [AwardedCurrency] nvarchar(max) NULL,
    [CostsAllocation] nvarchar(max) NULL,
    [IssuedAtUtc] datetime2 NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [AppealDeadlineUtc] datetime2 NULL,
    [ArbitratorIds] nvarchar(max) NOT NULL,
    [PresidingArbitratorId] uniqueidentifier NOT NULL,
    [IsAppealed] bit NOT NULL,
    [AppealDisputeId] uniqueidentifier NULL,
    [RulingHash] nvarchar(128) NOT NULL,
    [ArbitratorSignatures] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_arbitration_rulings] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_arbitration_rulings_arbitration_courts_ArbitrationCourtId] FOREIGN KEY ([ArbitrationCourtId]) REFERENCES [sovereign].[arbitration_courts] ([Id])
);

IF OBJECT_ID(N'sovereign.arbitrators', N'U') IS NULL
CREATE TABLE [sovereign].[arbitrators] (
    [Id] uniqueidentifier NOT NULL,
    [ArbitrationCourtId] uniqueidentifier NOT NULL,
    [ArbitratorNumber] nvarchar(64) NOT NULL,
    [PersonId] nvarchar(max) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Qualifications] nvarchar(max) NOT NULL,
    [Specializations] nvarchar(max) NOT NULL,
    [Languages] nvarchar(max) NOT NULL,
    [YearsExperience] int NOT NULL,
    [Biography] nvarchar(max) NOT NULL,
    [AppointedAtUtc] datetime2 NOT NULL,
    [TermEndUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [IsChiefArbitrator] bit NOT NULL,
    [DisputesAssigned] nvarchar(max) NOT NULL,
    [ArbitratorHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_arbitrators] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_arbitrators_arbitration_courts_ArbitrationCourtId] FOREIGN KEY ([ArbitrationCourtId]) REFERENCES [sovereign].[arbitration_courts] ([Id])
);

IF OBJECT_ID(N'sovereign.disputes', N'U') IS NULL
CREATE TABLE [sovereign].[disputes] (
    [Id] uniqueidentifier NOT NULL,
    [ArbitrationCourtId] uniqueidentifier NOT NULL,
    [CaseNumber] nvarchar(64) NOT NULL,
    [Type] int NOT NULL,
    [Status] int NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ClaimSummary] nvarchar(max) NOT NULL,
    [ClaimantId] nvarchar(450) NOT NULL,
    [ClaimantName] nvarchar(max) NOT NULL,
    [ClaimantType] nvarchar(max) NOT NULL,
    [ClaimantCounselId] nvarchar(max) NULL,
    [ClaimantCounselName] nvarchar(max) NULL,
    [RespondentId] nvarchar(450) NOT NULL,
    [RespondentName] nvarchar(max) NOT NULL,
    [RespondentType] nvarchar(max) NOT NULL,
    [RespondentCounselId] nvarchar(max) NULL,
    [RespondentCounselName] nvarchar(max) NULL,
    [ClaimedAmount] decimal(18,2) NULL,
    [ClaimedCurrency] nvarchar(max) NULL,
    [FiledAtUtc] datetime2 NOT NULL,
    [AcknowledgedAtUtc] datetime2 NULL,
    [ResponseDeadlineUtc] datetime2 NULL,
    [ResponseReceivedAtUtc] datetime2 NULL,
    [AssignedArbitratorIds] nvarchar(max) NOT NULL,
    [PresidingArbitratorId] uniqueidentifier NULL,
    [RulingId] uniqueidentifier NULL,
    [SettledAtUtc] datetime2 NULL,
    [SettlementTerms] nvarchar(max) NULL,
    [DismissedAtUtc] datetime2 NULL,
    [DismissalReason] nvarchar(max) NULL,
    [DisputeHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_disputes] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_disputes_arbitration_courts_ArbitrationCourtId] FOREIGN KEY ([ArbitrationCourtId]) REFERENCES [sovereign].[arbitration_courts] ([Id])
);

IF OBJECT_ID(N'sovereign.audit_engagements', N'U') IS NULL
CREATE TABLE [sovereign].[audit_engagements] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [EngagementNumber] nvarchar(64) NOT NULL,
    [AuditType] int NOT NULL,
    [EngagementTitle] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AuditeeId] nvarchar(450) NOT NULL,
    [AuditeeName] nvarchar(max) NOT NULL,
    [AuditeeType] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Objectives] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [PlanningStartUtc] datetime2 NOT NULL,
    [FieldworkStartUtc] datetime2 NOT NULL,
    [FieldworkEndUtc] datetime2 NOT NULL,
    [ReportingDeadlineUtc] datetime2 NOT NULL,
    [LeadAuditorId] nvarchar(max) NOT NULL,
    [LeadAuditorName] nvarchar(max) NOT NULL,
    [ReportId] uniqueidentifier NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2 NULL,
    [EngagementHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_audit_engagements] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_audit_engagements_audit_authorities_AuditAuthorityId] FOREIGN KEY ([AuditAuthorityId]) REFERENCES [sovereign].[audit_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.audit_reports', N'U') IS NULL
CREATE TABLE [sovereign].[audit_reports] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [ReportNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Classification] int NOT NULL,
    [ExecutiveSummary] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Conclusions] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [Opinion] nvarchar(max) NOT NULL,
    [OpinionType] nvarchar(max) NOT NULL,
    [ReportDateUtc] datetime2 NOT NULL,
    [PeriodStartUtc] datetime2 NOT NULL,
    [PeriodEndUtc] datetime2 NOT NULL,
    [SignedById] nvarchar(max) NOT NULL,
    [SignedByName] nvarchar(max) NOT NULL,
    [SignedAtUtc] datetime2 NOT NULL,
    [IsPublished] bit NOT NULL,
    [PublishedAtUtc] datetime2 NULL,
    [PublicRepositoryReference] nvarchar(max) NULL,
    [ReportHash] nvarchar(128) NOT NULL,
    [SignatureHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_audit_reports] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_audit_reports_audit_authorities_AuditAuthorityId] FOREIGN KEY ([AuditAuthorityId]) REFERENCES [sovereign].[audit_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.forensic_investigations', N'U') IS NULL
CREATE TABLE [sovereign].[forensic_investigations] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [InvestigationNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Allegations] nvarchar(max) NOT NULL,
    [SubjectId] nvarchar(450) NOT NULL,
    [SubjectName] nvarchar(max) NOT NULL,
    [SubjectType] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2 NOT NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [InitiationReason] nvarchar(max) NOT NULL,
    [LeadInvestigatorId] nvarchar(max) NOT NULL,
    [LeadInvestigatorName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NULL,
    [Conclusions] nvarchar(max) NULL,
    [Recommendations] nvarchar(max) NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2 NULL,
    [ReferredToLaw] bit NOT NULL,
    [LawEnforcementReference] nvarchar(max) NULL,
    [ReferredAtUtc] datetime2 NULL,
    [InvestigationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_forensic_investigations] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_forensic_investigations_audit_authorities_AuditAuthorityId] FOREIGN KEY ([AuditAuthorityId]) REFERENCES [sovereign].[audit_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.governance_audits', N'U') IS NULL
CREATE TABLE [sovereign].[governance_audits] (
    [Id] uniqueidentifier NOT NULL,
    [AuditAuthorityId] uniqueidentifier NOT NULL,
    [AuditNumber] nvarchar(64) NOT NULL,
    [InstitutionId] nvarchar(max) NOT NULL,
    [InstitutionName] nvarchar(max) NOT NULL,
    [InstitutionType] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Objectives] nvarchar(max) NOT NULL,
    [AuditPeriodStart] datetime2 NOT NULL,
    [AuditPeriodEnd] datetime2 NOT NULL,
    [OverallAssessment] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2 NULL,
    [ReportId] uniqueidentifier NULL,
    [AuditHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_governance_audits] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_governance_audits_audit_authorities_AuditAuthorityId] FOREIGN KEY ([AuditAuthorityId]) REFERENCES [sovereign].[audit_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.licenses', N'U') IS NULL
CREATE TABLE [sovereign].[licenses] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseNumber] nvarchar(64) NOT NULL,
    [Type] int NOT NULL,
    [Status] int NOT NULL,
    [LicenseeId] nvarchar(450) NOT NULL,
    [LicenseeName] nvarchar(max) NOT NULL,
    [LicenseeLegalEntityId] nvarchar(max) NOT NULL,
    [LicenseeJurisdiction] nvarchar(max) NOT NULL,
    [AuthorizedActivities] nvarchar(max) NOT NULL,
    [Restrictions] nvarchar(max) NOT NULL,
    [MinimumCapital] decimal(18,2) NULL,
    [MaximumExposure] decimal(18,2) NULL,
    [ApplicationDateUtc] datetime2 NOT NULL,
    [GrantedDateUtc] datetime2 NULL,
    [EffectiveDateUtc] datetime2 NULL,
    [ExpiryDateUtc] datetime2 NULL,
    [SuspendedDateUtc] datetime2 NULL,
    [RevokedDateUtc] datetime2 NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [RevocationReason] nvarchar(max) NULL,
    [LicenseHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_licenses] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_licenses_central_banks_CentralBankId] FOREIGN KEY ([CentralBankId]) REFERENCES [sovereign].[central_banks] ([Id])
);

IF OBJECT_ID(N'sovereign.lolr_facilities', N'U') IS NULL
CREATE TABLE [sovereign].[lolr_facilities] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [FacilityNumber] nvarchar(64) NOT NULL,
    [BorrowerId] nvarchar(max) NOT NULL,
    [BorrowerName] nvarchar(max) NOT NULL,
    [FacilityAmount] decimal(18,2) NOT NULL,
    [DrawnAmount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [InterestRate] decimal(18,2) NOT NULL,
    [PenaltyRate] decimal(18,2) NOT NULL,
    [CollateralDescription] nvarchar(max) NOT NULL,
    [CollateralValue] decimal(18,2) NOT NULL,
    [HaircutPercentage] decimal(18,2) NOT NULL,
    [GrantedAtUtc] datetime2 NOT NULL,
    [MaturityDateUtc] datetime2 NOT NULL,
    [RepaidAtUtc] datetime2 NULL,
    [IsEmergency] bit NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [FacilityHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_lolr_facilities] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_lolr_facilities_central_banks_CentralBankId] FOREIGN KEY ([CentralBankId]) REFERENCES [sovereign].[central_banks] ([Id])
);

IF OBJECT_ID(N'sovereign.monetary_policy_decisions', N'U') IS NULL
CREATE TABLE [sovereign].[monetary_policy_decisions] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [DecisionNumber] nvarchar(64) NOT NULL,
    [PolicyType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Rationale] nvarchar(max) NOT NULL,
    [PreviousRate] decimal(18,2) NULL,
    [NewRate] decimal(18,2) NULL,
    [RateType] nvarchar(max) NULL,
    [DecisionDateUtc] datetime2 NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [VotingMembers] nvarchar(max) NOT NULL,
    [VotesInFavor] int NOT NULL,
    [VotesAgainst] int NOT NULL,
    [Abstentions] int NOT NULL,
    [DecisionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_monetary_policy_decisions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_monetary_policy_decisions_central_banks_CentralBankId] FOREIGN KEY ([CentralBankId]) REFERENCES [sovereign].[central_banks] ([Id])
);

IF OBJECT_ID(N'sovereign.resolution_actions', N'U') IS NULL
CREATE TABLE [sovereign].[resolution_actions] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [ActionNumber] nvarchar(64) NOT NULL,
    [ActionType] int NOT NULL,
    [TargetEntityId] nvarchar(450) NOT NULL,
    [TargetEntityName] nvarchar(max) NOT NULL,
    [TriggerEvent] nvarchar(max) NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [ResolutionPlan] nvarchar(max) NOT NULL,
    [EstimatedLoss] decimal(18,2) NULL,
    [RecoveryEstimate] decimal(18,2) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2 NOT NULL,
    [CompletedAtUtc] datetime2 NULL,
    [ResolutionAuthorityId] nvarchar(max) NOT NULL,
    [ResolutionAuthorityName] nvarchar(max) NOT NULL,
    [ActionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_resolution_actions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_resolution_actions_central_banks_CentralBankId] FOREIGN KEY ([CentralBankId]) REFERENCES [sovereign].[central_banks] ([Id])
);

IF OBJECT_ID(N'sovereign.supervisory_actions', N'U') IS NULL
CREATE TABLE [sovereign].[supervisory_actions] (
    [Id] uniqueidentifier NOT NULL,
    [CentralBankId] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NULL,
    [ActionNumber] nvarchar(64) NOT NULL,
    [ActionType] int NOT NULL,
    [TargetEntityId] nvarchar(450) NOT NULL,
    [TargetEntityName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [RequiredActions] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2 NOT NULL,
    [DeadlineUtc] datetime2 NULL,
    [CompletedAtUtc] datetime2 NULL,
    [SupervisorId] nvarchar(max) NOT NULL,
    [SupervisorName] nvarchar(max) NOT NULL,
    [IsCompliant] bit NOT NULL,
    [ComplianceEvidence] nvarchar(max) NULL,
    [ActionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_supervisory_actions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_supervisory_actions_central_banks_CentralBankId] FOREIGN KEY ([CentralBankId]) REFERENCES [sovereign].[central_banks] ([Id])
);

IF OBJECT_ID(N'sovereign.liquidity_backstop_drawdowns', N'U') IS NULL
CREATE TABLE [sovereign].[liquidity_backstop_drawdowns] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [DrawdownNumber] nvarchar(64) NOT NULL,
    [RequestorId] nvarchar(max) NOT NULL,
    [RequestorName] nvarchar(max) NOT NULL,
    [RequestedAmount] decimal(18,2) NOT NULL,
    [ApprovedAmount] decimal(18,2) NOT NULL,
    [DisbursedAmount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [RequestedAtUtc] datetime2 NOT NULL,
    [ApprovedAtUtc] datetime2 NULL,
    [DisbursedAtUtc] datetime2 NULL,
    [RepaidAtUtc] datetime2 NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [RejectionReason] nvarchar(max) NULL,
    [RepaidAmount] decimal(18,2) NULL,
    [InterestPaid] decimal(18,2) NULL,
    [IsEmergency] bit NOT NULL,
    [RequiresDaoApproval] bit NOT NULL,
    [DaoProposalId] uniqueidentifier NULL,
    [DrawdownHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_liquidity_backstop_drawdowns] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_liquidity_backstop_drawdowns_commonwealth_reserves_ReserveId] FOREIGN KEY ([ReserveId]) REFERENCES [sovereign].[commonwealth_reserves] ([Id])
);

IF OBJECT_ID(N'sovereign.proof_of_reserves', N'U') IS NULL
CREATE TABLE [sovereign].[proof_of_reserves] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [AttestationNumber] nvarchar(64) NOT NULL,
    [Status] int NOT NULL,
    [TotalAssetsValue] decimal(18,2) NOT NULL,
    [TotalLiabilitiesValue] decimal(18,2) NOT NULL,
    [NetReserveValue] decimal(18,2) NOT NULL,
    [ValuationCurrency] nvarchar(max) NOT NULL,
    [AttestationDateUtc] datetime2 NOT NULL,
    [CutoffDateUtc] datetime2 NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [AuditorLicense] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Discrepancies] nvarchar(max) NULL,
    [MerkleRoot] nvarchar(128) NOT NULL,
    [AttestationHash] nvarchar(128) NOT NULL,
    [AuditorSignature] nvarchar(max) NOT NULL,
    [IsPublished] bit NOT NULL,
    [PublishedAtUtc] datetime2 NULL,
    [PublicRepositoryReference] nvarchar(max) NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_proof_of_reserves] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_proof_of_reserves_commonwealth_reserves_ReserveId] FOREIGN KEY ([ReserveId]) REFERENCES [sovereign].[commonwealth_reserves] ([Id])
);

IF OBJECT_ID(N'sovereign.reserve_assets', N'U') IS NULL
CREATE TABLE [sovereign].[reserve_assets] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [AssetCode] nvarchar(64) NOT NULL,
    [AssetName] nvarchar(max) NOT NULL,
    [AssetType] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Quantity] decimal(18,2) NOT NULL,
    [Unit] nvarchar(max) NOT NULL,
    [UnitValue] decimal(18,2) NOT NULL,
    [TotalValue] decimal(18,2) NOT NULL,
    [ValuationCurrency] nvarchar(450) NOT NULL,
    [Isin] nvarchar(max) NULL,
    [Cusip] nvarchar(max) NULL,
    [BlockchainAddress] nvarchar(max) NULL,
    [BlockchainNetwork] nvarchar(max) NULL,
    [CustodianId] nvarchar(max) NOT NULL,
    [CustodianName] nvarchar(max) NOT NULL,
    [CustodianAccountReference] nvarchar(max) NOT NULL,
    [Location] nvarchar(max) NOT NULL,
    [Jurisdiction] nvarchar(max) NOT NULL,
    [AcquiredAtUtc] datetime2 NOT NULL,
    [AcquisitionCost] decimal(18,2) NOT NULL,
    [AcquisitionCurrency] nvarchar(max) NOT NULL,
    [LastValuationUtc] datetime2 NOT NULL,
    [ValuationSource] nvarchar(max) NOT NULL,
    [IsEncumbered] bit NOT NULL,
    [EncumbranceDetails] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [DisposedAtUtc] datetime2 NULL,
    [DisposalReason] nvarchar(max) NULL,
    [AssetHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_reserve_assets] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_reserve_assets_commonwealth_reserves_ReserveId] FOREIGN KEY ([ReserveId]) REFERENCES [sovereign].[commonwealth_reserves] ([Id])
);

IF OBJECT_ID(N'sovereign.reserve_rebalancings', N'U') IS NULL
CREATE TABLE [sovereign].[reserve_rebalancings] (
    [Id] uniqueidentifier NOT NULL,
    [ReserveId] uniqueidentifier NOT NULL,
    [RebalancingNumber] nvarchar(64) NOT NULL,
    [Reason] nvarchar(max) NOT NULL,
    [Strategy] nvarchar(max) NOT NULL,
    [PlannedDateUtc] datetime2 NOT NULL,
    [ExecutedAtUtc] datetime2 NULL,
    [TotalValueBefore] decimal(18,2) NOT NULL,
    [TotalValueAfter] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [ExecutedBy] nvarchar(max) NOT NULL,
    [RebalancingHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_reserve_rebalancings] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_reserve_rebalancings_commonwealth_reserves_ReserveId] FOREIGN KEY ([ReserveId]) REFERENCES [sovereign].[commonwealth_reserves] ([Id])
);

IF OBJECT_ID(N'sovereign.beneficial_ownerships', N'U') IS NULL
CREATE TABLE [sovereign].[beneficial_ownerships] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NULL,
    [OwnershipNumber] nvarchar(64) NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [LegalOwnerId] nvarchar(450) NOT NULL,
    [LegalOwnerName] nvarchar(max) NOT NULL,
    [BeneficialOwnerId] nvarchar(450) NOT NULL,
    [BeneficialOwnerName] nvarchar(max) NOT NULL,
    [BeneficialOwnerType] nvarchar(max) NOT NULL,
    [BeneficialOwnerJurisdiction] nvarchar(max) NOT NULL,
    [OwnershipPercentage] decimal(18,2) NOT NULL,
    [OwnershipBasis] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [TerminationDateUtc] datetime2 NULL,
    [IsUltimate] bit NOT NULL,
    [ParentOwnershipId] uniqueidentifier NULL,
    [KycReference] nvarchar(max) NULL,
    [KycVerifiedAtUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [OwnershipHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_beneficial_ownerships] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_beneficial_ownerships_custodial_trusts_CustodialTrustId] FOREIGN KEY ([CustodialTrustId]) REFERENCES [sovereign].[custodial_trusts] ([Id])
);

IF OBJECT_ID(N'sovereign.rehypothecation_controls', N'U') IS NULL
CREATE TABLE [sovereign].[rehypothecation_controls] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NULL,
    [ControlNumber] nvarchar(64) NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [OwnerId] nvarchar(max) NOT NULL,
    [OwnerName] nvarchar(max) NOT NULL,
    [Status] int NOT NULL,
    [RehypothecationAllowed] bit NOT NULL,
    [RehypothecationLimit] decimal(18,2) NULL,
    [RehypothecationCurrency] nvarchar(max) NULL,
    [CurrentRehypothecatedAmount] decimal(18,2) NULL,
    [ConsentReference] nvarchar(max) NULL,
    [ConsentDateUtc] datetime2 NULL,
    [ConsentedBy] nvarchar(max) NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [ExpiryDateUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [ControlHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_rehypothecation_controls] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_rehypothecation_controls_custodial_trusts_CustodialTrustId] FOREIGN KEY ([CustodialTrustId]) REFERENCES [sovereign].[custodial_trusts] ([Id])
);

IF OBJECT_ID(N'sovereign.title_registrations', N'U') IS NULL
CREATE TABLE [sovereign].[title_registrations] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [TitleNumber] nvarchar(64) NOT NULL,
    [TitleType] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [AssetType] nvarchar(max) NOT NULL,
    [AssetValue] decimal(18,2) NULL,
    [ValuationCurrency] nvarchar(max) NULL,
    [ValuationDateUtc] datetime2 NULL,
    [LegalOwnerId] nvarchar(450) NOT NULL,
    [LegalOwnerName] nvarchar(max) NOT NULL,
    [LegalOwnerJurisdiction] nvarchar(max) NOT NULL,
    [PreviousOwnerId] nvarchar(max) NULL,
    [PreviousOwnerName] nvarchar(max) NULL,
    [RegistrationDateUtc] datetime2 NOT NULL,
    [TransferDateUtc] datetime2 NULL,
    [IsEncumbered] bit NOT NULL,
    [IsActive] bit NOT NULL,
    [CancelledAtUtc] datetime2 NULL,
    [CancellationReason] nvarchar(max) NULL,
    [TitleHash] nvarchar(128) NOT NULL,
    [PreviousTitleHash] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_title_registrations] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_title_registrations_custodial_trusts_CustodialTrustId] FOREIGN KEY ([CustodialTrustId]) REFERENCES [sovereign].[custodial_trusts] ([Id])
);

IF OBJECT_ID(N'sovereign.vault_attestations', N'U') IS NULL
CREATE TABLE [sovereign].[vault_attestations] (
    [Id] uniqueidentifier NOT NULL,
    [CustodialTrustId] uniqueidentifier NOT NULL,
    [AttestationNumber] nvarchar(64) NOT NULL,
    [VaultId] nvarchar(max) NOT NULL,
    [VaultName] nvarchar(max) NOT NULL,
    [VaultType] nvarchar(max) NOT NULL,
    [CustodianId] nvarchar(max) NOT NULL,
    [CustodianName] nvarchar(max) NOT NULL,
    [TotalAssetsValue] decimal(18,2) NOT NULL,
    [ValuationCurrency] nvarchar(max) NOT NULL,
    [AttestationDateUtc] datetime2 NOT NULL,
    [CutoffDateUtc] datetime2 NOT NULL,
    [AttestorId] nvarchar(max) NOT NULL,
    [AttestorName] nvarchar(max) NOT NULL,
    [AttestorRole] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [HasDiscrepancies] bit NOT NULL,
    [DiscrepancyDetails] nvarchar(max) NULL,
    [MerkleRoot] nvarchar(128) NOT NULL,
    [AttestationHash] nvarchar(128) NOT NULL,
    [AttestorSignature] nvarchar(max) NOT NULL,
    [IsPublished] bit NOT NULL,
    [PublishedAtUtc] datetime2 NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_vault_attestations] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_vault_attestations_custodial_trusts_CustodialTrustId] FOREIGN KEY ([CustodialTrustId]) REFERENCES [sovereign].[custodial_trusts] ([Id])
);

IF OBJECT_ID(N'sovereign.network_agreements', N'U') IS NULL
CREATE TABLE [sovereign].[network_agreements] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [AgreementNumber] nvarchar(64) NOT NULL,
    [AgreementType] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [PartyMemberIds] nvarchar(max) NOT NULL,
    [Terms] nvarchar(max) NOT NULL,
    [TermsHash] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [ExpiryDateUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [TerminatedAtUtc] datetime2 NULL,
    [TerminationReason] nvarchar(max) NULL,
    [AgreementHash] nvarchar(128) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_network_agreements] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_network_agreements_peoples_bank_networks_NetworkId] FOREIGN KEY ([NetworkId]) REFERENCES [sovereign].[peoples_bank_networks] ([Id])
);

IF OBJECT_ID(N'sovereign.network_members', N'U') IS NULL
CREATE TABLE [sovereign].[network_members] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [MemberCode] nvarchar(64) NOT NULL,
    [MemberType] int NOT NULL,
    [InstitutionId] nvarchar(max) NOT NULL,
    [InstitutionName] nvarchar(max) NOT NULL,
    [InstitutionType] nvarchar(max) NOT NULL,
    [SwiftCode] nvarchar(max) NOT NULL,
    [Bic] nvarchar(max) NULL,
    [Jurisdiction] nvarchar(max) NOT NULL,
    [LicenseId] uniqueidentifier NULL,
    [LicenseNumber] nvarchar(max) NOT NULL,
    [TotalAssets] decimal(18,2) NULL,
    [TotalDeposits] decimal(18,2) NULL,
    [AssetCurrency] nvarchar(max) NULL,
    [ServicesProvided] nvarchar(max) NOT NULL,
    [CurrenciesSupported] nvarchar(max) NOT NULL,
    [JoinedAtUtc] datetime2 NOT NULL,
    [SuspendedAtUtc] datetime2 NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [TerminatedAtUtc] datetime2 NULL,
    [TerminationReason] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [MemberHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    [Discriminator] nvarchar(13) NOT NULL,
    [Status] int NULL,
    [RegisteredAtUtc] datetime2 NULL,
    [ActivatedAtUtc] datetime2 NULL,
    CONSTRAINT [PK_network_members] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_network_members_peoples_bank_networks_NetworkId] FOREIGN KEY ([NetworkId]) REFERENCES [sovereign].[peoples_bank_networks] ([Id])
);

IF OBJECT_ID(N'sovereign.network_services', N'U') IS NULL
CREATE TABLE [sovereign].[network_services] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [ServiceCode] nvarchar(64) NOT NULL,
    [ServiceName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ServiceType] nvarchar(max) NOT NULL,
    [SupportedCurrencies] nvarchar(max) NOT NULL,
    [SupportedCountries] nvarchar(max) NOT NULL,
    [MinimumAmount] decimal(18,2) NULL,
    [MaximumAmount] decimal(18,2) NULL,
    [AmountCurrency] nvarchar(max) NULL,
    [FeeStructure] nvarchar(max) NULL,
    [FlatFee] decimal(18,2) NULL,
    [PercentageFee] decimal(18,2) NULL,
    [ProcessingTime] nvarchar(max) NULL,
    [CutoffTime] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [ServiceHash] nvarchar(128) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_network_services] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_network_services_peoples_bank_networks_NetworkId] FOREIGN KEY ([NetworkId]) REFERENCES [sovereign].[peoples_bank_networks] ([Id])
);

IF OBJECT_ID(N'sovereign.network_settlements', N'U') IS NULL
CREATE TABLE [sovereign].[network_settlements] (
    [Id] uniqueidentifier NOT NULL,
    [NetworkId] uniqueidentifier NOT NULL,
    [SettlementNumber] nvarchar(64) NOT NULL,
    [SettlementType] nvarchar(max) NOT NULL,
    [SettlementCycle] nvarchar(max) NOT NULL,
    [SettlementDateUtc] datetime2 NOT NULL,
    [CutoffDateUtc] datetime2 NOT NULL,
    [TotalGrossValue] decimal(18,2) NOT NULL,
    [TotalNetValue] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [SettlementStatus] nvarchar(450) NOT NULL,
    [InitiatedAtUtc] datetime2 NULL,
    [CompletedAtUtc] datetime2 NULL,
    [FailedAtUtc] datetime2 NULL,
    [FailureReason] nvarchar(max) NULL,
    [SettlementHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_network_settlements] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_network_settlements_peoples_bank_networks_NetworkId] FOREIGN KEY ([NetworkId]) REFERENCES [sovereign].[peoples_bank_networks] ([Id])
);

IF OBJECT_ID(N'sovereign.chambers', N'U') IS NULL
CREATE TABLE [sovereign].[chambers] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [Type] int NOT NULL,
    [Name] nvarchar(256) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [TotalSeats] int NOT NULL,
    [QuorumThreshold] int NOT NULL,
    [SuperMajorityThreshold] decimal(18,2) NOT NULL,
    [IsActive] bit NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_chambers] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_chambers_sovereign_daos_DaoId] FOREIGN KEY ([DaoId]) REFERENCES [sovereign].[sovereign_daos] ([Id])
);

IF OBJECT_ID(N'sovereign.constitutional_events', N'U') IS NULL
CREATE TABLE [sovereign].[constitutional_events] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [EventNumber] nvarchar(64) NOT NULL,
    [EventType] int NOT NULL,
    [ViolatedInvariant] int NULL,
    [Description] nvarchar(max) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [EvidenceHash] nvarchar(max) NOT NULL,
    [DetectedBy] nvarchar(max) NOT NULL,
    [DetectedAtUtc] datetime2 NOT NULL,
    [Resolution] nvarchar(max) NULL,
    [ResolvedAtUtc] datetime2 NULL,
    [ResolvedBy] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [RequiresEmergencyAction] bit NOT NULL,
    [EventHash] nvarchar(128) NOT NULL,
    [PreviousEventHash] nvarchar(max) NULL,
    CONSTRAINT [PK_constitutional_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_constitutional_events_sovereign_daos_DaoId] FOREIGN KEY ([DaoId]) REFERENCES [sovereign].[sovereign_daos] ([Id])
);

IF OBJECT_ID(N'sovereign.emergency_frameworks', N'U') IS NULL
CREATE TABLE [sovereign].[emergency_frameworks] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [FrameworkName] nvarchar(256) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [TriggerConditions] nvarchar(max) NOT NULL,
    [AuthorizedActions] nvarchar(max) NOT NULL,
    [RequiredApprovers] nvarchar(max) NOT NULL,
    [MaxDurationDays] int NOT NULL,
    [RequiresChamberRatification] bit NOT NULL,
    [RatificationDeadlineDays] int NOT NULL,
    [IsActive] bit NOT NULL,
    [ActivatedAtUtc] datetime2 NULL,
    [ActivatedBy] nvarchar(max) NULL,
    [ActivationReason] nvarchar(max) NULL,
    [DeactivatedAtUtc] datetime2 NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_emergency_frameworks] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_emergency_frameworks_sovereign_daos_DaoId] FOREIGN KEY ([DaoId]) REFERENCES [sovereign].[sovereign_daos] ([Id])
);

IF OBJECT_ID(N'sovereign.governance_proposals', N'U') IS NULL
CREATE TABLE [sovereign].[governance_proposals] (
    [Id] uniqueidentifier NOT NULL,
    [DaoId] uniqueidentifier NOT NULL,
    [ProposalNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(512) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [FullText] nvarchar(max) NOT NULL,
    [ProposalHash] nvarchar(128) NOT NULL,
    [ActionType] int NOT NULL,
    [Status] int NOT NULL,
    [SponsorId] uniqueidentifier NOT NULL,
    [SponsorName] nvarchar(max) NOT NULL,
    [CoSponsorIds] nvarchar(max) NOT NULL,
    [RequiresKingdomApproval] bit NOT NULL,
    [RequiresCountryApproval] bit NOT NULL,
    [RequiresSuperMajority] bit NOT NULL,
    [RequiresUnanimity] bit NOT NULL,
    [SubmittedAtUtc] datetime2 NOT NULL,
    [DeliberationStartUtc] datetime2 NULL,
    [VotingStartUtc] datetime2 NULL,
    [VotingEndUtc] datetime2 NULL,
    [EnactedAtUtc] datetime2 NULL,
    [ExpiresAtUtc] datetime2 NULL,
    [VetoedBy] nvarchar(max) NULL,
    [VetoReason] nvarchar(max) NULL,
    [VetoedAtUtc] datetime2 NULL,
    [CreatedBy] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_governance_proposals] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_governance_proposals_sovereign_daos_DaoId] FOREIGN KEY ([DaoId]) REFERENCES [sovereign].[sovereign_daos] ([Id])
);

IF OBJECT_ID(N'sovereign.budgets', N'U') IS NULL
CREATE TABLE [sovereign].[budgets] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [BudgetCode] nvarchar(64) NOT NULL,
    [BudgetName] nvarchar(max) NOT NULL,
    [Category] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AllocatedAmount] decimal(18,2) NOT NULL,
    [SpentAmount] decimal(18,2) NOT NULL,
    [CommittedAmount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [FiscalYearStart] datetime2 NOT NULL,
    [FiscalYearEnd] datetime2 NOT NULL,
    [ApprovedByProposalId] uniqueidentifier NULL,
    [ApprovedAtUtc] datetime2 NOT NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [IsFrozen] bit NOT NULL,
    [FreezeReason] nvarchar(max) NULL,
    [BudgetHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_budgets] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_budgets_sovereign_treasuries_TreasuryId] FOREIGN KEY ([TreasuryId]) REFERENCES [sovereign].[sovereign_treasuries] ([Id])
);

IF OBJECT_ID(N'sovereign.reserve_allocations', N'U') IS NULL
CREATE TABLE [sovereign].[reserve_allocations] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [AllocationCode] nvarchar(64) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AllocatedAmount] decimal(18,2) NOT NULL,
    [UtilizedAmount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [DestinationEntityId] nvarchar(max) NOT NULL,
    [DestinationEntityName] nvarchar(max) NOT NULL,
    [AllocatedAtUtc] datetime2 NOT NULL,
    [ExpiresAtUtc] datetime2 NULL,
    [ApprovedByProposalId] uniqueidentifier NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [IsRevoked] bit NOT NULL,
    [RevocationReason] nvarchar(max) NULL,
    [AllocationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_reserve_allocations] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_reserve_allocations_sovereign_treasuries_TreasuryId] FOREIGN KEY ([TreasuryId]) REFERENCES [sovereign].[sovereign_treasuries] ([Id])
);

IF OBJECT_ID(N'sovereign.sovereign_guarantees', N'U') IS NULL
CREATE TABLE [sovereign].[sovereign_guarantees] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [GuaranteeNumber] nvarchar(64) NOT NULL,
    [Type] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [BeneficiaryId] nvarchar(450) NOT NULL,
    [BeneficiaryName] nvarchar(max) NOT NULL,
    [ObligorId] nvarchar(max) NOT NULL,
    [ObligorName] nvarchar(max) NOT NULL,
    [GuaranteeAmount] decimal(18,2) NOT NULL,
    [MaximumLiability] decimal(18,2) NULL,
    [CoveragePercentage] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [UnderlyingObligation] nvarchar(max) NOT NULL,
    [UnderlyingObligationReference] nvarchar(max) NULL,
    [IssuedAtUtc] datetime2 NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [ExpiryDateUtc] datetime2 NOT NULL,
    [IsActive] bit NOT NULL,
    [IsCalled] bit NOT NULL,
    [CalledAtUtc] datetime2 NULL,
    [CalledAmount] decimal(18,2) NULL,
    [PaidAmount] decimal(18,2) NULL,
    [PaidAtUtc] datetime2 NULL,
    [ApprovedByProposalId] uniqueidentifier NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [GuaranteeHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_sovereign_guarantees] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_sovereign_guarantees_sovereign_treasuries_TreasuryId] FOREIGN KEY ([TreasuryId]) REFERENCES [sovereign].[sovereign_treasuries] ([Id])
);

IF OBJECT_ID(N'sovereign.treasury_transactions', N'U') IS NULL
CREATE TABLE [sovereign].[treasury_transactions] (
    [Id] uniqueidentifier NOT NULL,
    [TreasuryId] uniqueidentifier NOT NULL,
    [BudgetId] uniqueidentifier NULL,
    [TransactionReference] nvarchar(64) NOT NULL,
    [TransactionType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [CounterpartyId] nvarchar(max) NOT NULL,
    [CounterpartyName] nvarchar(max) NOT NULL,
    [TransactionDateUtc] datetime2 NOT NULL,
    [ValueDateUtc] datetime2 NOT NULL,
    [AuthorizedBy] nvarchar(max) NOT NULL,
    [ExecutedBy] nvarchar(max) NOT NULL,
    [TransactionHash] nvarchar(128) NOT NULL,
    [PreviousTransactionHash] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_treasury_transactions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_treasury_transactions_sovereign_treasuries_TreasuryId] FOREIGN KEY ([TreasuryId]) REFERENCES [sovereign].[sovereign_treasuries] ([Id])
);

IF OBJECT_ID(N'sovereign.auditor_accreditations', N'U') IS NULL
CREATE TABLE [sovereign].[auditor_accreditations] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [AccreditationNumber] nvarchar(64) NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [AuditorType] nvarchar(max) NOT NULL,
    [Organization] nvarchar(max) NOT NULL,
    [AccreditedForStandards] nvarchar(max) NOT NULL,
    [Qualifications] nvarchar(max) NOT NULL,
    [Competencies] nvarchar(max) NOT NULL,
    [ApplicationDateUtc] datetime2 NOT NULL,
    [AccreditedDateUtc] datetime2 NULL,
    [ExpiryDateUtc] datetime2 NULL,
    [Status] int NOT NULL,
    [SuspendedAtUtc] datetime2 NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [RevokedAtUtc] datetime2 NULL,
    [RevocationReason] nvarchar(max) NULL,
    [AccreditationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_auditor_accreditations] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_auditor_accreditations_standards_authorities_StandardsAuthorityId] FOREIGN KEY ([StandardsAuthorityId]) REFERENCES [sovereign].[standards_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.certifications', N'U') IS NULL
CREATE TABLE [sovereign].[certifications] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [StandardId] uniqueidentifier NOT NULL,
    [CertificationNumber] nvarchar(64) NOT NULL,
    [Status] int NOT NULL,
    [CertifiedEntityId] nvarchar(450) NOT NULL,
    [CertifiedEntityName] nvarchar(max) NOT NULL,
    [CertifiedEntityType] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [ApplicationDateUtc] datetime2 NOT NULL,
    [AssessmentDateUtc] datetime2 NULL,
    [CertificationDateUtc] datetime2 NULL,
    [ExpiryDateUtc] datetime2 NULL,
    [AssessmentId] uniqueidentifier NULL,
    [AssessorId] nvarchar(max) NOT NULL,
    [AssessorName] nvarchar(max) NOT NULL,
    [SuspendedAtUtc] datetime2 NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [RevokedAtUtc] datetime2 NULL,
    [RevocationReason] nvarchar(max) NULL,
    [CertificationHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_certifications] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_certifications_standards_authorities_StandardsAuthorityId] FOREIGN KEY ([StandardsAuthorityId]) REFERENCES [sovereign].[standards_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.conformity_assessments', N'U') IS NULL
CREATE TABLE [sovereign].[conformity_assessments] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [StandardId] uniqueidentifier NOT NULL,
    [CertificationId] uniqueidentifier NULL,
    [AssessmentNumber] nvarchar(64) NOT NULL,
    [AssessedEntityId] nvarchar(450) NOT NULL,
    [AssessedEntityName] nvarchar(max) NOT NULL,
    [AssessorId] nvarchar(max) NOT NULL,
    [AssessorName] nvarchar(max) NOT NULL,
    [AssessorAccreditationId] uniqueidentifier NULL,
    [AssessmentDateUtc] datetime2 NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Methodology] nvarchar(max) NOT NULL,
    [OverallConclusion] nvarchar(max) NOT NULL,
    [IsConformant] bit NOT NULL,
    [NonConformities] nvarchar(max) NOT NULL,
    [Observations] nvarchar(max) NOT NULL,
    [AssessmentHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_conformity_assessments] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_conformity_assessments_standards_authorities_StandardsAuthorityId] FOREIGN KEY ([StandardsAuthorityId]) REFERENCES [sovereign].[standards_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.standards', N'U') IS NULL
CREATE TABLE [sovereign].[standards] (
    [Id] uniqueidentifier NOT NULL,
    [StandardsAuthorityId] uniqueidentifier NOT NULL,
    [StandardCode] nvarchar(64) NOT NULL,
    [StandardName] nvarchar(max) NOT NULL,
    [Type] int NOT NULL,
    [Version] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Scope] nvarchar(max) NOT NULL,
    [Objectives] nvarchar(max) NOT NULL,
    [FullText] nvarchar(max) NOT NULL,
    [TextHash] nvarchar(max) NOT NULL,
    [ExternalReference] nvarchar(max) NULL,
    [IsoReference] nvarchar(max) NULL,
    [BaselReference] nvarchar(max) NULL,
    [PublishedAtUtc] datetime2 NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [SupersededDateUtc] datetime2 NULL,
    [SupersededById] uniqueidentifier NULL,
    [IsMandatory] bit NOT NULL,
    [ApplicableTo] nvarchar(max) NOT NULL,
    [IsActive] bit NOT NULL,
    [StandardHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_standards] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_standards_standards_authorities_StandardsAuthorityId] FOREIGN KEY ([StandardsAuthorityId]) REFERENCES [sovereign].[standards_authorities] ([Id])
);

IF OBJECT_ID(N'sovereign.default_waterfalls', N'U') IS NULL
CREATE TABLE [sovereign].[default_waterfalls] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [WaterfallCode] nvarchar(64) NOT NULL,
    [WaterfallName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ApplicableTo] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [SupersededDateUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [WaterfallHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_default_waterfalls] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_default_waterfalls_systemic_insurance_funds_InsuranceFundId] FOREIGN KEY ([InsuranceFundId]) REFERENCES [sovereign].[systemic_insurance_funds] ([Id])
);

IF OBJECT_ID(N'sovereign.insurance_claims', N'U') IS NULL
CREATE TABLE [sovereign].[insurance_claims] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [CoverageId] uniqueidentifier NOT NULL,
    [ClaimNumber] nvarchar(64) NOT NULL,
    [ClaimantId] nvarchar(450) NOT NULL,
    [ClaimantName] nvarchar(max) NOT NULL,
    [ClaimantType] nvarchar(max) NOT NULL,
    [CoverageType] int NOT NULL,
    [EventDescription] nvarchar(max) NOT NULL,
    [EventDateUtc] datetime2 NOT NULL,
    [ClaimedAmount] decimal(18,2) NOT NULL,
    [ApprovedAmount] decimal(18,2) NULL,
    [PaidAmount] decimal(18,2) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ClaimStatus] nvarchar(450) NOT NULL,
    [FiledAtUtc] datetime2 NOT NULL,
    [AcknowledgedAtUtc] datetime2 NULL,
    [AssessedAtUtc] datetime2 NULL,
    [ApprovedAtUtc] datetime2 NULL,
    [PaidAtUtc] datetime2 NULL,
    [RejectedAtUtc] datetime2 NULL,
    [AssessorId] nvarchar(max) NULL,
    [AssessorName] nvarchar(max) NULL,
    [AssessmentNotes] nvarchar(max) NULL,
    [RejectionReason] nvarchar(max) NULL,
    [WaterfallId] uniqueidentifier NULL,
    [ClaimHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_insurance_claims] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_insurance_claims_systemic_insurance_funds_InsuranceFundId] FOREIGN KEY ([InsuranceFundId]) REFERENCES [sovereign].[systemic_insurance_funds] ([Id])
);

IF OBJECT_ID(N'sovereign.insurance_contributions', N'U') IS NULL
CREATE TABLE [sovereign].[insurance_contributions] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [ContributionNumber] nvarchar(64) NOT NULL,
    [ContributorId] nvarchar(max) NOT NULL,
    [ContributorName] nvarchar(max) NOT NULL,
    [ContributorType] nvarchar(max) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ContributionType] nvarchar(max) NOT NULL,
    [ContributionPeriod] nvarchar(max) NOT NULL,
    [RiskBasedPremium] decimal(18,2) NULL,
    [FlatPremium] decimal(18,2) NULL,
    [RiskCategory] nvarchar(max) NULL,
    [DueDateUtc] datetime2 NOT NULL,
    [PaidAtUtc] datetime2 NULL,
    [IsPaid] bit NOT NULL,
    [PaymentReference] nvarchar(max) NULL,
    [ContributionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_insurance_contributions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_insurance_contributions_systemic_insurance_funds_InsuranceFundId] FOREIGN KEY ([InsuranceFundId]) REFERENCES [sovereign].[systemic_insurance_funds] ([Id])
);

IF OBJECT_ID(N'sovereign.insurance_coverages', N'U') IS NULL
CREATE TABLE [sovereign].[insurance_coverages] (
    [Id] uniqueidentifier NOT NULL,
    [InsuranceFundId] uniqueidentifier NOT NULL,
    [CoverageCode] nvarchar(64) NOT NULL,
    [CoverageName] nvarchar(max) NOT NULL,
    [Type] int NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [MaximumCoveragePerEntity] decimal(18,2) NOT NULL,
    [MaximumCoveragePerEvent] decimal(18,2) NOT NULL,
    [AggregateLimit] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Deductible] decimal(18,2) NULL,
    [CoInsurancePercentage] decimal(18,2) NULL,
    [EligibleEntities] nvarchar(max) NOT NULL,
    [ExcludedEvents] nvarchar(max) NOT NULL,
    [EffectiveDateUtc] datetime2 NOT NULL,
    [ExpiryDateUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [CoverageHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_insurance_coverages] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_insurance_coverages_systemic_insurance_funds_InsuranceFundId] FOREIGN KEY ([InsuranceFundId]) REFERENCES [sovereign].[systemic_insurance_funds] ([Id])
);

IF OBJECT_ID(N'sovereign.waterfall_tier_executions', N'U') IS NULL
CREATE TABLE [sovereign].[waterfall_tier_executions] (
    [Id] uniqueidentifier NOT NULL,
    [WaterfallExecutionId] uniqueidentifier NOT NULL,
    [Tier] int NOT NULL,
    [TierOrder] int NOT NULL,
    [LossToAbsorb] decimal(18,2) NOT NULL,
    [AbsorbedAmount] decimal(18,2) NOT NULL,
    [RemainingLoss] decimal(18,2) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsApproved] bit NOT NULL,
    [ApprovedBy] nvarchar(max) NULL,
    [ApprovedAtUtc] datetime2 NULL,
    [ExecutedAtUtc] datetime2 NOT NULL,
    [TierExecutionHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_waterfall_tier_executions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_waterfall_tier_executions_waterfall_executions_WaterfallExecutionId] FOREIGN KEY ([WaterfallExecutionId]) REFERENCES [sovereign].[waterfall_executions] ([Id])
);

IF OBJECT_ID(N'sovereign.enforcement_actions', N'U') IS NULL
CREATE TABLE [sovereign].[enforcement_actions] (
    [Id] uniqueidentifier NOT NULL,
    [RulingId] uniqueidentifier NOT NULL,
    [ActionNumber] nvarchar(64) NOT NULL,
    [ActionType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [TargetEntityId] nvarchar(450) NOT NULL,
    [TargetEntityName] nvarchar(max) NOT NULL,
    [InitiatedAtUtc] datetime2 NOT NULL,
    [InitiatedBy] nvarchar(max) NOT NULL,
    [ExecutionMethod] nvarchar(max) NULL,
    [ExecutionJurisdiction] nvarchar(max) NULL,
    [IsExecuted] bit NOT NULL,
    [ExecutedAtUtc] datetime2 NULL,
    [ExecutionResult] nvarchar(max) NULL,
    [ActionHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_enforcement_actions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_enforcement_actions_arbitration_rulings_RulingId] FOREIGN KEY ([RulingId]) REFERENCES [sovereign].[arbitration_rulings] ([Id])
);

IF OBJECT_ID(N'sovereign.ruling_orders', N'U') IS NULL
CREATE TABLE [sovereign].[ruling_orders] (
    [Id] uniqueidentifier NOT NULL,
    [RulingId] uniqueidentifier NOT NULL,
    [OrderNumber] int NOT NULL,
    [OrderType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ObligorId] nvarchar(max) NOT NULL,
    [ObligorName] nvarchar(max) NOT NULL,
    [ComplianceDeadlineUtc] datetime2 NULL,
    [IsComplied] bit NOT NULL,
    [CompliedAtUtc] datetime2 NULL,
    [ComplianceEvidence] nvarchar(max) NULL,
    [OrderHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_ruling_orders] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_ruling_orders_arbitration_rulings_RulingId] FOREIGN KEY ([RulingId]) REFERENCES [sovereign].[arbitration_rulings] ([Id])
);

IF OBJECT_ID(N'sovereign.dispute_documents', N'U') IS NULL
CREATE TABLE [sovereign].[dispute_documents] (
    [Id] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [DocumentNumber] nvarchar(max) NOT NULL,
    [DocumentType] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [SubmittedById] nvarchar(max) NOT NULL,
    [SubmittedByName] nvarchar(max) NOT NULL,
    [SubmittedAtUtc] datetime2 NOT NULL,
    [StorageReference] nvarchar(max) NOT NULL,
    [DocumentHash] nvarchar(max) NOT NULL,
    [IsConfidential] bit NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_dispute_documents] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_dispute_documents_disputes_DisputeId] FOREIGN KEY ([DisputeId]) REFERENCES [sovereign].[disputes] ([Id])
);

IF OBJECT_ID(N'sovereign.dispute_hearings', N'U') IS NULL
CREATE TABLE [sovereign].[dispute_hearings] (
    [Id] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [HearingNumber] nvarchar(max) NOT NULL,
    [HearingType] nvarchar(max) NOT NULL,
    [ScheduledAtUtc] datetime2 NOT NULL,
    [DurationMinutes] int NOT NULL,
    [Location] nvarchar(max) NOT NULL,
    [IsVirtual] bit NOT NULL,
    [VirtualMeetingLink] nvarchar(max) NULL,
    [ArbitratorIds] nvarchar(max) NOT NULL,
    [AttendeeIds] nvarchar(max) NOT NULL,
    [IsCompleted] bit NOT NULL,
    [CompletedAtUtc] datetime2 NULL,
    [TranscriptReference] nvarchar(max) NULL,
    [TranscriptHash] nvarchar(max) NULL,
    [HearingHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_dispute_hearings] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_dispute_hearings_disputes_DisputeId] FOREIGN KEY ([DisputeId]) REFERENCES [sovereign].[disputes] ([Id])
);

IF OBJECT_ID(N'sovereign.dispute_submissions', N'U') IS NULL
CREATE TABLE [sovereign].[dispute_submissions] (
    [Id] uniqueidentifier NOT NULL,
    [DisputeId] uniqueidentifier NOT NULL,
    [SubmissionNumber] nvarchar(max) NOT NULL,
    [SubmissionType] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Content] nvarchar(max) NOT NULL,
    [SubmittedById] nvarchar(max) NOT NULL,
    [SubmittedByName] nvarchar(max) NOT NULL,
    [SubmittedByParty] nvarchar(max) NOT NULL,
    [SubmittedAtUtc] datetime2 NOT NULL,
    [AttachedDocumentIds] nvarchar(max) NOT NULL,
    [SubmissionHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_dispute_submissions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_dispute_submissions_disputes_DisputeId] FOREIGN KEY ([DisputeId]) REFERENCES [sovereign].[disputes] ([Id])
);

IF OBJECT_ID(N'sovereign.audit_findings', N'U') IS NULL
CREATE TABLE [sovereign].[audit_findings] (
    [Id] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [FindingNumber] nvarchar(64) NOT NULL,
    [Category] nvarchar(max) NOT NULL,
    [Severity] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Condition] nvarchar(max) NOT NULL,
    [Criteria] nvarchar(max) NOT NULL,
    [Cause] nvarchar(max) NOT NULL,
    [Effect] nvarchar(max) NOT NULL,
    [Recommendation] nvarchar(max) NOT NULL,
    [ManagementResponse] nvarchar(max) NULL,
    [ManagementResponseDateUtc] datetime2 NULL,
    [EvidenceIds] nvarchar(max) NOT NULL,
    [IsRemediated] bit NOT NULL,
    [RemediatedAtUtc] datetime2 NULL,
    [RemediationEvidence] nvarchar(max) NULL,
    [FindingHash] nvarchar(128) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_audit_findings] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_audit_findings_audit_engagements_EngagementId] FOREIGN KEY ([EngagementId]) REFERENCES [sovereign].[audit_engagements] ([Id])
);

IF OBJECT_ID(N'sovereign.audit_team_members', N'U') IS NULL
CREATE TABLE [sovereign].[audit_team_members] (
    [Id] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [Role] nvarchar(max) NOT NULL,
    [Qualifications] nvarchar(max) NOT NULL,
    [AssignedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_audit_team_members] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_audit_team_members_audit_engagements_EngagementId] FOREIGN KEY ([EngagementId]) REFERENCES [sovereign].[audit_engagements] ([Id])
);

IF OBJECT_ID(N'sovereign.audit_evidences', N'U') IS NULL
CREATE TABLE [sovereign].[audit_evidences] (
    [Id] uniqueidentifier NOT NULL,
    [EngagementId] uniqueidentifier NOT NULL,
    [EvidenceNumber] nvarchar(64) NOT NULL,
    [EvidenceType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Source] nvarchar(max) NOT NULL,
    [DocumentReference] nvarchar(max) NULL,
    [DocumentHash] nvarchar(max) NULL,
    [StorageLocation] nvarchar(max) NULL,
    [CollectedAtUtc] datetime2 NOT NULL,
    [CollectedBy] nvarchar(max) NOT NULL,
    [IsCourtAdmissible] bit NOT NULL,
    [ChainOfCustody] nvarchar(max) NOT NULL,
    [EvidenceHash] nvarchar(128) NOT NULL,
    [PreviousEvidenceHash] nvarchar(max) NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ForensicInvestigationId] uniqueidentifier NULL,
    CONSTRAINT [PK_audit_evidences] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_audit_evidences_audit_engagements_EngagementId] FOREIGN KEY ([EngagementId]) REFERENCES [sovereign].[audit_engagements] ([Id]),
    CONSTRAINT [FK_audit_evidences_forensic_investigations_ForensicInvestigationId] FOREIGN KEY ([ForensicInvestigationId]) REFERENCES [sovereign].[forensic_investigations] ([Id])
);

IF OBJECT_ID(N'sovereign.forensic_access_requests', N'U') IS NULL
CREATE TABLE [sovereign].[forensic_access_requests] (
    [Id] uniqueidentifier NOT NULL,
    [InvestigationId] uniqueidentifier NOT NULL,
    [RequestNumber] nvarchar(64) NOT NULL,
    [TargetSystem] nvarchar(max) NOT NULL,
    [TargetEntity] nvarchar(max) NOT NULL,
    [DataRequested] nvarchar(max) NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [RequestedAtUtc] datetime2 NOT NULL,
    [RequestedBy] nvarchar(max) NOT NULL,
    [IsGranted] bit NOT NULL,
    [GrantedAtUtc] datetime2 NULL,
    [AccessedAtUtc] datetime2 NULL,
    [DataReceivedHash] nvarchar(max) NULL,
    [RequestHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_forensic_access_requests] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_forensic_access_requests_forensic_investigations_InvestigationId] FOREIGN KEY ([InvestigationId]) REFERENCES [sovereign].[forensic_investigations] ([Id])
);

IF OBJECT_ID(N'sovereign.governance_controls', N'U') IS NULL
CREATE TABLE [sovereign].[governance_controls] (
    [Id] uniqueidentifier NOT NULL,
    [GovernanceAuditId] uniqueidentifier NOT NULL,
    [ControlId] nvarchar(max) NOT NULL,
    [ControlName] nvarchar(max) NOT NULL,
    [ControlCategory] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ExpectedBehavior] nvarchar(max) NOT NULL,
    [ActualBehavior] nvarchar(max) NOT NULL,
    [Assessment] nvarchar(max) NOT NULL,
    [IsEffective] bit NOT NULL,
    [Deficiency] nvarchar(max) NULL,
    [ControlHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_governance_controls] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_governance_controls_governance_audits_GovernanceAuditId] FOREIGN KEY ([GovernanceAuditId]) REFERENCES [sovereign].[governance_audits] ([Id])
);

IF OBJECT_ID(N'sovereign.license_conditions', N'U') IS NULL
CREATE TABLE [sovereign].[license_conditions] (
    [Id] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [ConditionCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [ComplianceRequirement] nvarchar(max) NOT NULL,
    [DeadlineUtc] datetime2 NULL,
    [IsMet] bit NOT NULL,
    [MetAtUtc] datetime2 NULL,
    [Evidence] nvarchar(max) NULL,
    CONSTRAINT [PK_license_conditions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_license_conditions_licenses_LicenseId] FOREIGN KEY ([LicenseId]) REFERENCES [sovereign].[licenses] ([Id])
);

IF OBJECT_ID(N'sovereign.license_reviews', N'U') IS NULL
CREATE TABLE [sovereign].[license_reviews] (
    [Id] uniqueidentifier NOT NULL,
    [LicenseId] uniqueidentifier NOT NULL,
    [ReviewType] nvarchar(max) NOT NULL,
    [ReviewDateUtc] datetime2 NOT NULL,
    [ReviewerId] nvarchar(max) NOT NULL,
    [ReviewerName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Recommendations] nvarchar(max) NOT NULL,
    [RecommendedStatus] int NOT NULL,
    [ReviewHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_license_reviews] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_license_reviews_licenses_LicenseId] FOREIGN KEY ([LicenseId]) REFERENCES [sovereign].[licenses] ([Id])
);

IF OBJECT_ID(N'sovereign.lolr_drawdowns', N'U') IS NULL
CREATE TABLE [sovereign].[lolr_drawdowns] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityId] uniqueidentifier NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [DrawdownDateUtc] datetime2 NOT NULL,
    [Purpose] nvarchar(max) NOT NULL,
    [DrawdownHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_lolr_drawdowns] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_lolr_drawdowns_lolr_facilities_FacilityId] FOREIGN KEY ([FacilityId]) REFERENCES [sovereign].[lolr_facilities] ([Id])
);

IF OBJECT_ID(N'sovereign.lolr_repayments', N'U') IS NULL
CREATE TABLE [sovereign].[lolr_repayments] (
    [Id] uniqueidentifier NOT NULL,
    [FacilityId] uniqueidentifier NOT NULL,
    [PrincipalAmount] decimal(18,2) NOT NULL,
    [InterestAmount] decimal(18,2) NOT NULL,
    [PenaltyAmount] decimal(18,2) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [RepaymentDateUtc] datetime2 NOT NULL,
    [RepaymentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_lolr_repayments] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_lolr_repayments_lolr_facilities_FacilityId] FOREIGN KEY ([FacilityId]) REFERENCES [sovereign].[lolr_facilities] ([Id])
);

IF OBJECT_ID(N'sovereign.affected_creditors', N'U') IS NULL
CREATE TABLE [sovereign].[affected_creditors] (
    [Id] uniqueidentifier NOT NULL,
    [ResolutionActionId] uniqueidentifier NOT NULL,
    [CreditorId] nvarchar(max) NOT NULL,
    [CreditorName] nvarchar(max) NOT NULL,
    [CreditorType] nvarchar(max) NOT NULL,
    [ClaimAmount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [WaterfallPosition] int NOT NULL,
    [RecoveryAmount] decimal(18,2) NULL,
    [HaircutPercentage] decimal(18,2) NULL,
    [PayoutDateUtc] datetime2 NULL,
    CONSTRAINT [PK_affected_creditors] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_affected_creditors_resolution_actions_ResolutionActionId] FOREIGN KEY ([ResolutionActionId]) REFERENCES [sovereign].[resolution_actions] ([Id])
);

IF OBJECT_ID(N'sovereign.resolution_milestones', N'U') IS NULL
CREATE TABLE [sovereign].[resolution_milestones] (
    [Id] uniqueidentifier NOT NULL,
    [ResolutionActionId] uniqueidentifier NOT NULL,
    [MilestoneName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [PlannedDateUtc] datetime2 NOT NULL,
    [ActualDateUtc] datetime2 NULL,
    [IsCompleted] bit NOT NULL,
    [CompletionEvidence] nvarchar(max) NULL,
    CONSTRAINT [PK_resolution_milestones] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_resolution_milestones_resolution_actions_ResolutionActionId] FOREIGN KEY ([ResolutionActionId]) REFERENCES [sovereign].[resolution_actions] ([Id])
);

IF OBJECT_ID(N'sovereign.supervisory_findings', N'U') IS NULL
CREATE TABLE [sovereign].[supervisory_findings] (
    [Id] uniqueidentifier NOT NULL,
    [SupervisoryActionId] uniqueidentifier NOT NULL,
    [FindingCode] nvarchar(max) NOT NULL,
    [Category] nvarchar(max) NOT NULL,
    [Severity] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [RequiredRemediation] nvarchar(max) NOT NULL,
    [RemediationDeadlineUtc] datetime2 NULL,
    [IsRemediated] bit NOT NULL,
    [RemediatedAtUtc] datetime2 NULL,
    CONSTRAINT [PK_supervisory_findings] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_supervisory_findings_supervisory_actions_SupervisoryActionId] FOREIGN KEY ([SupervisoryActionId]) REFERENCES [sovereign].[supervisory_actions] ([Id])
);

IF OBJECT_ID(N'sovereign.proof_of_reserves_asset_lines', N'U') IS NULL
CREATE TABLE [sovereign].[proof_of_reserves_asset_lines] (
    [Id] uniqueidentifier NOT NULL,
    [ProofOfReservesId] uniqueidentifier NOT NULL,
    [AssetId] uniqueidentifier NOT NULL,
    [AssetCode] nvarchar(max) NOT NULL,
    [AssetType] int NOT NULL,
    [ReportedValue] decimal(18,2) NOT NULL,
    [VerifiedValue] decimal(18,2) NOT NULL,
    [Discrepancy] decimal(18,2) NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsVerified] bit NOT NULL,
    [VerificationNotes] nvarchar(max) NULL,
    [LineHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_proof_of_reserves_asset_lines] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_proof_of_reserves_asset_lines_proof_of_reserves_ProofOfReservesId] FOREIGN KEY ([ProofOfReservesId]) REFERENCES [sovereign].[proof_of_reserves] ([Id])
);

IF OBJECT_ID(N'sovereign.asset_valuations', N'U') IS NULL
CREATE TABLE [sovereign].[asset_valuations] (
    [Id] uniqueidentifier NOT NULL,
    [AssetId] uniqueidentifier NOT NULL,
    [UnitValue] decimal(18,2) NOT NULL,
    [TotalValue] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ValuationSource] nvarchar(max) NOT NULL,
    [ValuationMethod] nvarchar(max) NOT NULL,
    [ValuationDateUtc] datetime2 NOT NULL,
    [ValuedBy] nvarchar(max) NOT NULL,
    [ValuationHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_asset_valuations] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_asset_valuations_reserve_assets_AssetId] FOREIGN KEY ([AssetId]) REFERENCES [sovereign].[reserve_assets] ([Id])
);

IF OBJECT_ID(N'sovereign.rebalancing_trades', N'U') IS NULL
CREATE TABLE [sovereign].[rebalancing_trades] (
    [Id] uniqueidentifier NOT NULL,
    [RebalancingId] uniqueidentifier NOT NULL,
    [TradeType] nvarchar(max) NOT NULL,
    [SellAssetId] uniqueidentifier NULL,
    [BuyAssetId] uniqueidentifier NULL,
    [SellQuantity] decimal(18,2) NOT NULL,
    [BuyQuantity] decimal(18,2) NOT NULL,
    [ExecutionPrice] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ExecutedAtUtc] datetime2 NOT NULL,
    [TradeHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_rebalancing_trades] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_rebalancing_trades_reserve_rebalancings_RebalancingId] FOREIGN KEY ([RebalancingId]) REFERENCES [sovereign].[reserve_rebalancings] ([Id])
);

IF OBJECT_ID(N'sovereign.rehypothecation_events', N'U') IS NULL
CREATE TABLE [sovereign].[rehypothecation_events] (
    [Id] uniqueidentifier NOT NULL,
    [RehypothecationControlId] uniqueidentifier NOT NULL,
    [EventType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Amount] decimal(18,2) NULL,
    [Currency] nvarchar(max) NULL,
    [CounterpartyId] nvarchar(max) NULL,
    [CounterpartyName] nvarchar(max) NULL,
    [EventDateUtc] datetime2 NOT NULL,
    [RecordedBy] nvarchar(max) NOT NULL,
    [EventHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_rehypothecation_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_rehypothecation_events_rehypothecation_controls_RehypothecationControlId] FOREIGN KEY ([RehypothecationControlId]) REFERENCES [sovereign].[rehypothecation_controls] ([Id])
);

IF OBJECT_ID(N'sovereign.title_encumbrances', N'U') IS NULL
CREATE TABLE [sovereign].[title_encumbrances] (
    [Id] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NOT NULL,
    [EncumbranceType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [EncumbranceHolderId] nvarchar(max) NOT NULL,
    [EncumbranceHolderName] nvarchar(max) NOT NULL,
    [SecuredAmount] decimal(18,2) NULL,
    [Currency] nvarchar(max) NULL,
    [RegisteredAtUtc] datetime2 NOT NULL,
    [ReleasedAtUtc] datetime2 NULL,
    [IsActive] bit NOT NULL,
    [EncumbranceHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_title_encumbrances] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_title_encumbrances_title_registrations_TitleRegistrationId] FOREIGN KEY ([TitleRegistrationId]) REFERENCES [sovereign].[title_registrations] ([Id])
);

IF OBJECT_ID(N'sovereign.title_transfers', N'U') IS NULL
CREATE TABLE [sovereign].[title_transfers] (
    [Id] uniqueidentifier NOT NULL,
    [TitleRegistrationId] uniqueidentifier NOT NULL,
    [TransferNumber] nvarchar(64) NOT NULL,
    [TransferorId] nvarchar(max) NOT NULL,
    [TransferorName] nvarchar(max) NOT NULL,
    [TransfereeId] nvarchar(max) NOT NULL,
    [TransfereeName] nvarchar(max) NOT NULL,
    [TransferReason] nvarchar(max) NOT NULL,
    [Consideration] decimal(18,2) NULL,
    [Currency] nvarchar(max) NULL,
    [TransferDateUtc] datetime2 NOT NULL,
    [AuthorizedBy] nvarchar(max) NOT NULL,
    [TransferHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_title_transfers] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_title_transfers_title_registrations_TitleRegistrationId] FOREIGN KEY ([TitleRegistrationId]) REFERENCES [sovereign].[title_registrations] ([Id])
);

IF OBJECT_ID(N'sovereign.vault_attestation_lines', N'U') IS NULL
CREATE TABLE [sovereign].[vault_attestation_lines] (
    [Id] uniqueidentifier NOT NULL,
    [VaultAttestationId] uniqueidentifier NOT NULL,
    [AssetId] nvarchar(max) NOT NULL,
    [AssetType] nvarchar(max) NOT NULL,
    [AssetDescription] nvarchar(max) NOT NULL,
    [Quantity] decimal(18,2) NOT NULL,
    [Unit] nvarchar(max) NOT NULL,
    [UnitValue] decimal(18,2) NOT NULL,
    [TotalValue] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsVerified] bit NOT NULL,
    [VerificationMethod] nvarchar(max) NULL,
    [LineHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_vault_attestation_lines] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_vault_attestation_lines_vault_attestations_VaultAttestationId] FOREIGN KEY ([VaultAttestationId]) REFERENCES [sovereign].[vault_attestations] ([Id])
);

IF OBJECT_ID(N'sovereign.agreement_signatures', N'U') IS NULL
CREATE TABLE [sovereign].[agreement_signatures] (
    [Id] uniqueidentifier NOT NULL,
    [AgreementId] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [SignatoryId] nvarchar(max) NOT NULL,
    [SignatoryName] nvarchar(max) NOT NULL,
    [SignatoryTitle] nvarchar(max) NOT NULL,
    [SignedAtUtc] datetime2 NOT NULL,
    [SignatureHash] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_agreement_signatures] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_agreement_signatures_network_agreements_AgreementId] FOREIGN KEY ([AgreementId]) REFERENCES [sovereign].[network_agreements] ([Id])
);

IF OBJECT_ID(N'sovereign.member_accounts', N'U') IS NULL
CREATE TABLE [sovereign].[member_accounts] (
    [Id] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [AccountType] nvarchar(max) NOT NULL,
    [AccountNumber] nvarchar(max) NOT NULL,
    [AccountName] nvarchar(max) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Iban] nvarchar(max) NULL,
    [SwiftCode] nvarchar(max) NULL,
    [BranchCode] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_member_accounts] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_member_accounts_network_members_MemberId] FOREIGN KEY ([MemberId]) REFERENCES [sovereign].[network_members] ([Id])
);

IF OBJECT_ID(N'sovereign.member_contacts', N'U') IS NULL
CREATE TABLE [sovereign].[member_contacts] (
    [Id] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [ContactType] nvarchar(max) NOT NULL,
    [Name] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Email] nvarchar(max) NOT NULL,
    [Phone] nvarchar(max) NULL,
    [IsPrimary] bit NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_member_contacts] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_member_contacts_network_members_MemberId] FOREIGN KEY ([MemberId]) REFERENCES [sovereign].[network_members] ([Id])
);

IF OBJECT_ID(N'sovereign.service_subscriptions', N'U') IS NULL
CREATE TABLE [sovereign].[service_subscriptions] (
    [Id] uniqueidentifier NOT NULL,
    [MemberBankId] uniqueidentifier NOT NULL,
    [ServiceId] uniqueidentifier NOT NULL,
    [Status] int NOT NULL,
    [SubscribedAtUtc] datetime2 NOT NULL,
    [CancelledAtUtc] datetime2 NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    [ModifiedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_service_subscriptions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_service_subscriptions_network_members_MemberBankId] FOREIGN KEY ([MemberBankId]) REFERENCES [sovereign].[network_members] ([Id])
);

IF OBJECT_ID(N'sovereign.settlement_instructions', N'U') IS NULL
CREATE TABLE [sovereign].[settlement_instructions] (
    [Id] uniqueidentifier NOT NULL,
    [SettlementId] uniqueidentifier NOT NULL,
    [InstructionNumber] nvarchar(max) NOT NULL,
    [PayerMemberId] uniqueidentifier NOT NULL,
    [PayeeMemberId] uniqueidentifier NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [PaymentMethod] nvarchar(max) NOT NULL,
    [PaymentReference] nvarchar(max) NULL,
    [InstructionStatus] nvarchar(max) NOT NULL,
    [ExecutedAtUtc] datetime2 NULL,
    [InstructionHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_settlement_instructions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_settlement_instructions_network_settlements_SettlementId] FOREIGN KEY ([SettlementId]) REFERENCES [sovereign].[network_settlements] ([Id])
);

IF OBJECT_ID(N'sovereign.settlement_positions', N'U') IS NULL
CREATE TABLE [sovereign].[settlement_positions] (
    [Id] uniqueidentifier NOT NULL,
    [SettlementId] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [MemberCode] nvarchar(max) NOT NULL,
    [GrossPayable] decimal(18,2) NOT NULL,
    [GrossReceivable] decimal(18,2) NOT NULL,
    [NetPosition] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [IsSettled] bit NOT NULL,
    [SettledAtUtc] datetime2 NULL,
    [PositionHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_settlement_positions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_settlement_positions_network_settlements_SettlementId] FOREIGN KEY ([SettlementId]) REFERENCES [sovereign].[network_settlements] ([Id])
);

IF OBJECT_ID(N'sovereign.chamber_members', N'U') IS NULL
CREATE TABLE [sovereign].[chamber_members] (
    [Id] uniqueidentifier NOT NULL,
    [ChamberId] uniqueidentifier NOT NULL,
    [EntityId] nvarchar(128) NOT NULL,
    [EntityName] nvarchar(256) NOT NULL,
    [EntityType] nvarchar(max) NOT NULL,
    [VotingWeight] int NOT NULL,
    [HasVetoRight] bit NOT NULL,
    [IsFoundingMember] bit NOT NULL,
    [JoinedAtUtc] datetime2 NOT NULL,
    [SuspendedAtUtc] datetime2 NULL,
    [SuspensionReason] nvarchar(max) NULL,
    [IsActive] bit NOT NULL,
    [RepresentativeId] nvarchar(max) NOT NULL,
    [RepresentativeName] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_chamber_members] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_chamber_members_chambers_ChamberId] FOREIGN KEY ([ChamberId]) REFERENCES [sovereign].[chambers] ([Id])
);

IF OBJECT_ID(N'sovereign.chamber_votes', N'U') IS NULL
CREATE TABLE [sovereign].[chamber_votes] (
    [Id] uniqueidentifier NOT NULL,
    [ProposalId] uniqueidentifier NOT NULL,
    [ChamberId] uniqueidentifier NOT NULL,
    [MemberId] uniqueidentifier NOT NULL,
    [IsInFavor] bit NOT NULL,
    [IsAbstention] bit NOT NULL,
    [VotingWeight] int NOT NULL,
    [Comments] nvarchar(max) NULL,
    [VotedAtUtc] datetime2 NOT NULL,
    [VoteHash] nvarchar(128) NOT NULL,
    [LickSignature] nvarchar(512) NOT NULL,
    [IsVerified] bit NOT NULL,
    [VerifiedAtUtc] datetime2 NULL,
    CONSTRAINT [PK_chamber_votes] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_chamber_votes_chambers_ChamberId] FOREIGN KEY ([ChamberId]) REFERENCES [sovereign].[chambers] ([Id]),
    CONSTRAINT [FK_chamber_votes_governance_proposals_ProposalId] FOREIGN KEY ([ProposalId]) REFERENCES [sovereign].[governance_proposals] ([Id])
);

IF OBJECT_ID(N'sovereign.proposal_amendments', N'U') IS NULL
CREATE TABLE [sovereign].[proposal_amendments] (
    [Id] uniqueidentifier NOT NULL,
    [ProposalId] uniqueidentifier NOT NULL,
    [AmendmentNumber] nvarchar(64) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AmendmentText] nvarchar(max) NOT NULL,
    [SponsorId] uniqueidentifier NOT NULL,
    [Status] int NOT NULL,
    [SubmittedAtUtc] datetime2 NOT NULL,
    [ApprovedAtUtc] datetime2 NULL,
    [AmendmentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_proposal_amendments] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_proposal_amendments_governance_proposals_ProposalId] FOREIGN KEY ([ProposalId]) REFERENCES [sovereign].[governance_proposals] ([Id])
);

IF OBJECT_ID(N'sovereign.budget_line_items', N'U') IS NULL
CREATE TABLE [sovereign].[budget_line_items] (
    [Id] uniqueidentifier NOT NULL,
    [BudgetId] uniqueidentifier NOT NULL,
    [LineItemCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [AllocatedAmount] decimal(18,2) NOT NULL,
    [SpentAmount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [ResponsibleParty] nvarchar(max) NOT NULL,
    [CreatedAtUtc] datetime2 NOT NULL,
    CONSTRAINT [PK_budget_line_items] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_budget_line_items_budgets_BudgetId] FOREIGN KEY ([BudgetId]) REFERENCES [sovereign].[budgets] ([Id])
);

IF OBJECT_ID(N'sovereign.budget_transfers', N'U') IS NULL
CREATE TABLE [sovereign].[budget_transfers] (
    [Id] uniqueidentifier NOT NULL,
    [SourceBudgetId] uniqueidentifier NOT NULL,
    [DestinationBudgetId] uniqueidentifier NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [Justification] nvarchar(max) NOT NULL,
    [ApprovedBy] nvarchar(max) NOT NULL,
    [ApprovedAtUtc] datetime2 NOT NULL,
    [ExecutedAtUtc] datetime2 NOT NULL,
    [TransferHash] nvarchar(128) NOT NULL,
    CONSTRAINT [PK_budget_transfers] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_budget_transfers_budgets_SourceBudgetId] FOREIGN KEY ([SourceBudgetId]) REFERENCES [sovereign].[budgets] ([Id])
);

IF OBJECT_ID(N'sovereign.guarantee_events', N'U') IS NULL
CREATE TABLE [sovereign].[guarantee_events] (
    [Id] uniqueidentifier NOT NULL,
    [GuaranteeId] uniqueidentifier NOT NULL,
    [EventType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Amount] decimal(18,2) NULL,
    [EventDateUtc] datetime2 NOT NULL,
    [RecordedBy] nvarchar(max) NOT NULL,
    [EventHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_guarantee_events] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_guarantee_events_sovereign_guarantees_GuaranteeId] FOREIGN KEY ([GuaranteeId]) REFERENCES [sovereign].[sovereign_guarantees] ([Id])
);

IF OBJECT_ID(N'sovereign.accreditation_reviews', N'U') IS NULL
CREATE TABLE [sovereign].[accreditation_reviews] (
    [Id] uniqueidentifier NOT NULL,
    [AccreditationId] uniqueidentifier NOT NULL,
    [ReviewType] nvarchar(max) NOT NULL,
    [ReviewDateUtc] datetime2 NOT NULL,
    [ReviewerId] nvarchar(max) NOT NULL,
    [ReviewerName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Recommendation] nvarchar(max) NOT NULL,
    [RecommendedStatus] int NOT NULL,
    [ReviewHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_accreditation_reviews] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_accreditation_reviews_auditor_accreditations_AccreditationId] FOREIGN KEY ([AccreditationId]) REFERENCES [sovereign].[auditor_accreditations] ([Id])
);

IF OBJECT_ID(N'sovereign.certification_audits', N'U') IS NULL
CREATE TABLE [sovereign].[certification_audits] (
    [Id] uniqueidentifier NOT NULL,
    [CertificationId] uniqueidentifier NOT NULL,
    [AuditType] nvarchar(max) NOT NULL,
    [AuditDateUtc] datetime2 NOT NULL,
    [AuditorId] nvarchar(max) NOT NULL,
    [AuditorName] nvarchar(max) NOT NULL,
    [Findings] nvarchar(max) NOT NULL,
    [Conclusion] nvarchar(max) NOT NULL,
    [CertificationMaintained] bit NOT NULL,
    [AuditHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_certification_audits] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_certification_audits_certifications_CertificationId] FOREIGN KEY ([CertificationId]) REFERENCES [sovereign].[certifications] ([Id])
);

IF OBJECT_ID(N'sovereign.certification_conditions', N'U') IS NULL
CREATE TABLE [sovereign].[certification_conditions] (
    [Id] uniqueidentifier NOT NULL,
    [CertificationId] uniqueidentifier NOT NULL,
    [ConditionCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [DeadlineUtc] datetime2 NULL,
    [IsMet] bit NOT NULL,
    [MetAtUtc] datetime2 NULL,
    [Evidence] nvarchar(max) NULL,
    CONSTRAINT [PK_certification_conditions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_certification_conditions_certifications_CertificationId] FOREIGN KEY ([CertificationId]) REFERENCES [sovereign].[certifications] ([Id])
);

IF OBJECT_ID(N'sovereign.requirement_assessments', N'U') IS NULL
CREATE TABLE [sovereign].[requirement_assessments] (
    [Id] uniqueidentifier NOT NULL,
    [ConformityAssessmentId] uniqueidentifier NOT NULL,
    [RequirementId] uniqueidentifier NOT NULL,
    [RequirementCode] nvarchar(max) NOT NULL,
    [IsConformant] bit NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [NonConformityDetails] nvarchar(max) NULL,
    [CorrectiveAction] nvarchar(max) NULL,
    [AssessmentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_requirement_assessments] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_requirement_assessments_conformity_assessments_ConformityAssessmentId] FOREIGN KEY ([ConformityAssessmentId]) REFERENCES [sovereign].[conformity_assessments] ([Id])
);

IF OBJECT_ID(N'sovereign.standard_requirements', N'U') IS NULL
CREATE TABLE [sovereign].[standard_requirements] (
    [Id] uniqueidentifier NOT NULL,
    [StandardId] uniqueidentifier NOT NULL,
    [RequirementCode] nvarchar(max) NOT NULL,
    [Title] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Criteria] nvarchar(max) NOT NULL,
    [EvidenceRequired] nvarchar(max) NOT NULL,
    [IsMandatory] bit NOT NULL,
    [SortOrder] int NOT NULL,
    [RequirementHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_standard_requirements] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_standard_requirements_standards_StandardId] FOREIGN KEY ([StandardId]) REFERENCES [sovereign].[standards] ([Id])
);

IF OBJECT_ID(N'sovereign.waterfall_tier_configs', N'U') IS NULL
CREATE TABLE [sovereign].[waterfall_tier_configs] (
    [Id] uniqueidentifier NOT NULL,
    [WaterfallId] uniqueidentifier NOT NULL,
    [Tier] int NOT NULL,
    [TierOrder] int NOT NULL,
    [TierName] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [MaximumAbsorption] decimal(18,2) NULL,
    [AbsorptionPercentage] decimal(18,2) NULL,
    [Currency] nvarchar(max) NULL,
    [FundingSource] nvarchar(max) NOT NULL,
    [FundingSourceId] nvarchar(max) NULL,
    [RequiresApproval] bit NOT NULL,
    [ApprovalAuthority] nvarchar(max) NULL,
    [TierHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_waterfall_tier_configs] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_waterfall_tier_configs_default_waterfalls_WaterfallId] FOREIGN KEY ([WaterfallId]) REFERENCES [sovereign].[default_waterfalls] ([Id])
);

IF OBJECT_ID(N'sovereign.claim_documents', N'U') IS NULL
CREATE TABLE [sovereign].[claim_documents] (
    [Id] uniqueidentifier NOT NULL,
    [ClaimId] uniqueidentifier NOT NULL,
    [DocumentType] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [StorageReference] nvarchar(max) NOT NULL,
    [DocumentHash] nvarchar(max) NOT NULL,
    [UploadedAtUtc] datetime2 NOT NULL,
    [UploadedBy] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_claim_documents] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_claim_documents_insurance_claims_ClaimId] FOREIGN KEY ([ClaimId]) REFERENCES [sovereign].[insurance_claims] ([Id])
);

IF OBJECT_ID(N'sovereign.claim_payments', N'U') IS NULL
CREATE TABLE [sovereign].[claim_payments] (
    [Id] uniqueidentifier NOT NULL,
    [ClaimId] uniqueidentifier NOT NULL,
    [PaymentNumber] nvarchar(max) NOT NULL,
    [Amount] decimal(18,2) NOT NULL,
    [Currency] nvarchar(max) NOT NULL,
    [PaymentMethod] nvarchar(max) NOT NULL,
    [PaymentReference] nvarchar(max) NOT NULL,
    [PaidAtUtc] datetime2 NOT NULL,
    [PaidBy] nvarchar(max) NOT NULL,
    [FundedFromTier] int NULL,
    [PaymentHash] nvarchar(max) NOT NULL,
    CONSTRAINT [PK_claim_payments] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_claim_payments_insurance_claims_ClaimId] FOREIGN KEY ([ClaimId]) REFERENCES [sovereign].[insurance_claims] ([Id])
);

IF OBJECT_ID(N'sovereign.coverage_conditions', N'U') IS NULL
CREATE TABLE [sovereign].[coverage_conditions] (
    [Id] uniqueidentifier NOT NULL,
    [CoverageId] uniqueidentifier NOT NULL,
    [ConditionCode] nvarchar(max) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [Requirement] nvarchar(max) NOT NULL,
    [IsMandatory] bit NOT NULL,
    CONSTRAINT [PK_coverage_conditions] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_coverage_conditions_insurance_coverages_CoverageId] FOREIGN KEY ([CoverageId]) REFERENCES [sovereign].[insurance_coverages] ([Id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_accreditation_reviews_AccreditationId' AND object_id = OBJECT_ID(N'sovereign.accreditation_reviews'))
CREATE INDEX [IX_accreditation_reviews_AccreditationId] ON [sovereign].[accreditation_reviews] ([AccreditationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_affected_creditors_ResolutionActionId' AND object_id = OBJECT_ID(N'sovereign.affected_creditors'))
CREATE INDEX [IX_affected_creditors_ResolutionActionId] ON [sovereign].[affected_creditors] ([ResolutionActionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_agreement_signatures_AgreementId' AND object_id = OBJECT_ID(N'sovereign.agreement_signatures'))
CREATE INDEX [IX_agreement_signatures_AgreementId] ON [sovereign].[agreement_signatures] ([AgreementId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_arbitration_courts_Code' AND object_id = OBJECT_ID(N'sovereign.arbitration_courts'))
CREATE UNIQUE INDEX [IX_arbitration_courts_Code] ON [sovereign].[arbitration_courts] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_arbitration_rulings_ArbitrationCourtId' AND object_id = OBJECT_ID(N'sovereign.arbitration_rulings'))
CREATE INDEX [IX_arbitration_rulings_ArbitrationCourtId] ON [sovereign].[arbitration_rulings] ([ArbitrationCourtId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_arbitration_rulings_DisputeId' AND object_id = OBJECT_ID(N'sovereign.arbitration_rulings'))
CREATE INDEX [IX_arbitration_rulings_DisputeId] ON [sovereign].[arbitration_rulings] ([DisputeId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_arbitration_rulings_IssuedAtUtc' AND object_id = OBJECT_ID(N'sovereign.arbitration_rulings'))
CREATE INDEX [IX_arbitration_rulings_IssuedAtUtc] ON [sovereign].[arbitration_rulings] ([IssuedAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_arbitration_rulings_RulingNumber' AND object_id = OBJECT_ID(N'sovereign.arbitration_rulings'))
CREATE UNIQUE INDEX [IX_arbitration_rulings_RulingNumber] ON [sovereign].[arbitration_rulings] ([RulingNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_arbitrators_ArbitrationCourtId' AND object_id = OBJECT_ID(N'sovereign.arbitrators'))
CREATE INDEX [IX_arbitrators_ArbitrationCourtId] ON [sovereign].[arbitrators] ([ArbitrationCourtId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_arbitrators_ArbitratorNumber' AND object_id = OBJECT_ID(N'sovereign.arbitrators'))
CREATE UNIQUE INDEX [IX_arbitrators_ArbitratorNumber] ON [sovereign].[arbitrators] ([ArbitratorNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_asset_valuations_AssetId' AND object_id = OBJECT_ID(N'sovereign.asset_valuations'))
CREATE INDEX [IX_asset_valuations_AssetId] ON [sovereign].[asset_valuations] ([AssetId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_authorities_Code' AND object_id = OBJECT_ID(N'sovereign.audit_authorities'))
CREATE UNIQUE INDEX [IX_audit_authorities_Code] ON [sovereign].[audit_authorities] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_engagements_AuditAuthorityId' AND object_id = OBJECT_ID(N'sovereign.audit_engagements'))
CREATE INDEX [IX_audit_engagements_AuditAuthorityId] ON [sovereign].[audit_engagements] ([AuditAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_engagements_AuditeeId' AND object_id = OBJECT_ID(N'sovereign.audit_engagements'))
CREATE INDEX [IX_audit_engagements_AuditeeId] ON [sovereign].[audit_engagements] ([AuditeeId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_engagements_AuditType' AND object_id = OBJECT_ID(N'sovereign.audit_engagements'))
CREATE INDEX [IX_audit_engagements_AuditType] ON [sovereign].[audit_engagements] ([AuditType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_engagements_EngagementNumber' AND object_id = OBJECT_ID(N'sovereign.audit_engagements'))
CREATE UNIQUE INDEX [IX_audit_engagements_EngagementNumber] ON [sovereign].[audit_engagements] ([EngagementNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_evidences_EngagementId' AND object_id = OBJECT_ID(N'sovereign.audit_evidences'))
CREATE INDEX [IX_audit_evidences_EngagementId] ON [sovereign].[audit_evidences] ([EngagementId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_evidences_ForensicInvestigationId' AND object_id = OBJECT_ID(N'sovereign.audit_evidences'))
CREATE INDEX [IX_audit_evidences_ForensicInvestigationId] ON [sovereign].[audit_evidences] ([ForensicInvestigationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_findings_EngagementId' AND object_id = OBJECT_ID(N'sovereign.audit_findings'))
CREATE INDEX [IX_audit_findings_EngagementId] ON [sovereign].[audit_findings] ([EngagementId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_reports_AuditAuthorityId' AND object_id = OBJECT_ID(N'sovereign.audit_reports'))
CREATE INDEX [IX_audit_reports_AuditAuthorityId] ON [sovereign].[audit_reports] ([AuditAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_reports_IsPublished' AND object_id = OBJECT_ID(N'sovereign.audit_reports'))
CREATE INDEX [IX_audit_reports_IsPublished] ON [sovereign].[audit_reports] ([IsPublished]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_reports_PublishedAtUtc' AND object_id = OBJECT_ID(N'sovereign.audit_reports'))
CREATE INDEX [IX_audit_reports_PublishedAtUtc] ON [sovereign].[audit_reports] ([PublishedAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_reports_ReportNumber' AND object_id = OBJECT_ID(N'sovereign.audit_reports'))
CREATE UNIQUE INDEX [IX_audit_reports_ReportNumber] ON [sovereign].[audit_reports] ([ReportNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_audit_team_members_EngagementId' AND object_id = OBJECT_ID(N'sovereign.audit_team_members'))
CREATE INDEX [IX_audit_team_members_EngagementId] ON [sovereign].[audit_team_members] ([EngagementId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_auditor_accreditations_AccreditationNumber' AND object_id = OBJECT_ID(N'sovereign.auditor_accreditations'))
CREATE UNIQUE INDEX [IX_auditor_accreditations_AccreditationNumber] ON [sovereign].[auditor_accreditations] ([AccreditationNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_auditor_accreditations_StandardsAuthorityId' AND object_id = OBJECT_ID(N'sovereign.auditor_accreditations'))
CREATE INDEX [IX_auditor_accreditations_StandardsAuthorityId] ON [sovereign].[auditor_accreditations] ([StandardsAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficial_ownerships_BeneficialOwnerId' AND object_id = OBJECT_ID(N'sovereign.beneficial_ownerships'))
CREATE INDEX [IX_beneficial_ownerships_BeneficialOwnerId] ON [sovereign].[beneficial_ownerships] ([BeneficialOwnerId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficial_ownerships_CustodialTrustId' AND object_id = OBJECT_ID(N'sovereign.beneficial_ownerships'))
CREATE INDEX [IX_beneficial_ownerships_CustodialTrustId] ON [sovereign].[beneficial_ownerships] ([CustodialTrustId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficial_ownerships_LegalOwnerId' AND object_id = OBJECT_ID(N'sovereign.beneficial_ownerships'))
CREATE INDEX [IX_beneficial_ownerships_LegalOwnerId] ON [sovereign].[beneficial_ownerships] ([LegalOwnerId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_beneficial_ownerships_OwnershipNumber' AND object_id = OBJECT_ID(N'sovereign.beneficial_ownerships'))
CREATE UNIQUE INDEX [IX_beneficial_ownerships_OwnershipNumber] ON [sovereign].[beneficial_ownerships] ([OwnershipNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_budget_line_items_BudgetId' AND object_id = OBJECT_ID(N'sovereign.budget_line_items'))
CREATE INDEX [IX_budget_line_items_BudgetId] ON [sovereign].[budget_line_items] ([BudgetId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_budget_transfers_SourceBudgetId' AND object_id = OBJECT_ID(N'sovereign.budget_transfers'))
CREATE INDEX [IX_budget_transfers_SourceBudgetId] ON [sovereign].[budget_transfers] ([SourceBudgetId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_budgets_BudgetCode' AND object_id = OBJECT_ID(N'sovereign.budgets'))
CREATE UNIQUE INDEX [IX_budgets_BudgetCode] ON [sovereign].[budgets] ([BudgetCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_budgets_Category' AND object_id = OBJECT_ID(N'sovereign.budgets'))
CREATE INDEX [IX_budgets_Category] ON [sovereign].[budgets] ([Category]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_budgets_FiscalYearStart' AND object_id = OBJECT_ID(N'sovereign.budgets'))
CREATE INDEX [IX_budgets_FiscalYearStart] ON [sovereign].[budgets] ([FiscalYearStart]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_budgets_TreasuryId' AND object_id = OBJECT_ID(N'sovereign.budgets'))
CREATE INDEX [IX_budgets_TreasuryId] ON [sovereign].[budgets] ([TreasuryId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_capital_rules_RuleCode' AND object_id = OBJECT_ID(N'sovereign.capital_rules'))
CREATE UNIQUE INDEX [IX_capital_rules_RuleCode] ON [sovereign].[capital_rules] ([RuleCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_central_banks_Code' AND object_id = OBJECT_ID(N'sovereign.central_banks'))
CREATE UNIQUE INDEX [IX_central_banks_Code] ON [sovereign].[central_banks] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_certification_audits_CertificationId' AND object_id = OBJECT_ID(N'sovereign.certification_audits'))
CREATE INDEX [IX_certification_audits_CertificationId] ON [sovereign].[certification_audits] ([CertificationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_certification_conditions_CertificationId' AND object_id = OBJECT_ID(N'sovereign.certification_conditions'))
CREATE INDEX [IX_certification_conditions_CertificationId] ON [sovereign].[certification_conditions] ([CertificationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_certifications_CertificationNumber' AND object_id = OBJECT_ID(N'sovereign.certifications'))
CREATE UNIQUE INDEX [IX_certifications_CertificationNumber] ON [sovereign].[certifications] ([CertificationNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_certifications_CertifiedEntityId' AND object_id = OBJECT_ID(N'sovereign.certifications'))
CREATE INDEX [IX_certifications_CertifiedEntityId] ON [sovereign].[certifications] ([CertifiedEntityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_certifications_ExpiryDateUtc' AND object_id = OBJECT_ID(N'sovereign.certifications'))
CREATE INDEX [IX_certifications_ExpiryDateUtc] ON [sovereign].[certifications] ([ExpiryDateUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_certifications_StandardsAuthorityId' AND object_id = OBJECT_ID(N'sovereign.certifications'))
CREATE INDEX [IX_certifications_StandardsAuthorityId] ON [sovereign].[certifications] ([StandardsAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_certifications_Status' AND object_id = OBJECT_ID(N'sovereign.certifications'))
CREATE INDEX [IX_certifications_Status] ON [sovereign].[certifications] ([Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_chamber_members_ChamberId' AND object_id = OBJECT_ID(N'sovereign.chamber_members'))
CREATE INDEX [IX_chamber_members_ChamberId] ON [sovereign].[chamber_members] ([ChamberId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_chamber_votes_ChamberId' AND object_id = OBJECT_ID(N'sovereign.chamber_votes'))
CREATE INDEX [IX_chamber_votes_ChamberId] ON [sovereign].[chamber_votes] ([ChamberId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_chamber_votes_ProposalId' AND object_id = OBJECT_ID(N'sovereign.chamber_votes'))
CREATE INDEX [IX_chamber_votes_ProposalId] ON [sovereign].[chamber_votes] ([ProposalId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_chambers_DaoId' AND object_id = OBJECT_ID(N'sovereign.chambers'))
CREATE INDEX [IX_chambers_DaoId] ON [sovereign].[chambers] ([DaoId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_claim_documents_ClaimId' AND object_id = OBJECT_ID(N'sovereign.claim_documents'))
CREATE INDEX [IX_claim_documents_ClaimId] ON [sovereign].[claim_documents] ([ClaimId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_claim_payments_ClaimId' AND object_id = OBJECT_ID(N'sovereign.claim_payments'))
CREATE INDEX [IX_claim_payments_ClaimId] ON [sovereign].[claim_payments] ([ClaimId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_commonwealth_reserves_Code' AND object_id = OBJECT_ID(N'sovereign.commonwealth_reserves'))
CREATE UNIQUE INDEX [IX_commonwealth_reserves_Code] ON [sovereign].[commonwealth_reserves] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_conformity_assessments_AssessedEntityId' AND object_id = OBJECT_ID(N'sovereign.conformity_assessments'))
CREATE INDEX [IX_conformity_assessments_AssessedEntityId] ON [sovereign].[conformity_assessments] ([AssessedEntityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_conformity_assessments_AssessmentNumber' AND object_id = OBJECT_ID(N'sovereign.conformity_assessments'))
CREATE UNIQUE INDEX [IX_conformity_assessments_AssessmentNumber] ON [sovereign].[conformity_assessments] ([AssessmentNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_conformity_assessments_IsConformant' AND object_id = OBJECT_ID(N'sovereign.conformity_assessments'))
CREATE INDEX [IX_conformity_assessments_IsConformant] ON [sovereign].[conformity_assessments] ([IsConformant]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_conformity_assessments_StandardsAuthorityId' AND object_id = OBJECT_ID(N'sovereign.conformity_assessments'))
CREATE INDEX [IX_conformity_assessments_StandardsAuthorityId] ON [sovereign].[conformity_assessments] ([StandardsAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_constitutional_events_DaoId' AND object_id = OBJECT_ID(N'sovereign.constitutional_events'))
CREATE INDEX [IX_constitutional_events_DaoId] ON [sovereign].[constitutional_events] ([DaoId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_constitutional_events_DetectedAtUtc' AND object_id = OBJECT_ID(N'sovereign.constitutional_events'))
CREATE INDEX [IX_constitutional_events_DetectedAtUtc] ON [sovereign].[constitutional_events] ([DetectedAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_constitutional_events_EventNumber' AND object_id = OBJECT_ID(N'sovereign.constitutional_events'))
CREATE UNIQUE INDEX [IX_constitutional_events_EventNumber] ON [sovereign].[constitutional_events] ([EventNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_constitutional_events_EventType' AND object_id = OBJECT_ID(N'sovereign.constitutional_events'))
CREATE INDEX [IX_constitutional_events_EventType] ON [sovereign].[constitutional_events] ([EventType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_constitutional_events_IsActive' AND object_id = OBJECT_ID(N'sovereign.constitutional_events'))
CREATE INDEX [IX_constitutional_events_IsActive] ON [sovereign].[constitutional_events] ([IsActive]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_correspondent_relationships_RelationshipCode' AND object_id = OBJECT_ID(N'sovereign.correspondent_relationships'))
CREATE UNIQUE INDEX [IX_correspondent_relationships_RelationshipCode] ON [sovereign].[correspondent_relationships] ([RelationshipCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_coverage_conditions_CoverageId' AND object_id = OBJECT_ID(N'sovereign.coverage_conditions'))
CREATE INDEX [IX_coverage_conditions_CoverageId] ON [sovereign].[coverage_conditions] ([CoverageId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_custodial_trusts_Code' AND object_id = OBJECT_ID(N'sovereign.custodial_trusts'))
CREATE UNIQUE INDEX [IX_custodial_trusts_Code] ON [sovereign].[custodial_trusts] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_default_waterfalls_InsuranceFundId' AND object_id = OBJECT_ID(N'sovereign.default_waterfalls'))
CREATE INDEX [IX_default_waterfalls_InsuranceFundId] ON [sovereign].[default_waterfalls] ([InsuranceFundId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_default_waterfalls_WaterfallCode' AND object_id = OBJECT_ID(N'sovereign.default_waterfalls'))
CREATE UNIQUE INDEX [IX_default_waterfalls_WaterfallCode] ON [sovereign].[default_waterfalls] ([WaterfallCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_dispute_documents_DisputeId' AND object_id = OBJECT_ID(N'sovereign.dispute_documents'))
CREATE INDEX [IX_dispute_documents_DisputeId] ON [sovereign].[dispute_documents] ([DisputeId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_dispute_hearings_DisputeId' AND object_id = OBJECT_ID(N'sovereign.dispute_hearings'))
CREATE INDEX [IX_dispute_hearings_DisputeId] ON [sovereign].[dispute_hearings] ([DisputeId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_dispute_submissions_DisputeId' AND object_id = OBJECT_ID(N'sovereign.dispute_submissions'))
CREATE INDEX [IX_dispute_submissions_DisputeId] ON [sovereign].[dispute_submissions] ([DisputeId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_disputes_ArbitrationCourtId' AND object_id = OBJECT_ID(N'sovereign.disputes'))
CREATE INDEX [IX_disputes_ArbitrationCourtId] ON [sovereign].[disputes] ([ArbitrationCourtId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_disputes_CaseNumber' AND object_id = OBJECT_ID(N'sovereign.disputes'))
CREATE UNIQUE INDEX [IX_disputes_CaseNumber] ON [sovereign].[disputes] ([CaseNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_disputes_ClaimantId' AND object_id = OBJECT_ID(N'sovereign.disputes'))
CREATE INDEX [IX_disputes_ClaimantId] ON [sovereign].[disputes] ([ClaimantId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_disputes_FiledAtUtc' AND object_id = OBJECT_ID(N'sovereign.disputes'))
CREATE INDEX [IX_disputes_FiledAtUtc] ON [sovereign].[disputes] ([FiledAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_disputes_RespondentId' AND object_id = OBJECT_ID(N'sovereign.disputes'))
CREATE INDEX [IX_disputes_RespondentId] ON [sovereign].[disputes] ([RespondentId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_disputes_Status' AND object_id = OBJECT_ID(N'sovereign.disputes'))
CREATE INDEX [IX_disputes_Status] ON [sovereign].[disputes] ([Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_disputes_Type' AND object_id = OBJECT_ID(N'sovereign.disputes'))
CREATE INDEX [IX_disputes_Type] ON [sovereign].[disputes] ([Type]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_emergency_frameworks_DaoId' AND object_id = OBJECT_ID(N'sovereign.emergency_frameworks'))
CREATE INDEX [IX_emergency_frameworks_DaoId] ON [sovereign].[emergency_frameworks] ([DaoId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_enforcement_actions_ActionNumber' AND object_id = OBJECT_ID(N'sovereign.enforcement_actions'))
CREATE UNIQUE INDEX [IX_enforcement_actions_ActionNumber] ON [sovereign].[enforcement_actions] ([ActionNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_enforcement_actions_IsExecuted' AND object_id = OBJECT_ID(N'sovereign.enforcement_actions'))
CREATE INDEX [IX_enforcement_actions_IsExecuted] ON [sovereign].[enforcement_actions] ([IsExecuted]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_enforcement_actions_RulingId' AND object_id = OBJECT_ID(N'sovereign.enforcement_actions'))
CREATE INDEX [IX_enforcement_actions_RulingId] ON [sovereign].[enforcement_actions] ([RulingId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_enforcement_actions_TargetEntityId' AND object_id = OBJECT_ID(N'sovereign.enforcement_actions'))
CREATE INDEX [IX_enforcement_actions_TargetEntityId] ON [sovereign].[enforcement_actions] ([TargetEntityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_access_requests_InvestigationId' AND object_id = OBJECT_ID(N'sovereign.forensic_access_requests'))
CREATE INDEX [IX_forensic_access_requests_InvestigationId] ON [sovereign].[forensic_access_requests] ([InvestigationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_investigations_AuditAuthorityId' AND object_id = OBJECT_ID(N'sovereign.forensic_investigations'))
CREATE INDEX [IX_forensic_investigations_AuditAuthorityId] ON [sovereign].[forensic_investigations] ([AuditAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_investigations_InvestigationNumber' AND object_id = OBJECT_ID(N'sovereign.forensic_investigations'))
CREATE UNIQUE INDEX [IX_forensic_investigations_InvestigationNumber] ON [sovereign].[forensic_investigations] ([InvestigationNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_investigations_IsCompleted' AND object_id = OBJECT_ID(N'sovereign.forensic_investigations'))
CREATE INDEX [IX_forensic_investigations_IsCompleted] ON [sovereign].[forensic_investigations] ([IsCompleted]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_forensic_investigations_SubjectId' AND object_id = OBJECT_ID(N'sovereign.forensic_investigations'))
CREATE INDEX [IX_forensic_investigations_SubjectId] ON [sovereign].[forensic_investigations] ([SubjectId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_audits_AuditAuthorityId' AND object_id = OBJECT_ID(N'sovereign.governance_audits'))
CREATE INDEX [IX_governance_audits_AuditAuthorityId] ON [sovereign].[governance_audits] ([AuditAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_audits_AuditNumber' AND object_id = OBJECT_ID(N'sovereign.governance_audits'))
CREATE UNIQUE INDEX [IX_governance_audits_AuditNumber] ON [sovereign].[governance_audits] ([AuditNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_controls_GovernanceAuditId' AND object_id = OBJECT_ID(N'sovereign.governance_controls'))
CREATE INDEX [IX_governance_controls_GovernanceAuditId] ON [sovereign].[governance_controls] ([GovernanceAuditId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_proposals_DaoId' AND object_id = OBJECT_ID(N'sovereign.governance_proposals'))
CREATE INDEX [IX_governance_proposals_DaoId] ON [sovereign].[governance_proposals] ([DaoId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_proposals_ProposalNumber' AND object_id = OBJECT_ID(N'sovereign.governance_proposals'))
CREATE UNIQUE INDEX [IX_governance_proposals_ProposalNumber] ON [sovereign].[governance_proposals] ([ProposalNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_proposals_SponsorId' AND object_id = OBJECT_ID(N'sovereign.governance_proposals'))
CREATE INDEX [IX_governance_proposals_SponsorId] ON [sovereign].[governance_proposals] ([SponsorId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_proposals_Status' AND object_id = OBJECT_ID(N'sovereign.governance_proposals'))
CREATE INDEX [IX_governance_proposals_Status] ON [sovereign].[governance_proposals] ([Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_governance_proposals_SubmittedAtUtc' AND object_id = OBJECT_ID(N'sovereign.governance_proposals'))
CREATE INDEX [IX_governance_proposals_SubmittedAtUtc] ON [sovereign].[governance_proposals] ([SubmittedAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_guarantee_events_GuaranteeId' AND object_id = OBJECT_ID(N'sovereign.guarantee_events'))
CREATE INDEX [IX_guarantee_events_GuaranteeId] ON [sovereign].[guarantee_events] ([GuaranteeId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_claims_ClaimantId' AND object_id = OBJECT_ID(N'sovereign.insurance_claims'))
CREATE INDEX [IX_insurance_claims_ClaimantId] ON [sovereign].[insurance_claims] ([ClaimantId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_claims_ClaimNumber' AND object_id = OBJECT_ID(N'sovereign.insurance_claims'))
CREATE UNIQUE INDEX [IX_insurance_claims_ClaimNumber] ON [sovereign].[insurance_claims] ([ClaimNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_claims_ClaimStatus' AND object_id = OBJECT_ID(N'sovereign.insurance_claims'))
CREATE INDEX [IX_insurance_claims_ClaimStatus] ON [sovereign].[insurance_claims] ([ClaimStatus]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_claims_FiledAtUtc' AND object_id = OBJECT_ID(N'sovereign.insurance_claims'))
CREATE INDEX [IX_insurance_claims_FiledAtUtc] ON [sovereign].[insurance_claims] ([FiledAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_claims_InsuranceFundId' AND object_id = OBJECT_ID(N'sovereign.insurance_claims'))
CREATE INDEX [IX_insurance_claims_InsuranceFundId] ON [sovereign].[insurance_claims] ([InsuranceFundId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_contributions_ContributionNumber' AND object_id = OBJECT_ID(N'sovereign.insurance_contributions'))
CREATE UNIQUE INDEX [IX_insurance_contributions_ContributionNumber] ON [sovereign].[insurance_contributions] ([ContributionNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_contributions_InsuranceFundId' AND object_id = OBJECT_ID(N'sovereign.insurance_contributions'))
CREATE INDEX [IX_insurance_contributions_InsuranceFundId] ON [sovereign].[insurance_contributions] ([InsuranceFundId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_coverages_CoverageCode' AND object_id = OBJECT_ID(N'sovereign.insurance_coverages'))
CREATE UNIQUE INDEX [IX_insurance_coverages_CoverageCode] ON [sovereign].[insurance_coverages] ([CoverageCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_insurance_coverages_InsuranceFundId' AND object_id = OBJECT_ID(N'sovereign.insurance_coverages'))
CREATE INDEX [IX_insurance_coverages_InsuranceFundId] ON [sovereign].[insurance_coverages] ([InsuranceFundId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_license_conditions_LicenseId' AND object_id = OBJECT_ID(N'sovereign.license_conditions'))
CREATE INDEX [IX_license_conditions_LicenseId] ON [sovereign].[license_conditions] ([LicenseId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_license_reviews_LicenseId' AND object_id = OBJECT_ID(N'sovereign.license_reviews'))
CREATE INDEX [IX_license_reviews_LicenseId] ON [sovereign].[license_reviews] ([LicenseId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_licenses_CentralBankId' AND object_id = OBJECT_ID(N'sovereign.licenses'))
CREATE INDEX [IX_licenses_CentralBankId] ON [sovereign].[licenses] ([CentralBankId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_licenses_ExpiryDateUtc' AND object_id = OBJECT_ID(N'sovereign.licenses'))
CREATE INDEX [IX_licenses_ExpiryDateUtc] ON [sovereign].[licenses] ([ExpiryDateUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_licenses_LicenseeId' AND object_id = OBJECT_ID(N'sovereign.licenses'))
CREATE INDEX [IX_licenses_LicenseeId] ON [sovereign].[licenses] ([LicenseeId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_licenses_LicenseNumber' AND object_id = OBJECT_ID(N'sovereign.licenses'))
CREATE UNIQUE INDEX [IX_licenses_LicenseNumber] ON [sovereign].[licenses] ([LicenseNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_licenses_Status' AND object_id = OBJECT_ID(N'sovereign.licenses'))
CREATE INDEX [IX_licenses_Status] ON [sovereign].[licenses] ([Status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_liquidity_backstop_drawdowns_DrawdownNumber' AND object_id = OBJECT_ID(N'sovereign.liquidity_backstop_drawdowns'))
CREATE UNIQUE INDEX [IX_liquidity_backstop_drawdowns_DrawdownNumber] ON [sovereign].[liquidity_backstop_drawdowns] ([DrawdownNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_liquidity_backstop_drawdowns_ReserveId' AND object_id = OBJECT_ID(N'sovereign.liquidity_backstop_drawdowns'))
CREATE INDEX [IX_liquidity_backstop_drawdowns_ReserveId] ON [sovereign].[liquidity_backstop_drawdowns] ([ReserveId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_lolr_drawdowns_FacilityId' AND object_id = OBJECT_ID(N'sovereign.lolr_drawdowns'))
CREATE INDEX [IX_lolr_drawdowns_FacilityId] ON [sovereign].[lolr_drawdowns] ([FacilityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_lolr_facilities_CentralBankId' AND object_id = OBJECT_ID(N'sovereign.lolr_facilities'))
CREATE INDEX [IX_lolr_facilities_CentralBankId] ON [sovereign].[lolr_facilities] ([CentralBankId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_lolr_facilities_FacilityNumber' AND object_id = OBJECT_ID(N'sovereign.lolr_facilities'))
CREATE UNIQUE INDEX [IX_lolr_facilities_FacilityNumber] ON [sovereign].[lolr_facilities] ([FacilityNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_lolr_repayments_FacilityId' AND object_id = OBJECT_ID(N'sovereign.lolr_repayments'))
CREATE INDEX [IX_lolr_repayments_FacilityId] ON [sovereign].[lolr_repayments] ([FacilityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_member_accounts_MemberId' AND object_id = OBJECT_ID(N'sovereign.member_accounts'))
CREATE INDEX [IX_member_accounts_MemberId] ON [sovereign].[member_accounts] ([MemberId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_member_contacts_MemberId' AND object_id = OBJECT_ID(N'sovereign.member_contacts'))
CREATE INDEX [IX_member_contacts_MemberId] ON [sovereign].[member_contacts] ([MemberId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_monetary_policy_decisions_CentralBankId' AND object_id = OBJECT_ID(N'sovereign.monetary_policy_decisions'))
CREATE INDEX [IX_monetary_policy_decisions_CentralBankId] ON [sovereign].[monetary_policy_decisions] ([CentralBankId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_monetary_policy_decisions_DecisionNumber' AND object_id = OBJECT_ID(N'sovereign.monetary_policy_decisions'))
CREATE UNIQUE INDEX [IX_monetary_policy_decisions_DecisionNumber] ON [sovereign].[monetary_policy_decisions] ([DecisionNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_agreements_AgreementNumber' AND object_id = OBJECT_ID(N'sovereign.network_agreements'))
CREATE UNIQUE INDEX [IX_network_agreements_AgreementNumber] ON [sovereign].[network_agreements] ([AgreementNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_agreements_NetworkId' AND object_id = OBJECT_ID(N'sovereign.network_agreements'))
CREATE INDEX [IX_network_agreements_NetworkId] ON [sovereign].[network_agreements] ([NetworkId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_members_JoinedAtUtc' AND object_id = OBJECT_ID(N'sovereign.network_members'))
CREATE INDEX [IX_network_members_JoinedAtUtc] ON [sovereign].[network_members] ([JoinedAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_members_MemberCode' AND object_id = OBJECT_ID(N'sovereign.network_members'))
CREATE UNIQUE INDEX [IX_network_members_MemberCode] ON [sovereign].[network_members] ([MemberCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_members_MemberType' AND object_id = OBJECT_ID(N'sovereign.network_members'))
CREATE INDEX [IX_network_members_MemberType] ON [sovereign].[network_members] ([MemberType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_members_NetworkId' AND object_id = OBJECT_ID(N'sovereign.network_members'))
CREATE INDEX [IX_network_members_NetworkId] ON [sovereign].[network_members] ([NetworkId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_services_NetworkId' AND object_id = OBJECT_ID(N'sovereign.network_services'))
CREATE INDEX [IX_network_services_NetworkId] ON [sovereign].[network_services] ([NetworkId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_services_ServiceCode' AND object_id = OBJECT_ID(N'sovereign.network_services'))
CREATE UNIQUE INDEX [IX_network_services_ServiceCode] ON [sovereign].[network_services] ([ServiceCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_settlements_NetworkId' AND object_id = OBJECT_ID(N'sovereign.network_settlements'))
CREATE INDEX [IX_network_settlements_NetworkId] ON [sovereign].[network_settlements] ([NetworkId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_settlements_SettlementDateUtc' AND object_id = OBJECT_ID(N'sovereign.network_settlements'))
CREATE INDEX [IX_network_settlements_SettlementDateUtc] ON [sovereign].[network_settlements] ([SettlementDateUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_settlements_SettlementNumber' AND object_id = OBJECT_ID(N'sovereign.network_settlements'))
CREATE UNIQUE INDEX [IX_network_settlements_SettlementNumber] ON [sovereign].[network_settlements] ([SettlementNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_network_settlements_SettlementStatus' AND object_id = OBJECT_ID(N'sovereign.network_settlements'))
CREATE INDEX [IX_network_settlements_SettlementStatus] ON [sovereign].[network_settlements] ([SettlementStatus]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_payout_automation_rules_RuleCode' AND object_id = OBJECT_ID(N'sovereign.payout_automation_rules'))
CREATE UNIQUE INDEX [IX_payout_automation_rules_RuleCode] ON [sovereign].[payout_automation_rules] ([RuleCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_peoples_bank_networks_Code' AND object_id = OBJECT_ID(N'sovereign.peoples_bank_networks'))
CREATE UNIQUE INDEX [IX_peoples_bank_networks_Code] ON [sovereign].[peoples_bank_networks] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_proof_of_reserves_AttestationDateUtc' AND object_id = OBJECT_ID(N'sovereign.proof_of_reserves'))
CREATE INDEX [IX_proof_of_reserves_AttestationDateUtc] ON [sovereign].[proof_of_reserves] ([AttestationDateUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_proof_of_reserves_AttestationNumber' AND object_id = OBJECT_ID(N'sovereign.proof_of_reserves'))
CREATE UNIQUE INDEX [IX_proof_of_reserves_AttestationNumber] ON [sovereign].[proof_of_reserves] ([AttestationNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_proof_of_reserves_IsPublished' AND object_id = OBJECT_ID(N'sovereign.proof_of_reserves'))
CREATE INDEX [IX_proof_of_reserves_IsPublished] ON [sovereign].[proof_of_reserves] ([IsPublished]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_proof_of_reserves_ReserveId' AND object_id = OBJECT_ID(N'sovereign.proof_of_reserves'))
CREATE INDEX [IX_proof_of_reserves_ReserveId] ON [sovereign].[proof_of_reserves] ([ReserveId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_proof_of_reserves_asset_lines_ProofOfReservesId' AND object_id = OBJECT_ID(N'sovereign.proof_of_reserves_asset_lines'))
CREATE INDEX [IX_proof_of_reserves_asset_lines_ProofOfReservesId] ON [sovereign].[proof_of_reserves_asset_lines] ([ProofOfReservesId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_proposal_amendments_ProposalId' AND object_id = OBJECT_ID(N'sovereign.proposal_amendments'))
CREATE INDEX [IX_proposal_amendments_ProposalId] ON [sovereign].[proposal_amendments] ([ProposalId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rebalancing_trades_RebalancingId' AND object_id = OBJECT_ID(N'sovereign.rebalancing_trades'))
CREATE INDEX [IX_rebalancing_trades_RebalancingId] ON [sovereign].[rebalancing_trades] ([RebalancingId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rehypothecation_controls_ControlNumber' AND object_id = OBJECT_ID(N'sovereign.rehypothecation_controls'))
CREATE UNIQUE INDEX [IX_rehypothecation_controls_ControlNumber] ON [sovereign].[rehypothecation_controls] ([ControlNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rehypothecation_controls_CustodialTrustId' AND object_id = OBJECT_ID(N'sovereign.rehypothecation_controls'))
CREATE INDEX [IX_rehypothecation_controls_CustodialTrustId] ON [sovereign].[rehypothecation_controls] ([CustodialTrustId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_rehypothecation_events_RehypothecationControlId' AND object_id = OBJECT_ID(N'sovereign.rehypothecation_events'))
CREATE INDEX [IX_rehypothecation_events_RehypothecationControlId] ON [sovereign].[rehypothecation_events] ([RehypothecationControlId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_requirement_assessments_ConformityAssessmentId' AND object_id = OBJECT_ID(N'sovereign.requirement_assessments'))
CREATE INDEX [IX_requirement_assessments_ConformityAssessmentId] ON [sovereign].[requirement_assessments] ([ConformityAssessmentId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_allocations_AllocationCode' AND object_id = OBJECT_ID(N'sovereign.reserve_allocations'))
CREATE UNIQUE INDEX [IX_reserve_allocations_AllocationCode] ON [sovereign].[reserve_allocations] ([AllocationCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_allocations_TreasuryId' AND object_id = OBJECT_ID(N'sovereign.reserve_allocations'))
CREATE INDEX [IX_reserve_allocations_TreasuryId] ON [sovereign].[reserve_allocations] ([TreasuryId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_assets_AssetCode' AND object_id = OBJECT_ID(N'sovereign.reserve_assets'))
CREATE UNIQUE INDEX [IX_reserve_assets_AssetCode] ON [sovereign].[reserve_assets] ([AssetCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_assets_AssetType' AND object_id = OBJECT_ID(N'sovereign.reserve_assets'))
CREATE INDEX [IX_reserve_assets_AssetType] ON [sovereign].[reserve_assets] ([AssetType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_assets_ReserveId' AND object_id = OBJECT_ID(N'sovereign.reserve_assets'))
CREATE INDEX [IX_reserve_assets_ReserveId] ON [sovereign].[reserve_assets] ([ReserveId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_assets_ValuationCurrency' AND object_id = OBJECT_ID(N'sovereign.reserve_assets'))
CREATE INDEX [IX_reserve_assets_ValuationCurrency] ON [sovereign].[reserve_assets] ([ValuationCurrency]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_rebalancings_RebalancingNumber' AND object_id = OBJECT_ID(N'sovereign.reserve_rebalancings'))
CREATE UNIQUE INDEX [IX_reserve_rebalancings_RebalancingNumber] ON [sovereign].[reserve_rebalancings] ([RebalancingNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reserve_rebalancings_ReserveId' AND object_id = OBJECT_ID(N'sovereign.reserve_rebalancings'))
CREATE INDEX [IX_reserve_rebalancings_ReserveId] ON [sovereign].[reserve_rebalancings] ([ReserveId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_resolution_actions_ActionNumber' AND object_id = OBJECT_ID(N'sovereign.resolution_actions'))
CREATE UNIQUE INDEX [IX_resolution_actions_ActionNumber] ON [sovereign].[resolution_actions] ([ActionNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_resolution_actions_ActionType' AND object_id = OBJECT_ID(N'sovereign.resolution_actions'))
CREATE INDEX [IX_resolution_actions_ActionType] ON [sovereign].[resolution_actions] ([ActionType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_resolution_actions_CentralBankId' AND object_id = OBJECT_ID(N'sovereign.resolution_actions'))
CREATE INDEX [IX_resolution_actions_CentralBankId] ON [sovereign].[resolution_actions] ([CentralBankId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_resolution_actions_TargetEntityId' AND object_id = OBJECT_ID(N'sovereign.resolution_actions'))
CREATE INDEX [IX_resolution_actions_TargetEntityId] ON [sovereign].[resolution_actions] ([TargetEntityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_resolution_milestones_ResolutionActionId' AND object_id = OBJECT_ID(N'sovereign.resolution_milestones'))
CREATE INDEX [IX_resolution_milestones_ResolutionActionId] ON [sovereign].[resolution_milestones] ([ResolutionActionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ruling_orders_RulingId' AND object_id = OBJECT_ID(N'sovereign.ruling_orders'))
CREATE INDEX [IX_ruling_orders_RulingId] ON [sovereign].[ruling_orders] ([RulingId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_service_subscriptions_MemberBankId' AND object_id = OBJECT_ID(N'sovereign.service_subscriptions'))
CREATE INDEX [IX_service_subscriptions_MemberBankId] ON [sovereign].[service_subscriptions] ([MemberBankId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_instructions_SettlementId' AND object_id = OBJECT_ID(N'sovereign.settlement_instructions'))
CREATE INDEX [IX_settlement_instructions_SettlementId] ON [sovereign].[settlement_instructions] ([SettlementId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_settlement_positions_SettlementId' AND object_id = OBJECT_ID(N'sovereign.settlement_positions'))
CREATE INDEX [IX_settlement_positions_SettlementId] ON [sovereign].[settlement_positions] ([SettlementId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_daos_CreatedAtUtc' AND object_id = OBJECT_ID(N'sovereign.sovereign_daos'))
CREATE INDEX [IX_sovereign_daos_CreatedAtUtc] ON [sovereign].[sovereign_daos] ([CreatedAtUtc]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_daos_IsActive' AND object_id = OBJECT_ID(N'sovereign.sovereign_daos'))
CREATE INDEX [IX_sovereign_daos_IsActive] ON [sovereign].[sovereign_daos] ([IsActive]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_daos_Name' AND object_id = OBJECT_ID(N'sovereign.sovereign_daos'))
CREATE UNIQUE INDEX [IX_sovereign_daos_Name] ON [sovereign].[sovereign_daos] ([Name]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_guarantees_BeneficiaryId' AND object_id = OBJECT_ID(N'sovereign.sovereign_guarantees'))
CREATE INDEX [IX_sovereign_guarantees_BeneficiaryId] ON [sovereign].[sovereign_guarantees] ([BeneficiaryId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_guarantees_GuaranteeNumber' AND object_id = OBJECT_ID(N'sovereign.sovereign_guarantees'))
CREATE UNIQUE INDEX [IX_sovereign_guarantees_GuaranteeNumber] ON [sovereign].[sovereign_guarantees] ([GuaranteeNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_guarantees_TreasuryId' AND object_id = OBJECT_ID(N'sovereign.sovereign_guarantees'))
CREATE INDEX [IX_sovereign_guarantees_TreasuryId] ON [sovereign].[sovereign_guarantees] ([TreasuryId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_guarantees_Type' AND object_id = OBJECT_ID(N'sovereign.sovereign_guarantees'))
CREATE INDEX [IX_sovereign_guarantees_Type] ON [sovereign].[sovereign_guarantees] ([Type]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_sovereign_treasuries_Code' AND object_id = OBJECT_ID(N'sovereign.sovereign_treasuries'))
CREATE UNIQUE INDEX [IX_sovereign_treasuries_Code] ON [sovereign].[sovereign_treasuries] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_standard_requirements_StandardId' AND object_id = OBJECT_ID(N'sovereign.standard_requirements'))
CREATE INDEX [IX_standard_requirements_StandardId] ON [sovereign].[standard_requirements] ([StandardId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_standards_StandardCode' AND object_id = OBJECT_ID(N'sovereign.standards'))
CREATE UNIQUE INDEX [IX_standards_StandardCode] ON [sovereign].[standards] ([StandardCode]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_standards_StandardsAuthorityId' AND object_id = OBJECT_ID(N'sovereign.standards'))
CREATE INDEX [IX_standards_StandardsAuthorityId] ON [sovereign].[standards] ([StandardsAuthorityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_standards_authorities_Code' AND object_id = OBJECT_ID(N'sovereign.standards_authorities'))
CREATE UNIQUE INDEX [IX_standards_authorities_Code] ON [sovereign].[standards_authorities] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_supervisory_actions_ActionNumber' AND object_id = OBJECT_ID(N'sovereign.supervisory_actions'))
CREATE UNIQUE INDEX [IX_supervisory_actions_ActionNumber] ON [sovereign].[supervisory_actions] ([ActionNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_supervisory_actions_ActionType' AND object_id = OBJECT_ID(N'sovereign.supervisory_actions'))
CREATE INDEX [IX_supervisory_actions_ActionType] ON [sovereign].[supervisory_actions] ([ActionType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_supervisory_actions_CentralBankId' AND object_id = OBJECT_ID(N'sovereign.supervisory_actions'))
CREATE INDEX [IX_supervisory_actions_CentralBankId] ON [sovereign].[supervisory_actions] ([CentralBankId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_supervisory_actions_TargetEntityId' AND object_id = OBJECT_ID(N'sovereign.supervisory_actions'))
CREATE INDEX [IX_supervisory_actions_TargetEntityId] ON [sovereign].[supervisory_actions] ([TargetEntityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_supervisory_findings_SupervisoryActionId' AND object_id = OBJECT_ID(N'sovereign.supervisory_findings'))
CREATE INDEX [IX_supervisory_findings_SupervisoryActionId] ON [sovereign].[supervisory_findings] ([SupervisoryActionId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_systemic_insurance_funds_Code' AND object_id = OBJECT_ID(N'sovereign.systemic_insurance_funds'))
CREATE UNIQUE INDEX [IX_systemic_insurance_funds_Code] ON [sovereign].[systemic_insurance_funds] ([Code]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_title_encumbrances_TitleRegistrationId' AND object_id = OBJECT_ID(N'sovereign.title_encumbrances'))
CREATE INDEX [IX_title_encumbrances_TitleRegistrationId] ON [sovereign].[title_encumbrances] ([TitleRegistrationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_title_registrations_CustodialTrustId' AND object_id = OBJECT_ID(N'sovereign.title_registrations'))
CREATE INDEX [IX_title_registrations_CustodialTrustId] ON [sovereign].[title_registrations] ([CustodialTrustId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_title_registrations_IsActive' AND object_id = OBJECT_ID(N'sovereign.title_registrations'))
CREATE INDEX [IX_title_registrations_IsActive] ON [sovereign].[title_registrations] ([IsActive]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_title_registrations_LegalOwnerId' AND object_id = OBJECT_ID(N'sovereign.title_registrations'))
CREATE INDEX [IX_title_registrations_LegalOwnerId] ON [sovereign].[title_registrations] ([LegalOwnerId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_title_registrations_TitleNumber' AND object_id = OBJECT_ID(N'sovereign.title_registrations'))
CREATE UNIQUE INDEX [IX_title_registrations_TitleNumber] ON [sovereign].[title_registrations] ([TitleNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_title_registrations_TitleType' AND object_id = OBJECT_ID(N'sovereign.title_registrations'))
CREATE INDEX [IX_title_registrations_TitleType] ON [sovereign].[title_registrations] ([TitleType]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_title_transfers_TitleRegistrationId' AND object_id = OBJECT_ID(N'sovereign.title_transfers'))
CREATE INDEX [IX_title_transfers_TitleRegistrationId] ON [sovereign].[title_transfers] ([TitleRegistrationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_transactions_TransactionReference' AND object_id = OBJECT_ID(N'sovereign.treasury_transactions'))
CREATE UNIQUE INDEX [IX_treasury_transactions_TransactionReference] ON [sovereign].[treasury_transactions] ([TransactionReference]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_treasury_transactions_TreasuryId' AND object_id = OBJECT_ID(N'sovereign.treasury_transactions'))
CREATE INDEX [IX_treasury_transactions_TreasuryId] ON [sovereign].[treasury_transactions] ([TreasuryId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_attestation_lines_VaultAttestationId' AND object_id = OBJECT_ID(N'sovereign.vault_attestation_lines'))
CREATE INDEX [IX_vault_attestation_lines_VaultAttestationId] ON [sovereign].[vault_attestation_lines] ([VaultAttestationId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_attestations_AttestationNumber' AND object_id = OBJECT_ID(N'sovereign.vault_attestations'))
CREATE UNIQUE INDEX [IX_vault_attestations_AttestationNumber] ON [sovereign].[vault_attestations] ([AttestationNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_vault_attestations_CustodialTrustId' AND object_id = OBJECT_ID(N'sovereign.vault_attestations'))
CREATE INDEX [IX_vault_attestations_CustodialTrustId] ON [sovereign].[vault_attestations] ([CustodialTrustId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_waterfall_executions_ExecutionNumber' AND object_id = OBJECT_ID(N'sovereign.waterfall_executions'))
CREATE UNIQUE INDEX [IX_waterfall_executions_ExecutionNumber] ON [sovereign].[waterfall_executions] ([ExecutionNumber]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_waterfall_executions_TriggerEntityId' AND object_id = OBJECT_ID(N'sovereign.waterfall_executions'))
CREATE INDEX [IX_waterfall_executions_TriggerEntityId] ON [sovereign].[waterfall_executions] ([TriggerEntityId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_waterfall_executions_TriggerEvent' AND object_id = OBJECT_ID(N'sovereign.waterfall_executions'))
CREATE INDEX [IX_waterfall_executions_TriggerEvent] ON [sovereign].[waterfall_executions] ([TriggerEvent]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_waterfall_tier_configs_WaterfallId' AND object_id = OBJECT_ID(N'sovereign.waterfall_tier_configs'))
CREATE INDEX [IX_waterfall_tier_configs_WaterfallId] ON [sovereign].[waterfall_tier_configs] ([WaterfallId]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_waterfall_tier_executions_WaterfallExecutionId' AND object_id = OBJECT_ID(N'sovereign.waterfall_tier_executions'))
CREATE INDEX [IX_waterfall_tier_executions_WaterfallExecutionId] ON [sovereign].[waterfall_tier_executions] ([WaterfallExecutionId]);
