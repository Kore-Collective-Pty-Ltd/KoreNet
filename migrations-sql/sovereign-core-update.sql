CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE arbitration_courts (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "ChiefArbitratorId" text NOT NULL,
        "ChiefArbitratorName" text NOT NULL,
        "ArbitrationRules" text NOT NULL,
        "ArbitrationRulesHash" text NOT NULL,
        "ArbitrationRulesVersion" integer NOT NULL,
        "IsActive" boolean NOT NULL,
        "EstablishedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_arbitration_courts" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE audit_authorities (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "ChiefAuditorId" text NOT NULL,
        "ChiefAuditorName" text NOT NULL,
        "HasUnrestrictedAccess" boolean NOT NULL,
        "CannotBeOverridden" boolean NOT NULL,
        "IsActive" boolean NOT NULL,
        "EstablishedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_audit_authorities" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE capital_rules (
        "Id" uuid NOT NULL,
        "CentralBankId" uuid NOT NULL,
        "RuleCode" character varying(64) NOT NULL,
        "RuleName" text NOT NULL,
        "Description" text NOT NULL,
        "ApplicableTo" text NOT NULL,
        "MinimumRatio" numeric NOT NULL,
        "RatioType" text NOT NULL,
        "BaselReference" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "SupersededDateUtc" timestamp with time zone,
        "RuleHash" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_capital_rules" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE central_banks (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "BaseCurrency" text NOT NULL,
        "SupportedCurrencies" text[] NOT NULL,
        "BaseInterestRate" numeric NOT NULL,
        "ReserveRequirement" numeric NOT NULL,
        "CapitalAdequacyMinimum" numeric NOT NULL,
        "IsActive" boolean NOT NULL,
        "EstablishedAtUtc" timestamp with time zone NOT NULL,
        "GovernorId" text NOT NULL,
        "GovernorName" text NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_central_banks" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE commonwealth_reserves (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "TotalReserveValue" numeric NOT NULL,
        "ValuationCurrency" text NOT NULL,
        "LastValuationUtc" timestamp with time zone NOT NULL,
        "MinimumReserveRatio" numeric NOT NULL,
        "CurrentReserveRatio" numeric NOT NULL,
        "LiquidityBackstopLimit" numeric NOT NULL,
        "IsActive" boolean NOT NULL,
        "CustodianId" text NOT NULL,
        "CustodianName" text NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_commonwealth_reserves" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE correspondent_relationships (
        "Id" uuid NOT NULL,
        "NetworkId" uuid NOT NULL,
        "RelationshipCode" character varying(64) NOT NULL,
        "PrincipalMemberId" uuid NOT NULL,
        "CorrespondentMemberId" uuid NOT NULL,
        "RelationshipType" text NOT NULL,
        "ServicesProvided" text[] NOT NULL,
        "CurrenciesSupported" text[] NOT NULL,
        "NostroAccountNumber" text,
        "VostroAccountNumber" text,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "TerminatedAtUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "RelationshipHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_correspondent_relationships" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE custodial_trusts (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "TrusteeId" text NOT NULL,
        "TrusteeName" text NOT NULL,
        "TrustDeed" text NOT NULL,
        "TrustDeedHash" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "EstablishedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_custodial_trusts" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE oversight_appointments (
        "Id" uuid NOT NULL,
        "DaoId" uuid NOT NULL,
        "ProposalId" uuid NOT NULL,
        "Position" character varying(256) NOT NULL,
        "Authority" text NOT NULL,
        "AppointeeId" text NOT NULL,
        "AppointeeName" text NOT NULL,
        "AppointedAtUtc" timestamp with time zone NOT NULL,
        "TermStartUtc" timestamp with time zone NOT NULL,
        "TermEndUtc" timestamp with time zone NOT NULL,
        "IsActive" boolean NOT NULL,
        "RemovedAtUtc" timestamp with time zone,
        "RemovalReason" text,
        "AppointmentHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        CONSTRAINT "PK_oversight_appointments" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE payout_automation_rules (
        "Id" uuid NOT NULL,
        "InsuranceFundId" uuid NOT NULL,
        "RuleCode" character varying(64) NOT NULL,
        "RuleName" text NOT NULL,
        "CoverageType" integer NOT NULL,
        "Description" text NOT NULL,
        "AutoApprovalThreshold" numeric,
        "Currency" text,
        "MaxProcessingDays" integer,
        "RequiresDualApproval" boolean NOT NULL,
        "TriggerConditions" text NOT NULL,
        "PayoutCalculation" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "RuleHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_payout_automation_rules" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE peoples_bank_networks (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "NetworkCharter" text NOT NULL,
        "NetworkCharterHash" text NOT NULL,
        "CharterVersion" integer NOT NULL,
        "TotalNetworkAssets" numeric NOT NULL,
        "TotalNetworkDeposits" numeric NOT NULL,
        "BaseCurrency" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "NetworkDirectorId" text NOT NULL,
        "NetworkDirectorName" text NOT NULL,
        "EstablishedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_peoples_bank_networks" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE sovereign_daos (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "ConstitutionHash" character varying(128) NOT NULL,
        "ConstitutionVersion" integer NOT NULL,
        "FoundedAtUtc" timestamp with time zone NOT NULL,
        "IsActive" boolean NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedBy" text NOT NULL,
        CONSTRAINT "PK_sovereign_daos" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE sovereign_treasuries (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "TotalBudget" numeric NOT NULL,
        "AllocatedBudget" numeric NOT NULL,
        "AvailableBudget" numeric NOT NULL,
        "BaseCurrency" text NOT NULL,
        "TreasuryCeiling" numeric NOT NULL,
        "CurrentDebt" numeric NOT NULL,
        "DebtCeiling" numeric NOT NULL,
        "IsActive" boolean NOT NULL,
        "TreasurerSecretaryId" text NOT NULL,
        "TreasurerSecretaryName" text NOT NULL,
        "FiscalYearStart" timestamp with time zone NOT NULL,
        "FiscalYearEnd" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_sovereign_treasuries" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE standards_authorities (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "DirectorId" text NOT NULL,
        "DirectorName" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "EstablishedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_standards_authorities" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE systemic_insurance_funds (
        "Id" uuid NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Code" character varying(16) NOT NULL,
        "LegalEntityId" text NOT NULL,
        "TotalFundValue" numeric NOT NULL,
        "AvailableFundValue" numeric NOT NULL,
        "CommittedFundValue" numeric NOT NULL,
        "PaidOutValue" numeric NOT NULL,
        "BaseCurrency" text NOT NULL,
        "TargetFundRatio" numeric NOT NULL,
        "CurrentFundRatio" numeric NOT NULL,
        "MinimumFundRatio" numeric NOT NULL,
        "IsActive" boolean NOT NULL,
        "DirectorId" text NOT NULL,
        "DirectorName" text NOT NULL,
        "EstablishedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_systemic_insurance_funds" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE waterfall_executions (
        "Id" uuid NOT NULL,
        "WaterfallId" uuid NOT NULL,
        "ClaimId" uuid,
        "ResolutionActionId" uuid,
        "ExecutionNumber" character varying(64) NOT NULL,
        "TriggerEvent" text NOT NULL,
        "TriggerEntityId" text NOT NULL,
        "TriggerEntityName" text NOT NULL,
        "TotalLoss" numeric NOT NULL,
        "Currency" text NOT NULL,
        "TotalAbsorbed" numeric NOT NULL,
        "Shortfall" numeric,
        "InitiatedAtUtc" timestamp with time zone NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "InitiatedBy" text NOT NULL,
        "ExecutionHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_waterfall_executions" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE arbitration_rulings (
        "Id" uuid NOT NULL,
        "ArbitrationCourtId" uuid NOT NULL,
        "DisputeId" uuid NOT NULL,
        "RulingNumber" character varying(64) NOT NULL,
        "RulingType" text NOT NULL,
        "IsFinal" boolean NOT NULL,
        "IsBinding" boolean NOT NULL,
        "Summary" text NOT NULL,
        "FactualFindings" text NOT NULL,
        "LegalAnalysis" text NOT NULL,
        "Decision" text NOT NULL,
        "Reasoning" text NOT NULL,
        "DispositionForClaimant" text NOT NULL,
        "DispositionForRespondent" text NOT NULL,
        "AwardedAmount" numeric,
        "AwardedCurrency" text,
        "CostsAllocation" text,
        "IssuedAtUtc" timestamp with time zone NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "AppealDeadlineUtc" timestamp with time zone,
        "ArbitratorIds" uuid[] NOT NULL,
        "PresidingArbitratorId" uuid NOT NULL,
        "IsAppealed" boolean NOT NULL,
        "AppealDisputeId" uuid,
        "RulingHash" character varying(128) NOT NULL,
        "ArbitratorSignatures" text NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_arbitration_rulings" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_arbitration_rulings_arbitration_courts_ArbitrationCourtId" FOREIGN KEY ("ArbitrationCourtId") REFERENCES arbitration_courts ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE arbitrators (
        "Id" uuid NOT NULL,
        "ArbitrationCourtId" uuid NOT NULL,
        "ArbitratorNumber" character varying(64) NOT NULL,
        "PersonId" text NOT NULL,
        "Name" text NOT NULL,
        "Title" text NOT NULL,
        "Qualifications" text[] NOT NULL,
        "Specializations" text[] NOT NULL,
        "Languages" text[] NOT NULL,
        "YearsExperience" integer NOT NULL,
        "Biography" text NOT NULL,
        "AppointedAtUtc" timestamp with time zone NOT NULL,
        "TermEndUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "IsChiefArbitrator" boolean NOT NULL,
        "DisputesAssigned" uuid[] NOT NULL,
        "ArbitratorHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_arbitrators" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_arbitrators_arbitration_courts_ArbitrationCourtId" FOREIGN KEY ("ArbitrationCourtId") REFERENCES arbitration_courts ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE disputes (
        "Id" uuid NOT NULL,
        "ArbitrationCourtId" uuid NOT NULL,
        "CaseNumber" character varying(64) NOT NULL,
        "Type" integer NOT NULL,
        "Status" integer NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "ClaimSummary" text NOT NULL,
        "ClaimantId" text NOT NULL,
        "ClaimantName" text NOT NULL,
        "ClaimantType" text NOT NULL,
        "ClaimantCounselId" text,
        "ClaimantCounselName" text,
        "RespondentId" text NOT NULL,
        "RespondentName" text NOT NULL,
        "RespondentType" text NOT NULL,
        "RespondentCounselId" text,
        "RespondentCounselName" text,
        "ClaimedAmount" numeric,
        "ClaimedCurrency" text,
        "FiledAtUtc" timestamp with time zone NOT NULL,
        "AcknowledgedAtUtc" timestamp with time zone,
        "ResponseDeadlineUtc" timestamp with time zone,
        "ResponseReceivedAtUtc" timestamp with time zone,
        "AssignedArbitratorIds" uuid[] NOT NULL,
        "PresidingArbitratorId" uuid,
        "RulingId" uuid,
        "SettledAtUtc" timestamp with time zone,
        "SettlementTerms" text,
        "DismissedAtUtc" timestamp with time zone,
        "DismissalReason" text,
        "DisputeHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_disputes" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_disputes_arbitration_courts_ArbitrationCourtId" FOREIGN KEY ("ArbitrationCourtId") REFERENCES arbitration_courts ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE audit_engagements (
        "Id" uuid NOT NULL,
        "AuditAuthorityId" uuid NOT NULL,
        "EngagementNumber" character varying(64) NOT NULL,
        "AuditType" integer NOT NULL,
        "EngagementTitle" text NOT NULL,
        "Description" text NOT NULL,
        "AuditeeId" text NOT NULL,
        "AuditeeName" text NOT NULL,
        "AuditeeType" text NOT NULL,
        "Scope" text NOT NULL,
        "Objectives" text NOT NULL,
        "Methodology" text NOT NULL,
        "PlanningStartUtc" timestamp with time zone NOT NULL,
        "FieldworkStartUtc" timestamp with time zone NOT NULL,
        "FieldworkEndUtc" timestamp with time zone NOT NULL,
        "ReportingDeadlineUtc" timestamp with time zone NOT NULL,
        "LeadAuditorId" text NOT NULL,
        "LeadAuditorName" text NOT NULL,
        "ReportId" uuid,
        "IsCompleted" boolean NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "EngagementHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_audit_engagements" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_audit_engagements_audit_authorities_AuditAuthorityId" FOREIGN KEY ("AuditAuthorityId") REFERENCES audit_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE audit_reports (
        "Id" uuid NOT NULL,
        "AuditAuthorityId" uuid NOT NULL,
        "EngagementId" uuid NOT NULL,
        "ReportNumber" character varying(64) NOT NULL,
        "Title" text NOT NULL,
        "Classification" integer NOT NULL,
        "ExecutiveSummary" text NOT NULL,
        "Scope" text NOT NULL,
        "Methodology" text NOT NULL,
        "Findings" text NOT NULL,
        "Conclusions" text NOT NULL,
        "Recommendations" text NOT NULL,
        "Opinion" text NOT NULL,
        "OpinionType" text NOT NULL,
        "ReportDateUtc" timestamp with time zone NOT NULL,
        "PeriodStartUtc" timestamp with time zone NOT NULL,
        "PeriodEndUtc" timestamp with time zone NOT NULL,
        "SignedById" text NOT NULL,
        "SignedByName" text NOT NULL,
        "SignedAtUtc" timestamp with time zone NOT NULL,
        "IsPublished" boolean NOT NULL,
        "PublishedAtUtc" timestamp with time zone,
        "PublicRepositoryReference" text,
        "ReportHash" character varying(128) NOT NULL,
        "SignatureHash" text NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_audit_reports" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_audit_reports_audit_authorities_AuditAuthorityId" FOREIGN KEY ("AuditAuthorityId") REFERENCES audit_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE forensic_investigations (
        "Id" uuid NOT NULL,
        "AuditAuthorityId" uuid NOT NULL,
        "InvestigationNumber" character varying(64) NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "Allegations" text NOT NULL,
        "SubjectId" text NOT NULL,
        "SubjectName" text NOT NULL,
        "SubjectType" text NOT NULL,
        "InitiatedAtUtc" timestamp with time zone NOT NULL,
        "InitiatedBy" text NOT NULL,
        "InitiationReason" text NOT NULL,
        "LeadInvestigatorId" text NOT NULL,
        "LeadInvestigatorName" text NOT NULL,
        "Findings" text,
        "Conclusions" text,
        "Recommendations" text,
        "IsCompleted" boolean NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "ReferredToLaw" boolean NOT NULL,
        "LawEnforcementReference" text,
        "ReferredAtUtc" timestamp with time zone,
        "InvestigationHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_forensic_investigations" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_forensic_investigations_audit_authorities_AuditAuthorityId" FOREIGN KEY ("AuditAuthorityId") REFERENCES audit_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE governance_audits (
        "Id" uuid NOT NULL,
        "AuditAuthorityId" uuid NOT NULL,
        "AuditNumber" character varying(64) NOT NULL,
        "InstitutionId" text NOT NULL,
        "InstitutionName" text NOT NULL,
        "InstitutionType" text NOT NULL,
        "Scope" text NOT NULL,
        "Objectives" text NOT NULL,
        "AuditPeriodStart" timestamp with time zone NOT NULL,
        "AuditPeriodEnd" timestamp with time zone NOT NULL,
        "OverallAssessment" text NOT NULL,
        "Findings" text NOT NULL,
        "Recommendations" text NOT NULL,
        "IsCompleted" boolean NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "ReportId" uuid,
        "AuditHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_governance_audits" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_governance_audits_audit_authorities_AuditAuthorityId" FOREIGN KEY ("AuditAuthorityId") REFERENCES audit_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE licenses (
        "Id" uuid NOT NULL,
        "CentralBankId" uuid NOT NULL,
        "LicenseNumber" character varying(64) NOT NULL,
        "Type" integer NOT NULL,
        "Status" integer NOT NULL,
        "LicenseeId" text NOT NULL,
        "LicenseeName" text NOT NULL,
        "LicenseeLegalEntityId" text NOT NULL,
        "LicenseeJurisdiction" text NOT NULL,
        "AuthorizedActivities" text[] NOT NULL,
        "Restrictions" text[] NOT NULL,
        "MinimumCapital" numeric,
        "MaximumExposure" numeric,
        "ApplicationDateUtc" timestamp with time zone NOT NULL,
        "GrantedDateUtc" timestamp with time zone,
        "EffectiveDateUtc" timestamp with time zone,
        "ExpiryDateUtc" timestamp with time zone,
        "SuspendedDateUtc" timestamp with time zone,
        "RevokedDateUtc" timestamp with time zone,
        "SuspensionReason" text,
        "RevocationReason" text,
        "LicenseHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_licenses" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_licenses_central_banks_CentralBankId" FOREIGN KEY ("CentralBankId") REFERENCES central_banks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE lolr_facilities (
        "Id" uuid NOT NULL,
        "CentralBankId" uuid NOT NULL,
        "LicenseId" uuid NOT NULL,
        "FacilityNumber" character varying(64) NOT NULL,
        "BorrowerId" text NOT NULL,
        "BorrowerName" text NOT NULL,
        "FacilityAmount" numeric NOT NULL,
        "DrawnAmount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "InterestRate" numeric NOT NULL,
        "PenaltyRate" numeric NOT NULL,
        "CollateralDescription" text NOT NULL,
        "CollateralValue" numeric NOT NULL,
        "HaircutPercentage" numeric NOT NULL,
        "GrantedAtUtc" timestamp with time zone NOT NULL,
        "MaturityDateUtc" timestamp with time zone NOT NULL,
        "RepaidAtUtc" timestamp with time zone,
        "IsEmergency" boolean NOT NULL,
        "Justification" text NOT NULL,
        "FacilityHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_lolr_facilities" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_lolr_facilities_central_banks_CentralBankId" FOREIGN KEY ("CentralBankId") REFERENCES central_banks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE monetary_policy_decisions (
        "Id" uuid NOT NULL,
        "CentralBankId" uuid NOT NULL,
        "DecisionNumber" character varying(64) NOT NULL,
        "PolicyType" text NOT NULL,
        "Description" text NOT NULL,
        "Rationale" text NOT NULL,
        "PreviousRate" numeric,
        "NewRate" numeric,
        "RateType" text,
        "DecisionDateUtc" timestamp with time zone NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "VotingMembers" text[] NOT NULL,
        "VotesInFavor" integer NOT NULL,
        "VotesAgainst" integer NOT NULL,
        "Abstentions" integer NOT NULL,
        "DecisionHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_monetary_policy_decisions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_monetary_policy_decisions_central_banks_CentralBankId" FOREIGN KEY ("CentralBankId") REFERENCES central_banks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE resolution_actions (
        "Id" uuid NOT NULL,
        "CentralBankId" uuid NOT NULL,
        "LicenseId" uuid NOT NULL,
        "ActionNumber" character varying(64) NOT NULL,
        "ActionType" integer NOT NULL,
        "TargetEntityId" text NOT NULL,
        "TargetEntityName" text NOT NULL,
        "TriggerEvent" text NOT NULL,
        "Justification" text NOT NULL,
        "ResolutionPlan" text NOT NULL,
        "EstimatedLoss" numeric,
        "RecoveryEstimate" numeric,
        "Currency" text NOT NULL,
        "InitiatedAtUtc" timestamp with time zone NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "ResolutionAuthorityId" text NOT NULL,
        "ResolutionAuthorityName" text NOT NULL,
        "ActionHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_resolution_actions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_resolution_actions_central_banks_CentralBankId" FOREIGN KEY ("CentralBankId") REFERENCES central_banks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE supervisory_actions (
        "Id" uuid NOT NULL,
        "CentralBankId" uuid NOT NULL,
        "LicenseId" uuid,
        "ActionNumber" character varying(64) NOT NULL,
        "ActionType" integer NOT NULL,
        "TargetEntityId" text NOT NULL,
        "TargetEntityName" text NOT NULL,
        "Description" text NOT NULL,
        "Findings" text NOT NULL,
        "RequiredActions" text NOT NULL,
        "InitiatedAtUtc" timestamp with time zone NOT NULL,
        "DeadlineUtc" timestamp with time zone,
        "CompletedAtUtc" timestamp with time zone,
        "SupervisorId" text NOT NULL,
        "SupervisorName" text NOT NULL,
        "IsCompliant" boolean NOT NULL,
        "ComplianceEvidence" text,
        "ActionHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_supervisory_actions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_supervisory_actions_central_banks_CentralBankId" FOREIGN KEY ("CentralBankId") REFERENCES central_banks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE liquidity_backstop_drawdowns (
        "Id" uuid NOT NULL,
        "ReserveId" uuid NOT NULL,
        "DrawdownNumber" character varying(64) NOT NULL,
        "RequestorId" text NOT NULL,
        "RequestorName" text NOT NULL,
        "RequestedAmount" numeric NOT NULL,
        "ApprovedAmount" numeric NOT NULL,
        "DisbursedAmount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "Purpose" text NOT NULL,
        "Justification" text NOT NULL,
        "RequestedAtUtc" timestamp with time zone NOT NULL,
        "ApprovedAtUtc" timestamp with time zone,
        "DisbursedAtUtc" timestamp with time zone,
        "RepaidAtUtc" timestamp with time zone,
        "ApprovedBy" text NOT NULL,
        "RejectionReason" text,
        "RepaidAmount" numeric,
        "InterestPaid" numeric,
        "IsEmergency" boolean NOT NULL,
        "RequiresDaoApproval" boolean NOT NULL,
        "DaoProposalId" uuid,
        "DrawdownHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_liquidity_backstop_drawdowns" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_liquidity_backstop_drawdowns_commonwealth_reserves_ReserveId" FOREIGN KEY ("ReserveId") REFERENCES commonwealth_reserves ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE proof_of_reserves (
        "Id" uuid NOT NULL,
        "ReserveId" uuid NOT NULL,
        "AttestationNumber" character varying(64) NOT NULL,
        "Status" integer NOT NULL,
        "TotalAssetsValue" numeric NOT NULL,
        "TotalLiabilitiesValue" numeric NOT NULL,
        "NetReserveValue" numeric NOT NULL,
        "ValuationCurrency" text NOT NULL,
        "AttestationDateUtc" timestamp with time zone NOT NULL,
        "CutoffDateUtc" timestamp with time zone NOT NULL,
        "AuditorId" text NOT NULL,
        "AuditorName" text NOT NULL,
        "AuditorLicense" text NOT NULL,
        "Methodology" text NOT NULL,
        "Scope" text NOT NULL,
        "Findings" text NOT NULL,
        "Discrepancies" text,
        "MerkleRoot" character varying(128) NOT NULL,
        "AttestationHash" character varying(128) NOT NULL,
        "AuditorSignature" text NOT NULL,
        "IsPublished" boolean NOT NULL,
        "PublishedAtUtc" timestamp with time zone,
        "PublicRepositoryReference" text,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_proof_of_reserves" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_proof_of_reserves_commonwealth_reserves_ReserveId" FOREIGN KEY ("ReserveId") REFERENCES commonwealth_reserves ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE reserve_assets (
        "Id" uuid NOT NULL,
        "ReserveId" uuid NOT NULL,
        "AssetCode" character varying(64) NOT NULL,
        "AssetName" text NOT NULL,
        "AssetType" integer NOT NULL,
        "Description" text NOT NULL,
        "Quantity" numeric NOT NULL,
        "Unit" text NOT NULL,
        "UnitValue" numeric NOT NULL,
        "TotalValue" numeric NOT NULL,
        "ValuationCurrency" text NOT NULL,
        "Isin" text,
        "Cusip" text,
        "BlockchainAddress" text,
        "BlockchainNetwork" text,
        "CustodianId" text NOT NULL,
        "CustodianName" text NOT NULL,
        "CustodianAccountReference" text NOT NULL,
        "Location" text NOT NULL,
        "Jurisdiction" text NOT NULL,
        "AcquiredAtUtc" timestamp with time zone NOT NULL,
        "AcquisitionCost" numeric NOT NULL,
        "AcquisitionCurrency" text NOT NULL,
        "LastValuationUtc" timestamp with time zone NOT NULL,
        "ValuationSource" text NOT NULL,
        "IsEncumbered" boolean NOT NULL,
        "EncumbranceDetails" text,
        "IsActive" boolean NOT NULL,
        "DisposedAtUtc" timestamp with time zone,
        "DisposalReason" text,
        "AssetHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_reserve_assets" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_reserve_assets_commonwealth_reserves_ReserveId" FOREIGN KEY ("ReserveId") REFERENCES commonwealth_reserves ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE reserve_rebalancings (
        "Id" uuid NOT NULL,
        "ReserveId" uuid NOT NULL,
        "RebalancingNumber" character varying(64) NOT NULL,
        "Reason" text NOT NULL,
        "Strategy" text NOT NULL,
        "PlannedDateUtc" timestamp with time zone NOT NULL,
        "ExecutedAtUtc" timestamp with time zone,
        "TotalValueBefore" numeric NOT NULL,
        "TotalValueAfter" numeric NOT NULL,
        "Currency" text NOT NULL,
        "ApprovedBy" text NOT NULL,
        "ExecutedBy" text NOT NULL,
        "RebalancingHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_reserve_rebalancings" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_reserve_rebalancings_commonwealth_reserves_ReserveId" FOREIGN KEY ("ReserveId") REFERENCES commonwealth_reserves ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE beneficial_ownerships (
        "Id" uuid NOT NULL,
        "CustodialTrustId" uuid NOT NULL,
        "TitleRegistrationId" uuid,
        "OwnershipNumber" character varying(64) NOT NULL,
        "AssetId" text NOT NULL,
        "AssetDescription" text NOT NULL,
        "LegalOwnerId" text NOT NULL,
        "LegalOwnerName" text NOT NULL,
        "BeneficialOwnerId" text NOT NULL,
        "BeneficialOwnerName" text NOT NULL,
        "BeneficialOwnerType" text NOT NULL,
        "BeneficialOwnerJurisdiction" text NOT NULL,
        "OwnershipPercentage" numeric NOT NULL,
        "OwnershipBasis" text NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "TerminationDateUtc" timestamp with time zone,
        "IsUltimate" boolean NOT NULL,
        "ParentOwnershipId" uuid,
        "KycReference" text,
        "KycVerifiedAtUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "OwnershipHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_beneficial_ownerships" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_beneficial_ownerships_custodial_trusts_CustodialTrustId" FOREIGN KEY ("CustodialTrustId") REFERENCES custodial_trusts ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE rehypothecation_controls (
        "Id" uuid NOT NULL,
        "CustodialTrustId" uuid NOT NULL,
        "TitleRegistrationId" uuid,
        "ControlNumber" character varying(64) NOT NULL,
        "AssetId" text NOT NULL,
        "AssetDescription" text NOT NULL,
        "OwnerId" text NOT NULL,
        "OwnerName" text NOT NULL,
        "Status" integer NOT NULL,
        "RehypothecationAllowed" boolean NOT NULL,
        "RehypothecationLimit" numeric,
        "RehypothecationCurrency" text,
        "CurrentRehypothecatedAmount" numeric,
        "ConsentReference" text,
        "ConsentDateUtc" timestamp with time zone,
        "ConsentedBy" text,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "ExpiryDateUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "ControlHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_rehypothecation_controls" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_rehypothecation_controls_custodial_trusts_CustodialTrustId" FOREIGN KEY ("CustodialTrustId") REFERENCES custodial_trusts ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE title_registrations (
        "Id" uuid NOT NULL,
        "CustodialTrustId" uuid NOT NULL,
        "TitleNumber" character varying(64) NOT NULL,
        "TitleType" integer NOT NULL,
        "Description" text NOT NULL,
        "AssetId" text NOT NULL,
        "AssetDescription" text NOT NULL,
        "AssetType" text NOT NULL,
        "AssetValue" numeric,
        "ValuationCurrency" text,
        "ValuationDateUtc" timestamp with time zone,
        "LegalOwnerId" text NOT NULL,
        "LegalOwnerName" text NOT NULL,
        "LegalOwnerJurisdiction" text NOT NULL,
        "PreviousOwnerId" text,
        "PreviousOwnerName" text,
        "RegistrationDateUtc" timestamp with time zone NOT NULL,
        "TransferDateUtc" timestamp with time zone,
        "IsEncumbered" boolean NOT NULL,
        "IsActive" boolean NOT NULL,
        "CancelledAtUtc" timestamp with time zone,
        "CancellationReason" text,
        "TitleHash" character varying(128) NOT NULL,
        "PreviousTitleHash" text,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_title_registrations" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_title_registrations_custodial_trusts_CustodialTrustId" FOREIGN KEY ("CustodialTrustId") REFERENCES custodial_trusts ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE vault_attestations (
        "Id" uuid NOT NULL,
        "CustodialTrustId" uuid NOT NULL,
        "AttestationNumber" character varying(64) NOT NULL,
        "VaultId" text NOT NULL,
        "VaultName" text NOT NULL,
        "VaultType" text NOT NULL,
        "CustodianId" text NOT NULL,
        "CustodianName" text NOT NULL,
        "TotalAssetsValue" numeric NOT NULL,
        "ValuationCurrency" text NOT NULL,
        "AttestationDateUtc" timestamp with time zone NOT NULL,
        "CutoffDateUtc" timestamp with time zone NOT NULL,
        "AttestorId" text NOT NULL,
        "AttestorName" text NOT NULL,
        "AttestorRole" text NOT NULL,
        "Methodology" text NOT NULL,
        "Findings" text NOT NULL,
        "HasDiscrepancies" boolean NOT NULL,
        "DiscrepancyDetails" text,
        "MerkleRoot" character varying(128) NOT NULL,
        "AttestationHash" character varying(128) NOT NULL,
        "AttestorSignature" text NOT NULL,
        "IsPublished" boolean NOT NULL,
        "PublishedAtUtc" timestamp with time zone,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_vault_attestations" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_vault_attestations_custodial_trusts_CustodialTrustId" FOREIGN KEY ("CustodialTrustId") REFERENCES custodial_trusts ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE network_agreements (
        "Id" uuid NOT NULL,
        "NetworkId" uuid NOT NULL,
        "AgreementNumber" character varying(64) NOT NULL,
        "AgreementType" text NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "PartyMemberIds" uuid[] NOT NULL,
        "Terms" text NOT NULL,
        "TermsHash" text NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "ExpiryDateUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "TerminatedAtUtc" timestamp with time zone,
        "TerminationReason" text,
        "AgreementHash" character varying(128) NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_network_agreements" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_network_agreements_peoples_bank_networks_NetworkId" FOREIGN KEY ("NetworkId") REFERENCES peoples_bank_networks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE network_members (
        "Id" uuid NOT NULL,
        "NetworkId" uuid NOT NULL,
        "MemberCode" character varying(64) NOT NULL,
        "MemberType" integer NOT NULL,
        "InstitutionId" text NOT NULL,
        "InstitutionName" text NOT NULL,
        "InstitutionType" text NOT NULL,
        "SwiftCode" text NOT NULL,
        "Bic" text,
        "Jurisdiction" text NOT NULL,
        "LicenseId" uuid,
        "LicenseNumber" text NOT NULL,
        "TotalAssets" numeric,
        "TotalDeposits" numeric,
        "AssetCurrency" text,
        "ServicesProvided" text[] NOT NULL,
        "CurrenciesSupported" text[] NOT NULL,
        "JoinedAtUtc" timestamp with time zone NOT NULL,
        "SuspendedAtUtc" timestamp with time zone,
        "SuspensionReason" text,
        "TerminatedAtUtc" timestamp with time zone,
        "TerminationReason" text,
        "IsActive" boolean NOT NULL,
        "MemberHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_network_members" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_network_members_peoples_bank_networks_NetworkId" FOREIGN KEY ("NetworkId") REFERENCES peoples_bank_networks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE network_services (
        "Id" uuid NOT NULL,
        "NetworkId" uuid NOT NULL,
        "ServiceCode" character varying(64) NOT NULL,
        "ServiceName" text NOT NULL,
        "Description" text NOT NULL,
        "ServiceType" text NOT NULL,
        "SupportedCurrencies" text[] NOT NULL,
        "SupportedCountries" text[] NOT NULL,
        "MinimumAmount" numeric,
        "MaximumAmount" numeric,
        "AmountCurrency" text,
        "FeeStructure" text,
        "FlatFee" numeric,
        "PercentageFee" numeric,
        "ProcessingTime" text,
        "CutoffTime" text,
        "IsActive" boolean NOT NULL,
        "ServiceHash" character varying(128) NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_network_services" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_network_services_peoples_bank_networks_NetworkId" FOREIGN KEY ("NetworkId") REFERENCES peoples_bank_networks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE network_settlements (
        "Id" uuid NOT NULL,
        "NetworkId" uuid NOT NULL,
        "SettlementNumber" character varying(64) NOT NULL,
        "SettlementType" text NOT NULL,
        "SettlementCycle" text NOT NULL,
        "SettlementDateUtc" timestamp with time zone NOT NULL,
        "CutoffDateUtc" timestamp with time zone NOT NULL,
        "TotalGrossValue" numeric NOT NULL,
        "TotalNetValue" numeric NOT NULL,
        "Currency" text NOT NULL,
        "SettlementStatus" text NOT NULL,
        "InitiatedAtUtc" timestamp with time zone,
        "CompletedAtUtc" timestamp with time zone,
        "FailedAtUtc" timestamp with time zone,
        "FailureReason" text,
        "SettlementHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_network_settlements" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_network_settlements_peoples_bank_networks_NetworkId" FOREIGN KEY ("NetworkId") REFERENCES peoples_bank_networks ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE chambers (
        "Id" uuid NOT NULL,
        "DaoId" uuid NOT NULL,
        "Type" integer NOT NULL,
        "Name" character varying(256) NOT NULL,
        "Description" text NOT NULL,
        "TotalSeats" integer NOT NULL,
        "QuorumThreshold" integer NOT NULL,
        "SuperMajorityThreshold" numeric NOT NULL,
        "IsActive" boolean NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_chambers" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_chambers_sovereign_daos_DaoId" FOREIGN KEY ("DaoId") REFERENCES sovereign_daos ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE constitutional_events (
        "Id" uuid NOT NULL,
        "DaoId" uuid NOT NULL,
        "EventNumber" character varying(64) NOT NULL,
        "EventType" integer NOT NULL,
        "ViolatedInvariant" integer,
        "Description" text NOT NULL,
        "Evidence" text NOT NULL,
        "EvidenceHash" text NOT NULL,
        "DetectedBy" text NOT NULL,
        "DetectedAtUtc" timestamp with time zone NOT NULL,
        "Resolution" text,
        "ResolvedAtUtc" timestamp with time zone,
        "ResolvedBy" text,
        "IsActive" boolean NOT NULL,
        "RequiresEmergencyAction" boolean NOT NULL,
        "EventHash" character varying(128) NOT NULL,
        "PreviousEventHash" text,
        CONSTRAINT "PK_constitutional_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_constitutional_events_sovereign_daos_DaoId" FOREIGN KEY ("DaoId") REFERENCES sovereign_daos ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE emergency_frameworks (
        "Id" uuid NOT NULL,
        "DaoId" uuid NOT NULL,
        "FrameworkName" character varying(256) NOT NULL,
        "Description" text NOT NULL,
        "TriggerConditions" text[] NOT NULL,
        "AuthorizedActions" text[] NOT NULL,
        "RequiredApprovers" text[] NOT NULL,
        "MaxDurationDays" integer NOT NULL,
        "RequiresChamberRatification" boolean NOT NULL,
        "RatificationDeadlineDays" integer NOT NULL,
        "IsActive" boolean NOT NULL,
        "ActivatedAtUtc" timestamp with time zone,
        "ActivatedBy" text,
        "ActivationReason" text,
        "DeactivatedAtUtc" timestamp with time zone,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        CONSTRAINT "PK_emergency_frameworks" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_emergency_frameworks_sovereign_daos_DaoId" FOREIGN KEY ("DaoId") REFERENCES sovereign_daos ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE governance_proposals (
        "Id" uuid NOT NULL,
        "DaoId" uuid NOT NULL,
        "ProposalNumber" character varying(64) NOT NULL,
        "Title" character varying(512) NOT NULL,
        "Description" text NOT NULL,
        "FullText" text NOT NULL,
        "ProposalHash" character varying(128) NOT NULL,
        "ActionType" integer NOT NULL,
        "Status" integer NOT NULL,
        "SponsorId" uuid NOT NULL,
        "SponsorName" text NOT NULL,
        "CoSponsorIds" uuid[] NOT NULL,
        "RequiresKingdomApproval" boolean NOT NULL,
        "RequiresCountryApproval" boolean NOT NULL,
        "RequiresSuperMajority" boolean NOT NULL,
        "RequiresUnanimity" boolean NOT NULL,
        "SubmittedAtUtc" timestamp with time zone NOT NULL,
        "DeliberationStartUtc" timestamp with time zone,
        "VotingStartUtc" timestamp with time zone,
        "VotingEndUtc" timestamp with time zone,
        "EnactedAtUtc" timestamp with time zone,
        "ExpiresAtUtc" timestamp with time zone,
        "VetoedBy" text,
        "VetoReason" text,
        "VetoedAtUtc" timestamp with time zone,
        "CreatedBy" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_governance_proposals" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_governance_proposals_sovereign_daos_DaoId" FOREIGN KEY ("DaoId") REFERENCES sovereign_daos ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE budgets (
        "Id" uuid NOT NULL,
        "TreasuryId" uuid NOT NULL,
        "BudgetCode" character varying(64) NOT NULL,
        "BudgetName" text NOT NULL,
        "Category" integer NOT NULL,
        "Description" text NOT NULL,
        "AllocatedAmount" numeric NOT NULL,
        "SpentAmount" numeric NOT NULL,
        "CommittedAmount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "FiscalYearStart" timestamp with time zone NOT NULL,
        "FiscalYearEnd" timestamp with time zone NOT NULL,
        "ApprovedByProposalId" uuid,
        "ApprovedAtUtc" timestamp with time zone NOT NULL,
        "ApprovedBy" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "IsFrozen" boolean NOT NULL,
        "FreezeReason" text,
        "BudgetHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_budgets" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_budgets_sovereign_treasuries_TreasuryId" FOREIGN KEY ("TreasuryId") REFERENCES sovereign_treasuries ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE reserve_allocations (
        "Id" uuid NOT NULL,
        "TreasuryId" uuid NOT NULL,
        "AllocationCode" character varying(64) NOT NULL,
        "Purpose" text NOT NULL,
        "Description" text NOT NULL,
        "AllocatedAmount" numeric NOT NULL,
        "UtilizedAmount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "DestinationEntityId" text NOT NULL,
        "DestinationEntityName" text NOT NULL,
        "AllocatedAtUtc" timestamp with time zone NOT NULL,
        "ExpiresAtUtc" timestamp with time zone,
        "ApprovedByProposalId" uuid,
        "ApprovedBy" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "IsRevoked" boolean NOT NULL,
        "RevocationReason" text,
        "AllocationHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_reserve_allocations" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_reserve_allocations_sovereign_treasuries_TreasuryId" FOREIGN KEY ("TreasuryId") REFERENCES sovereign_treasuries ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE sovereign_guarantees (
        "Id" uuid NOT NULL,
        "TreasuryId" uuid NOT NULL,
        "GuaranteeNumber" character varying(64) NOT NULL,
        "Type" integer NOT NULL,
        "Description" text NOT NULL,
        "BeneficiaryId" text NOT NULL,
        "BeneficiaryName" text NOT NULL,
        "ObligorId" text NOT NULL,
        "ObligorName" text NOT NULL,
        "GuaranteeAmount" numeric NOT NULL,
        "MaximumLiability" numeric,
        "CoveragePercentage" numeric NOT NULL,
        "Currency" text NOT NULL,
        "UnderlyingObligation" text NOT NULL,
        "UnderlyingObligationReference" text,
        "IssuedAtUtc" timestamp with time zone NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "ExpiryDateUtc" timestamp with time zone NOT NULL,
        "IsActive" boolean NOT NULL,
        "IsCalled" boolean NOT NULL,
        "CalledAtUtc" timestamp with time zone,
        "CalledAmount" numeric,
        "PaidAmount" numeric,
        "PaidAtUtc" timestamp with time zone,
        "ApprovedByProposalId" uuid,
        "ApprovedBy" text NOT NULL,
        "GuaranteeHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_sovereign_guarantees" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_sovereign_guarantees_sovereign_treasuries_TreasuryId" FOREIGN KEY ("TreasuryId") REFERENCES sovereign_treasuries ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE treasury_transactions (
        "Id" uuid NOT NULL,
        "TreasuryId" uuid NOT NULL,
        "BudgetId" uuid,
        "TransactionReference" character varying(64) NOT NULL,
        "TransactionType" text NOT NULL,
        "Description" text NOT NULL,
        "Amount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "CounterpartyId" text NOT NULL,
        "CounterpartyName" text NOT NULL,
        "TransactionDateUtc" timestamp with time zone NOT NULL,
        "ValueDateUtc" timestamp with time zone NOT NULL,
        "AuthorizedBy" text NOT NULL,
        "ExecutedBy" text NOT NULL,
        "TransactionHash" character varying(128) NOT NULL,
        "PreviousTransactionHash" text,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_treasury_transactions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_treasury_transactions_sovereign_treasuries_TreasuryId" FOREIGN KEY ("TreasuryId") REFERENCES sovereign_treasuries ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE auditor_accreditations (
        "Id" uuid NOT NULL,
        "StandardsAuthorityId" uuid NOT NULL,
        "AccreditationNumber" character varying(64) NOT NULL,
        "AuditorId" text NOT NULL,
        "AuditorName" text NOT NULL,
        "AuditorType" text NOT NULL,
        "Organization" text NOT NULL,
        "AccreditedForStandards" uuid[] NOT NULL,
        "Qualifications" text[] NOT NULL,
        "Competencies" text[] NOT NULL,
        "ApplicationDateUtc" timestamp with time zone NOT NULL,
        "AccreditedDateUtc" timestamp with time zone,
        "ExpiryDateUtc" timestamp with time zone,
        "Status" integer NOT NULL,
        "SuspendedAtUtc" timestamp with time zone,
        "SuspensionReason" text,
        "RevokedAtUtc" timestamp with time zone,
        "RevocationReason" text,
        "AccreditationHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_auditor_accreditations" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_auditor_accreditations_standards_authorities_StandardsAutho~" FOREIGN KEY ("StandardsAuthorityId") REFERENCES standards_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE certifications (
        "Id" uuid NOT NULL,
        "StandardsAuthorityId" uuid NOT NULL,
        "StandardId" uuid NOT NULL,
        "CertificationNumber" character varying(64) NOT NULL,
        "Status" integer NOT NULL,
        "CertifiedEntityId" text NOT NULL,
        "CertifiedEntityName" text NOT NULL,
        "CertifiedEntityType" text NOT NULL,
        "Scope" text NOT NULL,
        "ApplicationDateUtc" timestamp with time zone NOT NULL,
        "AssessmentDateUtc" timestamp with time zone,
        "CertificationDateUtc" timestamp with time zone,
        "ExpiryDateUtc" timestamp with time zone,
        "AssessmentId" uuid,
        "AssessorId" text NOT NULL,
        "AssessorName" text NOT NULL,
        "SuspendedAtUtc" timestamp with time zone,
        "SuspensionReason" text,
        "RevokedAtUtc" timestamp with time zone,
        "RevocationReason" text,
        "CertificationHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_certifications" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_certifications_standards_authorities_StandardsAuthorityId" FOREIGN KEY ("StandardsAuthorityId") REFERENCES standards_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE conformity_assessments (
        "Id" uuid NOT NULL,
        "StandardsAuthorityId" uuid NOT NULL,
        "StandardId" uuid NOT NULL,
        "CertificationId" uuid,
        "AssessmentNumber" character varying(64) NOT NULL,
        "AssessedEntityId" text NOT NULL,
        "AssessedEntityName" text NOT NULL,
        "AssessorId" text NOT NULL,
        "AssessorName" text NOT NULL,
        "AssessorAccreditationId" uuid,
        "AssessmentDateUtc" timestamp with time zone NOT NULL,
        "Scope" text NOT NULL,
        "Methodology" text NOT NULL,
        "OverallConclusion" text NOT NULL,
        "IsConformant" boolean NOT NULL,
        "NonConformities" text[] NOT NULL,
        "Observations" text[] NOT NULL,
        "AssessmentHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_conformity_assessments" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_conformity_assessments_standards_authorities_StandardsAutho~" FOREIGN KEY ("StandardsAuthorityId") REFERENCES standards_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE standards (
        "Id" uuid NOT NULL,
        "StandardsAuthorityId" uuid NOT NULL,
        "StandardCode" character varying(64) NOT NULL,
        "StandardName" text NOT NULL,
        "Type" integer NOT NULL,
        "Version" text NOT NULL,
        "Description" text NOT NULL,
        "Scope" text NOT NULL,
        "Objectives" text NOT NULL,
        "FullText" text NOT NULL,
        "TextHash" text NOT NULL,
        "ExternalReference" text,
        "IsoReference" text,
        "BaselReference" text,
        "PublishedAtUtc" timestamp with time zone NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "SupersededDateUtc" timestamp with time zone,
        "SupersededById" uuid,
        "IsMandatory" boolean NOT NULL,
        "ApplicableTo" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "StandardHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_standards" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_standards_standards_authorities_StandardsAuthorityId" FOREIGN KEY ("StandardsAuthorityId") REFERENCES standards_authorities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE default_waterfalls (
        "Id" uuid NOT NULL,
        "InsuranceFundId" uuid NOT NULL,
        "WaterfallCode" character varying(64) NOT NULL,
        "WaterfallName" text NOT NULL,
        "Description" text NOT NULL,
        "ApplicableTo" text NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "SupersededDateUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "WaterfallHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_default_waterfalls" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_default_waterfalls_systemic_insurance_funds_InsuranceFundId" FOREIGN KEY ("InsuranceFundId") REFERENCES systemic_insurance_funds ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE insurance_claims (
        "Id" uuid NOT NULL,
        "InsuranceFundId" uuid NOT NULL,
        "CoverageId" uuid NOT NULL,
        "ClaimNumber" character varying(64) NOT NULL,
        "ClaimantId" text NOT NULL,
        "ClaimantName" text NOT NULL,
        "ClaimantType" text NOT NULL,
        "CoverageType" integer NOT NULL,
        "EventDescription" text NOT NULL,
        "EventDateUtc" timestamp with time zone NOT NULL,
        "ClaimedAmount" numeric NOT NULL,
        "ApprovedAmount" numeric,
        "PaidAmount" numeric,
        "Currency" text NOT NULL,
        "ClaimStatus" text NOT NULL,
        "FiledAtUtc" timestamp with time zone NOT NULL,
        "AcknowledgedAtUtc" timestamp with time zone,
        "AssessedAtUtc" timestamp with time zone,
        "ApprovedAtUtc" timestamp with time zone,
        "PaidAtUtc" timestamp with time zone,
        "RejectedAtUtc" timestamp with time zone,
        "AssessorId" text,
        "AssessorName" text,
        "AssessmentNotes" text,
        "RejectionReason" text,
        "WaterfallId" uuid,
        "ClaimHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_insurance_claims" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_insurance_claims_systemic_insurance_funds_InsuranceFundId" FOREIGN KEY ("InsuranceFundId") REFERENCES systemic_insurance_funds ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE insurance_contributions (
        "Id" uuid NOT NULL,
        "InsuranceFundId" uuid NOT NULL,
        "ContributionNumber" character varying(64) NOT NULL,
        "ContributorId" text NOT NULL,
        "ContributorName" text NOT NULL,
        "ContributorType" text NOT NULL,
        "Amount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "ContributionType" text NOT NULL,
        "ContributionPeriod" text NOT NULL,
        "RiskBasedPremium" numeric,
        "FlatPremium" numeric,
        "RiskCategory" text,
        "DueDateUtc" timestamp with time zone NOT NULL,
        "PaidAtUtc" timestamp with time zone,
        "IsPaid" boolean NOT NULL,
        "PaymentReference" text,
        "ContributionHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_insurance_contributions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_insurance_contributions_systemic_insurance_funds_InsuranceF~" FOREIGN KEY ("InsuranceFundId") REFERENCES systemic_insurance_funds ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE insurance_coverages (
        "Id" uuid NOT NULL,
        "InsuranceFundId" uuid NOT NULL,
        "CoverageCode" character varying(64) NOT NULL,
        "CoverageName" text NOT NULL,
        "Type" integer NOT NULL,
        "Description" text NOT NULL,
        "MaximumCoveragePerEntity" numeric NOT NULL,
        "MaximumCoveragePerEvent" numeric NOT NULL,
        "AggregateLimit" numeric NOT NULL,
        "Currency" text NOT NULL,
        "Deductible" numeric,
        "CoInsurancePercentage" numeric,
        "EligibleEntities" text[] NOT NULL,
        "ExcludedEvents" text[] NOT NULL,
        "EffectiveDateUtc" timestamp with time zone NOT NULL,
        "ExpiryDateUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "CoverageHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_insurance_coverages" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_insurance_coverages_systemic_insurance_funds_InsuranceFundId" FOREIGN KEY ("InsuranceFundId") REFERENCES systemic_insurance_funds ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE waterfall_tier_executions (
        "Id" uuid NOT NULL,
        "WaterfallExecutionId" uuid NOT NULL,
        "Tier" integer NOT NULL,
        "TierOrder" integer NOT NULL,
        "LossToAbsorb" numeric NOT NULL,
        "AbsorbedAmount" numeric NOT NULL,
        "RemainingLoss" numeric,
        "Currency" text NOT NULL,
        "IsApproved" boolean NOT NULL,
        "ApprovedBy" text,
        "ApprovedAtUtc" timestamp with time zone,
        "ExecutedAtUtc" timestamp with time zone NOT NULL,
        "TierExecutionHash" text NOT NULL,
        CONSTRAINT "PK_waterfall_tier_executions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_waterfall_tier_executions_waterfall_executions_WaterfallExe~" FOREIGN KEY ("WaterfallExecutionId") REFERENCES waterfall_executions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE enforcement_actions (
        "Id" uuid NOT NULL,
        "RulingId" uuid NOT NULL,
        "ActionNumber" character varying(64) NOT NULL,
        "ActionType" text NOT NULL,
        "Description" text NOT NULL,
        "TargetEntityId" text NOT NULL,
        "TargetEntityName" text NOT NULL,
        "InitiatedAtUtc" timestamp with time zone NOT NULL,
        "InitiatedBy" text NOT NULL,
        "ExecutionMethod" text,
        "ExecutionJurisdiction" text,
        "IsExecuted" boolean NOT NULL,
        "ExecutedAtUtc" timestamp with time zone,
        "ExecutionResult" text,
        "ActionHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_enforcement_actions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_enforcement_actions_arbitration_rulings_RulingId" FOREIGN KEY ("RulingId") REFERENCES arbitration_rulings ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE ruling_orders (
        "Id" uuid NOT NULL,
        "RulingId" uuid NOT NULL,
        "OrderNumber" integer NOT NULL,
        "OrderType" text NOT NULL,
        "Description" text NOT NULL,
        "ObligorId" text NOT NULL,
        "ObligorName" text NOT NULL,
        "ComplianceDeadlineUtc" timestamp with time zone,
        "IsComplied" boolean NOT NULL,
        "CompliedAtUtc" timestamp with time zone,
        "ComplianceEvidence" text,
        "OrderHash" text NOT NULL,
        CONSTRAINT "PK_ruling_orders" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_ruling_orders_arbitration_rulings_RulingId" FOREIGN KEY ("RulingId") REFERENCES arbitration_rulings ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE dispute_documents (
        "Id" uuid NOT NULL,
        "DisputeId" uuid NOT NULL,
        "DocumentNumber" text NOT NULL,
        "DocumentType" text NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "SubmittedById" text NOT NULL,
        "SubmittedByName" text NOT NULL,
        "SubmittedAtUtc" timestamp with time zone NOT NULL,
        "StorageReference" text NOT NULL,
        "DocumentHash" text NOT NULL,
        "IsConfidential" boolean NOT NULL,
        "LickSignature" text NOT NULL,
        CONSTRAINT "PK_dispute_documents" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_dispute_documents_disputes_DisputeId" FOREIGN KEY ("DisputeId") REFERENCES disputes ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE dispute_hearings (
        "Id" uuid NOT NULL,
        "DisputeId" uuid NOT NULL,
        "HearingNumber" text NOT NULL,
        "HearingType" text NOT NULL,
        "ScheduledAtUtc" timestamp with time zone NOT NULL,
        "DurationMinutes" integer NOT NULL,
        "Location" text NOT NULL,
        "IsVirtual" boolean NOT NULL,
        "VirtualMeetingLink" text,
        "ArbitratorIds" uuid[] NOT NULL,
        "AttendeeIds" text[] NOT NULL,
        "IsCompleted" boolean NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "TranscriptReference" text,
        "TranscriptHash" text,
        "HearingHash" text NOT NULL,
        CONSTRAINT "PK_dispute_hearings" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_dispute_hearings_disputes_DisputeId" FOREIGN KEY ("DisputeId") REFERENCES disputes ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE dispute_submissions (
        "Id" uuid NOT NULL,
        "DisputeId" uuid NOT NULL,
        "SubmissionNumber" text NOT NULL,
        "SubmissionType" text NOT NULL,
        "Title" text NOT NULL,
        "Content" text NOT NULL,
        "SubmittedById" text NOT NULL,
        "SubmittedByName" text NOT NULL,
        "SubmittedByParty" text NOT NULL,
        "SubmittedAtUtc" timestamp with time zone NOT NULL,
        "AttachedDocumentIds" uuid[] NOT NULL,
        "SubmissionHash" text NOT NULL,
        "LickSignature" text NOT NULL,
        CONSTRAINT "PK_dispute_submissions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_dispute_submissions_disputes_DisputeId" FOREIGN KEY ("DisputeId") REFERENCES disputes ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE audit_findings (
        "Id" uuid NOT NULL,
        "EngagementId" uuid NOT NULL,
        "FindingNumber" character varying(64) NOT NULL,
        "Category" text NOT NULL,
        "Severity" text NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "Condition" text NOT NULL,
        "Criteria" text NOT NULL,
        "Cause" text NOT NULL,
        "Effect" text NOT NULL,
        "Recommendation" text NOT NULL,
        "ManagementResponse" text,
        "ManagementResponseDateUtc" timestamp with time zone,
        "EvidenceIds" uuid[] NOT NULL,
        "IsRemediated" boolean NOT NULL,
        "RemediatedAtUtc" timestamp with time zone,
        "RemediationEvidence" text,
        "FindingHash" character varying(128) NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_audit_findings" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_audit_findings_audit_engagements_EngagementId" FOREIGN KEY ("EngagementId") REFERENCES audit_engagements ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE audit_team_members (
        "Id" uuid NOT NULL,
        "EngagementId" uuid NOT NULL,
        "AuditorId" text NOT NULL,
        "AuditorName" text NOT NULL,
        "Role" text NOT NULL,
        "Qualifications" text NOT NULL,
        "AssignedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_audit_team_members" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_audit_team_members_audit_engagements_EngagementId" FOREIGN KEY ("EngagementId") REFERENCES audit_engagements ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE audit_evidences (
        "Id" uuid NOT NULL,
        "EngagementId" uuid NOT NULL,
        "EvidenceNumber" character varying(64) NOT NULL,
        "EvidenceType" text NOT NULL,
        "Description" text NOT NULL,
        "Source" text NOT NULL,
        "DocumentReference" text,
        "DocumentHash" text,
        "StorageLocation" text,
        "CollectedAtUtc" timestamp with time zone NOT NULL,
        "CollectedBy" text NOT NULL,
        "IsCourtAdmissible" boolean NOT NULL,
        "ChainOfCustody" text NOT NULL,
        "EvidenceHash" character varying(128) NOT NULL,
        "PreviousEvidenceHash" text,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ForensicInvestigationId" uuid,
        CONSTRAINT "PK_audit_evidences" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_audit_evidences_audit_engagements_EngagementId" FOREIGN KEY ("EngagementId") REFERENCES audit_engagements ("Id") ON DELETE CASCADE,
        CONSTRAINT "FK_audit_evidences_forensic_investigations_ForensicInvestigati~" FOREIGN KEY ("ForensicInvestigationId") REFERENCES forensic_investigations ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE forensic_access_requests (
        "Id" uuid NOT NULL,
        "InvestigationId" uuid NOT NULL,
        "RequestNumber" character varying(64) NOT NULL,
        "TargetSystem" text NOT NULL,
        "TargetEntity" text NOT NULL,
        "DataRequested" text NOT NULL,
        "Purpose" text NOT NULL,
        "RequestedAtUtc" timestamp with time zone NOT NULL,
        "RequestedBy" text NOT NULL,
        "IsGranted" boolean NOT NULL,
        "GrantedAtUtc" timestamp with time zone,
        "AccessedAtUtc" timestamp with time zone,
        "DataReceivedHash" text,
        "RequestHash" character varying(128) NOT NULL,
        "LickSignature" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_forensic_access_requests" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_forensic_access_requests_forensic_investigations_Investigat~" FOREIGN KEY ("InvestigationId") REFERENCES forensic_investigations ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE governance_controls (
        "Id" uuid NOT NULL,
        "GovernanceAuditId" uuid NOT NULL,
        "ControlId" text NOT NULL,
        "ControlName" text NOT NULL,
        "ControlCategory" text NOT NULL,
        "Description" text NOT NULL,
        "ExpectedBehavior" text NOT NULL,
        "ActualBehavior" text NOT NULL,
        "Assessment" text NOT NULL,
        "IsEffective" boolean NOT NULL,
        "Deficiency" text,
        "ControlHash" text NOT NULL,
        CONSTRAINT "PK_governance_controls" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_governance_controls_governance_audits_GovernanceAuditId" FOREIGN KEY ("GovernanceAuditId") REFERENCES governance_audits ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE license_conditions (
        "Id" uuid NOT NULL,
        "LicenseId" uuid NOT NULL,
        "ConditionCode" text NOT NULL,
        "Description" text NOT NULL,
        "ComplianceRequirement" text NOT NULL,
        "DeadlineUtc" timestamp with time zone,
        "IsMet" boolean NOT NULL,
        "MetAtUtc" timestamp with time zone,
        "Evidence" text,
        CONSTRAINT "PK_license_conditions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_license_conditions_licenses_LicenseId" FOREIGN KEY ("LicenseId") REFERENCES licenses ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE license_reviews (
        "Id" uuid NOT NULL,
        "LicenseId" uuid NOT NULL,
        "ReviewType" text NOT NULL,
        "ReviewDateUtc" timestamp with time zone NOT NULL,
        "ReviewerId" text NOT NULL,
        "ReviewerName" text NOT NULL,
        "Findings" text NOT NULL,
        "Recommendations" text NOT NULL,
        "RecommendedStatus" integer NOT NULL,
        "ReviewHash" text NOT NULL,
        CONSTRAINT "PK_license_reviews" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_license_reviews_licenses_LicenseId" FOREIGN KEY ("LicenseId") REFERENCES licenses ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE lolr_drawdowns (
        "Id" uuid NOT NULL,
        "FacilityId" uuid NOT NULL,
        "Amount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "DrawdownDateUtc" timestamp with time zone NOT NULL,
        "Purpose" text NOT NULL,
        "DrawdownHash" text NOT NULL,
        CONSTRAINT "PK_lolr_drawdowns" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_lolr_drawdowns_lolr_facilities_FacilityId" FOREIGN KEY ("FacilityId") REFERENCES lolr_facilities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE lolr_repayments (
        "Id" uuid NOT NULL,
        "FacilityId" uuid NOT NULL,
        "PrincipalAmount" numeric NOT NULL,
        "InterestAmount" numeric NOT NULL,
        "PenaltyAmount" numeric,
        "Currency" text NOT NULL,
        "RepaymentDateUtc" timestamp with time zone NOT NULL,
        "RepaymentHash" text NOT NULL,
        CONSTRAINT "PK_lolr_repayments" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_lolr_repayments_lolr_facilities_FacilityId" FOREIGN KEY ("FacilityId") REFERENCES lolr_facilities ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE affected_creditors (
        "Id" uuid NOT NULL,
        "ResolutionActionId" uuid NOT NULL,
        "CreditorId" text NOT NULL,
        "CreditorName" text NOT NULL,
        "CreditorType" text NOT NULL,
        "ClaimAmount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "WaterfallPosition" integer NOT NULL,
        "RecoveryAmount" numeric,
        "HaircutPercentage" numeric,
        "PayoutDateUtc" timestamp with time zone,
        CONSTRAINT "PK_affected_creditors" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_affected_creditors_resolution_actions_ResolutionActionId" FOREIGN KEY ("ResolutionActionId") REFERENCES resolution_actions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE resolution_milestones (
        "Id" uuid NOT NULL,
        "ResolutionActionId" uuid NOT NULL,
        "MilestoneName" text NOT NULL,
        "Description" text NOT NULL,
        "PlannedDateUtc" timestamp with time zone NOT NULL,
        "ActualDateUtc" timestamp with time zone,
        "IsCompleted" boolean NOT NULL,
        "CompletionEvidence" text,
        CONSTRAINT "PK_resolution_milestones" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_resolution_milestones_resolution_actions_ResolutionActionId" FOREIGN KEY ("ResolutionActionId") REFERENCES resolution_actions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE supervisory_findings (
        "Id" uuid NOT NULL,
        "SupervisoryActionId" uuid NOT NULL,
        "FindingCode" text NOT NULL,
        "Category" text NOT NULL,
        "Severity" text NOT NULL,
        "Description" text NOT NULL,
        "Evidence" text NOT NULL,
        "RequiredRemediation" text NOT NULL,
        "RemediationDeadlineUtc" timestamp with time zone,
        "IsRemediated" boolean NOT NULL,
        "RemediatedAtUtc" timestamp with time zone,
        CONSTRAINT "PK_supervisory_findings" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_supervisory_findings_supervisory_actions_SupervisoryActionId" FOREIGN KEY ("SupervisoryActionId") REFERENCES supervisory_actions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE proof_of_reserves_asset_lines (
        "Id" uuid NOT NULL,
        "ProofOfReservesId" uuid NOT NULL,
        "AssetId" uuid NOT NULL,
        "AssetCode" text NOT NULL,
        "AssetType" integer NOT NULL,
        "ReportedValue" numeric NOT NULL,
        "VerifiedValue" numeric NOT NULL,
        "Discrepancy" numeric,
        "Currency" text NOT NULL,
        "IsVerified" boolean NOT NULL,
        "VerificationNotes" text,
        "LineHash" text NOT NULL,
        CONSTRAINT "PK_proof_of_reserves_asset_lines" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_proof_of_reserves_asset_lines_proof_of_reserves_ProofOfRese~" FOREIGN KEY ("ProofOfReservesId") REFERENCES proof_of_reserves ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE asset_valuations (
        "Id" uuid NOT NULL,
        "AssetId" uuid NOT NULL,
        "UnitValue" numeric NOT NULL,
        "TotalValue" numeric NOT NULL,
        "Currency" text NOT NULL,
        "ValuationSource" text NOT NULL,
        "ValuationMethod" text NOT NULL,
        "ValuationDateUtc" timestamp with time zone NOT NULL,
        "ValuedBy" text NOT NULL,
        "ValuationHash" text NOT NULL,
        CONSTRAINT "PK_asset_valuations" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_asset_valuations_reserve_assets_AssetId" FOREIGN KEY ("AssetId") REFERENCES reserve_assets ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE rebalancing_trades (
        "Id" uuid NOT NULL,
        "RebalancingId" uuid NOT NULL,
        "TradeType" text NOT NULL,
        "SellAssetId" uuid,
        "BuyAssetId" uuid,
        "SellQuantity" numeric NOT NULL,
        "BuyQuantity" numeric NOT NULL,
        "ExecutionPrice" numeric NOT NULL,
        "Currency" text NOT NULL,
        "ExecutedAtUtc" timestamp with time zone NOT NULL,
        "TradeHash" text NOT NULL,
        CONSTRAINT "PK_rebalancing_trades" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_rebalancing_trades_reserve_rebalancings_RebalancingId" FOREIGN KEY ("RebalancingId") REFERENCES reserve_rebalancings ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE rehypothecation_events (
        "Id" uuid NOT NULL,
        "RehypothecationControlId" uuid NOT NULL,
        "EventType" text NOT NULL,
        "Description" text NOT NULL,
        "Amount" numeric,
        "Currency" text,
        "CounterpartyId" text,
        "CounterpartyName" text,
        "EventDateUtc" timestamp with time zone NOT NULL,
        "RecordedBy" text NOT NULL,
        "EventHash" text NOT NULL,
        CONSTRAINT "PK_rehypothecation_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_rehypothecation_events_rehypothecation_controls_Rehypotheca~" FOREIGN KEY ("RehypothecationControlId") REFERENCES rehypothecation_controls ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE title_encumbrances (
        "Id" uuid NOT NULL,
        "TitleRegistrationId" uuid NOT NULL,
        "EncumbranceType" text NOT NULL,
        "Description" text NOT NULL,
        "EncumbranceHolderId" text NOT NULL,
        "EncumbranceHolderName" text NOT NULL,
        "SecuredAmount" numeric,
        "Currency" text,
        "RegisteredAtUtc" timestamp with time zone NOT NULL,
        "ReleasedAtUtc" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "EncumbranceHash" text NOT NULL,
        CONSTRAINT "PK_title_encumbrances" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_title_encumbrances_title_registrations_TitleRegistrationId" FOREIGN KEY ("TitleRegistrationId") REFERENCES title_registrations ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE title_transfers (
        "Id" uuid NOT NULL,
        "TitleRegistrationId" uuid NOT NULL,
        "TransferNumber" character varying(64) NOT NULL,
        "TransferorId" text NOT NULL,
        "TransferorName" text NOT NULL,
        "TransfereeId" text NOT NULL,
        "TransfereeName" text NOT NULL,
        "TransferReason" text NOT NULL,
        "Consideration" numeric,
        "Currency" text,
        "TransferDateUtc" timestamp with time zone NOT NULL,
        "AuthorizedBy" text NOT NULL,
        "TransferHash" text NOT NULL,
        "LickSignature" text NOT NULL,
        CONSTRAINT "PK_title_transfers" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_title_transfers_title_registrations_TitleRegistrationId" FOREIGN KEY ("TitleRegistrationId") REFERENCES title_registrations ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE vault_attestation_lines (
        "Id" uuid NOT NULL,
        "VaultAttestationId" uuid NOT NULL,
        "AssetId" text NOT NULL,
        "AssetType" text NOT NULL,
        "AssetDescription" text NOT NULL,
        "Quantity" numeric NOT NULL,
        "Unit" text NOT NULL,
        "UnitValue" numeric NOT NULL,
        "TotalValue" numeric NOT NULL,
        "Currency" text NOT NULL,
        "IsVerified" boolean NOT NULL,
        "VerificationMethod" text,
        "LineHash" text NOT NULL,
        CONSTRAINT "PK_vault_attestation_lines" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_vault_attestation_lines_vault_attestations_VaultAttestation~" FOREIGN KEY ("VaultAttestationId") REFERENCES vault_attestations ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE agreement_signatures (
        "Id" uuid NOT NULL,
        "AgreementId" uuid NOT NULL,
        "MemberId" uuid NOT NULL,
        "SignatoryId" text NOT NULL,
        "SignatoryName" text NOT NULL,
        "SignatoryTitle" text NOT NULL,
        "SignedAtUtc" timestamp with time zone NOT NULL,
        "SignatureHash" text NOT NULL,
        "LickSignature" text NOT NULL,
        CONSTRAINT "PK_agreement_signatures" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_agreement_signatures_network_agreements_AgreementId" FOREIGN KEY ("AgreementId") REFERENCES network_agreements ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE member_accounts (
        "Id" uuid NOT NULL,
        "MemberId" uuid NOT NULL,
        "AccountType" text NOT NULL,
        "AccountNumber" text NOT NULL,
        "AccountName" text NOT NULL,
        "Currency" text NOT NULL,
        "Iban" text,
        "SwiftCode" text,
        "BranchCode" text,
        "IsActive" boolean NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_member_accounts" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_member_accounts_network_members_MemberId" FOREIGN KEY ("MemberId") REFERENCES network_members ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE member_contacts (
        "Id" uuid NOT NULL,
        "MemberId" uuid NOT NULL,
        "ContactType" text NOT NULL,
        "Name" text NOT NULL,
        "Title" text NOT NULL,
        "Email" text NOT NULL,
        "Phone" text,
        "IsPrimary" boolean NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_member_contacts" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_member_contacts_network_members_MemberId" FOREIGN KEY ("MemberId") REFERENCES network_members ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE settlement_instructions (
        "Id" uuid NOT NULL,
        "SettlementId" uuid NOT NULL,
        "InstructionNumber" text NOT NULL,
        "PayerMemberId" uuid NOT NULL,
        "PayeeMemberId" uuid NOT NULL,
        "Amount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "PaymentMethod" text NOT NULL,
        "PaymentReference" text,
        "InstructionStatus" text NOT NULL,
        "ExecutedAtUtc" timestamp with time zone,
        "InstructionHash" text NOT NULL,
        CONSTRAINT "PK_settlement_instructions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_settlement_instructions_network_settlements_SettlementId" FOREIGN KEY ("SettlementId") REFERENCES network_settlements ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE settlement_positions (
        "Id" uuid NOT NULL,
        "SettlementId" uuid NOT NULL,
        "MemberId" uuid NOT NULL,
        "MemberCode" text NOT NULL,
        "GrossPayable" numeric NOT NULL,
        "GrossReceivable" numeric NOT NULL,
        "NetPosition" numeric NOT NULL,
        "Currency" text NOT NULL,
        "IsSettled" boolean NOT NULL,
        "SettledAtUtc" timestamp with time zone,
        "PositionHash" text NOT NULL,
        CONSTRAINT "PK_settlement_positions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_settlement_positions_network_settlements_SettlementId" FOREIGN KEY ("SettlementId") REFERENCES network_settlements ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE chamber_members (
        "Id" uuid NOT NULL,
        "ChamberId" uuid NOT NULL,
        "EntityId" character varying(128) NOT NULL,
        "EntityName" character varying(256) NOT NULL,
        "EntityType" text NOT NULL,
        "VotingWeight" integer NOT NULL,
        "HasVetoRight" boolean NOT NULL,
        "IsFoundingMember" boolean NOT NULL,
        "JoinedAtUtc" timestamp with time zone NOT NULL,
        "SuspendedAtUtc" timestamp with time zone,
        "SuspensionReason" text,
        "IsActive" boolean NOT NULL,
        "RepresentativeId" text NOT NULL,
        "RepresentativeName" text NOT NULL,
        "LickSignature" text NOT NULL,
        CONSTRAINT "PK_chamber_members" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_chamber_members_chambers_ChamberId" FOREIGN KEY ("ChamberId") REFERENCES chambers ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE chamber_votes (
        "Id" uuid NOT NULL,
        "ProposalId" uuid NOT NULL,
        "ChamberId" uuid NOT NULL,
        "MemberId" uuid NOT NULL,
        "IsInFavor" boolean NOT NULL,
        "IsAbstention" boolean NOT NULL,
        "VotingWeight" integer NOT NULL,
        "Comments" text,
        "VotedAtUtc" timestamp with time zone NOT NULL,
        "VoteHash" character varying(128) NOT NULL,
        "LickSignature" character varying(512) NOT NULL,
        "IsVerified" boolean NOT NULL,
        "VerifiedAtUtc" timestamp with time zone,
        CONSTRAINT "PK_chamber_votes" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_chamber_votes_chambers_ChamberId" FOREIGN KEY ("ChamberId") REFERENCES chambers ("Id") ON DELETE CASCADE,
        CONSTRAINT "FK_chamber_votes_governance_proposals_ProposalId" FOREIGN KEY ("ProposalId") REFERENCES governance_proposals ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE proposal_amendments (
        "Id" uuid NOT NULL,
        "ProposalId" uuid NOT NULL,
        "AmendmentNumber" character varying(64) NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "AmendmentText" text NOT NULL,
        "SponsorId" uuid NOT NULL,
        "Status" integer NOT NULL,
        "SubmittedAtUtc" timestamp with time zone NOT NULL,
        "ApprovedAtUtc" timestamp with time zone,
        "AmendmentHash" text NOT NULL,
        CONSTRAINT "PK_proposal_amendments" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_proposal_amendments_governance_proposals_ProposalId" FOREIGN KEY ("ProposalId") REFERENCES governance_proposals ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE budget_line_items (
        "Id" uuid NOT NULL,
        "BudgetId" uuid NOT NULL,
        "LineItemCode" text NOT NULL,
        "Description" text NOT NULL,
        "AllocatedAmount" numeric NOT NULL,
        "SpentAmount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "ResponsibleParty" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_budget_line_items" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_budget_line_items_budgets_BudgetId" FOREIGN KEY ("BudgetId") REFERENCES budgets ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE budget_transfers (
        "Id" uuid NOT NULL,
        "SourceBudgetId" uuid NOT NULL,
        "DestinationBudgetId" uuid NOT NULL,
        "Amount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "Justification" text NOT NULL,
        "ApprovedBy" text NOT NULL,
        "ApprovedAtUtc" timestamp with time zone NOT NULL,
        "ExecutedAtUtc" timestamp with time zone NOT NULL,
        "TransferHash" character varying(128) NOT NULL,
        CONSTRAINT "PK_budget_transfers" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_budget_transfers_budgets_SourceBudgetId" FOREIGN KEY ("SourceBudgetId") REFERENCES budgets ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE guarantee_events (
        "Id" uuid NOT NULL,
        "GuaranteeId" uuid NOT NULL,
        "EventType" text NOT NULL,
        "Description" text NOT NULL,
        "Amount" numeric,
        "EventDateUtc" timestamp with time zone NOT NULL,
        "RecordedBy" text NOT NULL,
        "EventHash" text NOT NULL,
        CONSTRAINT "PK_guarantee_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_guarantee_events_sovereign_guarantees_GuaranteeId" FOREIGN KEY ("GuaranteeId") REFERENCES sovereign_guarantees ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE accreditation_reviews (
        "Id" uuid NOT NULL,
        "AccreditationId" uuid NOT NULL,
        "ReviewType" text NOT NULL,
        "ReviewDateUtc" timestamp with time zone NOT NULL,
        "ReviewerId" text NOT NULL,
        "ReviewerName" text NOT NULL,
        "Findings" text NOT NULL,
        "Recommendation" text NOT NULL,
        "RecommendedStatus" integer NOT NULL,
        "ReviewHash" text NOT NULL,
        CONSTRAINT "PK_accreditation_reviews" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_accreditation_reviews_auditor_accreditations_AccreditationId" FOREIGN KEY ("AccreditationId") REFERENCES auditor_accreditations ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE certification_audits (
        "Id" uuid NOT NULL,
        "CertificationId" uuid NOT NULL,
        "AuditType" text NOT NULL,
        "AuditDateUtc" timestamp with time zone NOT NULL,
        "AuditorId" text NOT NULL,
        "AuditorName" text NOT NULL,
        "Findings" text NOT NULL,
        "Conclusion" text NOT NULL,
        "CertificationMaintained" boolean NOT NULL,
        "AuditHash" text NOT NULL,
        CONSTRAINT "PK_certification_audits" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_certification_audits_certifications_CertificationId" FOREIGN KEY ("CertificationId") REFERENCES certifications ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE certification_conditions (
        "Id" uuid NOT NULL,
        "CertificationId" uuid NOT NULL,
        "ConditionCode" text NOT NULL,
        "Description" text NOT NULL,
        "DeadlineUtc" timestamp with time zone,
        "IsMet" boolean NOT NULL,
        "MetAtUtc" timestamp with time zone,
        "Evidence" text,
        CONSTRAINT "PK_certification_conditions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_certification_conditions_certifications_CertificationId" FOREIGN KEY ("CertificationId") REFERENCES certifications ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE requirement_assessments (
        "Id" uuid NOT NULL,
        "ConformityAssessmentId" uuid NOT NULL,
        "RequirementId" uuid NOT NULL,
        "RequirementCode" text NOT NULL,
        "IsConformant" boolean NOT NULL,
        "Evidence" text NOT NULL,
        "NonConformityDetails" text,
        "CorrectiveAction" text,
        "AssessmentHash" text NOT NULL,
        CONSTRAINT "PK_requirement_assessments" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_requirement_assessments_conformity_assessments_ConformityAs~" FOREIGN KEY ("ConformityAssessmentId") REFERENCES conformity_assessments ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE standard_requirements (
        "Id" uuid NOT NULL,
        "StandardId" uuid NOT NULL,
        "RequirementCode" text NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "Criteria" text NOT NULL,
        "EvidenceRequired" text NOT NULL,
        "IsMandatory" boolean NOT NULL,
        "SortOrder" integer NOT NULL,
        "RequirementHash" text NOT NULL,
        CONSTRAINT "PK_standard_requirements" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_standard_requirements_standards_StandardId" FOREIGN KEY ("StandardId") REFERENCES standards ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE waterfall_tier_configs (
        "Id" uuid NOT NULL,
        "WaterfallId" uuid NOT NULL,
        "Tier" integer NOT NULL,
        "TierOrder" integer NOT NULL,
        "TierName" text NOT NULL,
        "Description" text NOT NULL,
        "MaximumAbsorption" numeric,
        "AbsorptionPercentage" numeric,
        "Currency" text,
        "FundingSource" text NOT NULL,
        "FundingSourceId" text,
        "RequiresApproval" boolean NOT NULL,
        "ApprovalAuthority" text,
        "TierHash" text NOT NULL,
        CONSTRAINT "PK_waterfall_tier_configs" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_waterfall_tier_configs_default_waterfalls_WaterfallId" FOREIGN KEY ("WaterfallId") REFERENCES default_waterfalls ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE claim_documents (
        "Id" uuid NOT NULL,
        "ClaimId" uuid NOT NULL,
        "DocumentType" text NOT NULL,
        "Description" text NOT NULL,
        "StorageReference" text NOT NULL,
        "DocumentHash" text NOT NULL,
        "UploadedAtUtc" timestamp with time zone NOT NULL,
        "UploadedBy" text NOT NULL,
        CONSTRAINT "PK_claim_documents" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_claim_documents_insurance_claims_ClaimId" FOREIGN KEY ("ClaimId") REFERENCES insurance_claims ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE claim_payments (
        "Id" uuid NOT NULL,
        "ClaimId" uuid NOT NULL,
        "PaymentNumber" text NOT NULL,
        "Amount" numeric NOT NULL,
        "Currency" text NOT NULL,
        "PaymentMethod" text NOT NULL,
        "PaymentReference" text NOT NULL,
        "PaidAtUtc" timestamp with time zone NOT NULL,
        "PaidBy" text NOT NULL,
        "FundedFromTier" integer,
        "PaymentHash" text NOT NULL,
        CONSTRAINT "PK_claim_payments" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_claim_payments_insurance_claims_ClaimId" FOREIGN KEY ("ClaimId") REFERENCES insurance_claims ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE TABLE coverage_conditions (
        "Id" uuid NOT NULL,
        "CoverageId" uuid NOT NULL,
        "ConditionCode" text NOT NULL,
        "Description" text NOT NULL,
        "Requirement" text NOT NULL,
        "IsMandatory" boolean NOT NULL,
        CONSTRAINT "PK_coverage_conditions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_coverage_conditions_insurance_coverages_CoverageId" FOREIGN KEY ("CoverageId") REFERENCES insurance_coverages ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_accreditation_reviews_AccreditationId" ON accreditation_reviews ("AccreditationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_affected_creditors_ResolutionActionId" ON affected_creditors ("ResolutionActionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_agreement_signatures_AgreementId" ON agreement_signatures ("AgreementId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_arbitration_courts_Code" ON arbitration_courts ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_arbitration_rulings_ArbitrationCourtId" ON arbitration_rulings ("ArbitrationCourtId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_arbitration_rulings_DisputeId" ON arbitration_rulings ("DisputeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_arbitration_rulings_IssuedAtUtc" ON arbitration_rulings ("IssuedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_arbitration_rulings_RulingNumber" ON arbitration_rulings ("RulingNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_arbitrators_ArbitrationCourtId" ON arbitrators ("ArbitrationCourtId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_arbitrators_ArbitratorNumber" ON arbitrators ("ArbitratorNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_asset_valuations_AssetId" ON asset_valuations ("AssetId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_audit_authorities_Code" ON audit_authorities ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_engagements_AuditAuthorityId" ON audit_engagements ("AuditAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_engagements_AuditeeId" ON audit_engagements ("AuditeeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_engagements_AuditType" ON audit_engagements ("AuditType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_audit_engagements_EngagementNumber" ON audit_engagements ("EngagementNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_evidences_EngagementId" ON audit_evidences ("EngagementId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_evidences_ForensicInvestigationId" ON audit_evidences ("ForensicInvestigationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_findings_EngagementId" ON audit_findings ("EngagementId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_reports_AuditAuthorityId" ON audit_reports ("AuditAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_reports_IsPublished" ON audit_reports ("IsPublished");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_reports_PublishedAtUtc" ON audit_reports ("PublishedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_audit_reports_ReportNumber" ON audit_reports ("ReportNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_audit_team_members_EngagementId" ON audit_team_members ("EngagementId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_auditor_accreditations_AccreditationNumber" ON auditor_accreditations ("AccreditationNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_auditor_accreditations_StandardsAuthorityId" ON auditor_accreditations ("StandardsAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_beneficial_ownerships_BeneficialOwnerId" ON beneficial_ownerships ("BeneficialOwnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_beneficial_ownerships_CustodialTrustId" ON beneficial_ownerships ("CustodialTrustId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_beneficial_ownerships_LegalOwnerId" ON beneficial_ownerships ("LegalOwnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_beneficial_ownerships_OwnershipNumber" ON beneficial_ownerships ("OwnershipNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_budget_line_items_BudgetId" ON budget_line_items ("BudgetId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_budget_transfers_SourceBudgetId" ON budget_transfers ("SourceBudgetId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_budgets_BudgetCode" ON budgets ("BudgetCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_budgets_Category" ON budgets ("Category");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_budgets_FiscalYearStart" ON budgets ("FiscalYearStart");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_budgets_TreasuryId" ON budgets ("TreasuryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_capital_rules_RuleCode" ON capital_rules ("RuleCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_central_banks_Code" ON central_banks ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_certification_audits_CertificationId" ON certification_audits ("CertificationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_certification_conditions_CertificationId" ON certification_conditions ("CertificationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_certifications_CertificationNumber" ON certifications ("CertificationNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_certifications_CertifiedEntityId" ON certifications ("CertifiedEntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_certifications_ExpiryDateUtc" ON certifications ("ExpiryDateUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_certifications_StandardsAuthorityId" ON certifications ("StandardsAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_certifications_Status" ON certifications ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_chamber_members_ChamberId" ON chamber_members ("ChamberId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_chamber_votes_ChamberId" ON chamber_votes ("ChamberId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_chamber_votes_ProposalId" ON chamber_votes ("ProposalId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_chambers_DaoId" ON chambers ("DaoId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_claim_documents_ClaimId" ON claim_documents ("ClaimId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_claim_payments_ClaimId" ON claim_payments ("ClaimId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_commonwealth_reserves_Code" ON commonwealth_reserves ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_conformity_assessments_AssessedEntityId" ON conformity_assessments ("AssessedEntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_conformity_assessments_AssessmentNumber" ON conformity_assessments ("AssessmentNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_conformity_assessments_IsConformant" ON conformity_assessments ("IsConformant");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_conformity_assessments_StandardsAuthorityId" ON conformity_assessments ("StandardsAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_constitutional_events_DaoId" ON constitutional_events ("DaoId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_constitutional_events_DetectedAtUtc" ON constitutional_events ("DetectedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_constitutional_events_EventNumber" ON constitutional_events ("EventNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_constitutional_events_EventType" ON constitutional_events ("EventType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_constitutional_events_IsActive" ON constitutional_events ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_correspondent_relationships_RelationshipCode" ON correspondent_relationships ("RelationshipCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_coverage_conditions_CoverageId" ON coverage_conditions ("CoverageId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_custodial_trusts_Code" ON custodial_trusts ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_default_waterfalls_InsuranceFundId" ON default_waterfalls ("InsuranceFundId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_default_waterfalls_WaterfallCode" ON default_waterfalls ("WaterfallCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_dispute_documents_DisputeId" ON dispute_documents ("DisputeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_dispute_hearings_DisputeId" ON dispute_hearings ("DisputeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_dispute_submissions_DisputeId" ON dispute_submissions ("DisputeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_disputes_ArbitrationCourtId" ON disputes ("ArbitrationCourtId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_disputes_CaseNumber" ON disputes ("CaseNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_disputes_ClaimantId" ON disputes ("ClaimantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_disputes_FiledAtUtc" ON disputes ("FiledAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_disputes_RespondentId" ON disputes ("RespondentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_disputes_Status" ON disputes ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_disputes_Type" ON disputes ("Type");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_emergency_frameworks_DaoId" ON emergency_frameworks ("DaoId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_enforcement_actions_ActionNumber" ON enforcement_actions ("ActionNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_enforcement_actions_IsExecuted" ON enforcement_actions ("IsExecuted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_enforcement_actions_RulingId" ON enforcement_actions ("RulingId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_enforcement_actions_TargetEntityId" ON enforcement_actions ("TargetEntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_forensic_access_requests_InvestigationId" ON forensic_access_requests ("InvestigationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_forensic_investigations_AuditAuthorityId" ON forensic_investigations ("AuditAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_forensic_investigations_InvestigationNumber" ON forensic_investigations ("InvestigationNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_forensic_investigations_IsCompleted" ON forensic_investigations ("IsCompleted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_forensic_investigations_SubjectId" ON forensic_investigations ("SubjectId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_governance_audits_AuditAuthorityId" ON governance_audits ("AuditAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_governance_audits_AuditNumber" ON governance_audits ("AuditNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_governance_controls_GovernanceAuditId" ON governance_controls ("GovernanceAuditId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_governance_proposals_DaoId" ON governance_proposals ("DaoId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_governance_proposals_ProposalNumber" ON governance_proposals ("ProposalNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_governance_proposals_SponsorId" ON governance_proposals ("SponsorId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_governance_proposals_Status" ON governance_proposals ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_governance_proposals_SubmittedAtUtc" ON governance_proposals ("SubmittedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_guarantee_events_GuaranteeId" ON guarantee_events ("GuaranteeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_insurance_claims_ClaimantId" ON insurance_claims ("ClaimantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_insurance_claims_ClaimNumber" ON insurance_claims ("ClaimNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_insurance_claims_ClaimStatus" ON insurance_claims ("ClaimStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_insurance_claims_FiledAtUtc" ON insurance_claims ("FiledAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_insurance_claims_InsuranceFundId" ON insurance_claims ("InsuranceFundId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_insurance_contributions_ContributionNumber" ON insurance_contributions ("ContributionNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_insurance_contributions_InsuranceFundId" ON insurance_contributions ("InsuranceFundId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_insurance_coverages_CoverageCode" ON insurance_coverages ("CoverageCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_insurance_coverages_InsuranceFundId" ON insurance_coverages ("InsuranceFundId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_license_conditions_LicenseId" ON license_conditions ("LicenseId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_license_reviews_LicenseId" ON license_reviews ("LicenseId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_licenses_CentralBankId" ON licenses ("CentralBankId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_licenses_ExpiryDateUtc" ON licenses ("ExpiryDateUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_licenses_LicenseeId" ON licenses ("LicenseeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_licenses_LicenseNumber" ON licenses ("LicenseNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_licenses_Status" ON licenses ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_liquidity_backstop_drawdowns_DrawdownNumber" ON liquidity_backstop_drawdowns ("DrawdownNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_liquidity_backstop_drawdowns_ReserveId" ON liquidity_backstop_drawdowns ("ReserveId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_lolr_drawdowns_FacilityId" ON lolr_drawdowns ("FacilityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_lolr_facilities_CentralBankId" ON lolr_facilities ("CentralBankId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_lolr_facilities_FacilityNumber" ON lolr_facilities ("FacilityNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_lolr_repayments_FacilityId" ON lolr_repayments ("FacilityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_member_accounts_MemberId" ON member_accounts ("MemberId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_member_contacts_MemberId" ON member_contacts ("MemberId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_monetary_policy_decisions_CentralBankId" ON monetary_policy_decisions ("CentralBankId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_monetary_policy_decisions_DecisionNumber" ON monetary_policy_decisions ("DecisionNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_network_agreements_AgreementNumber" ON network_agreements ("AgreementNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_agreements_NetworkId" ON network_agreements ("NetworkId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_members_JoinedAtUtc" ON network_members ("JoinedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_network_members_MemberCode" ON network_members ("MemberCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_members_MemberType" ON network_members ("MemberType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_members_NetworkId" ON network_members ("NetworkId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_services_NetworkId" ON network_services ("NetworkId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_network_services_ServiceCode" ON network_services ("ServiceCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_settlements_NetworkId" ON network_settlements ("NetworkId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_settlements_SettlementDateUtc" ON network_settlements ("SettlementDateUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_network_settlements_SettlementNumber" ON network_settlements ("SettlementNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_network_settlements_SettlementStatus" ON network_settlements ("SettlementStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_payout_automation_rules_RuleCode" ON payout_automation_rules ("RuleCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_peoples_bank_networks_Code" ON peoples_bank_networks ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_proof_of_reserves_AttestationDateUtc" ON proof_of_reserves ("AttestationDateUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_proof_of_reserves_AttestationNumber" ON proof_of_reserves ("AttestationNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_proof_of_reserves_IsPublished" ON proof_of_reserves ("IsPublished");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_proof_of_reserves_ReserveId" ON proof_of_reserves ("ReserveId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_proof_of_reserves_asset_lines_ProofOfReservesId" ON proof_of_reserves_asset_lines ("ProofOfReservesId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_proposal_amendments_ProposalId" ON proposal_amendments ("ProposalId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_rebalancing_trades_RebalancingId" ON rebalancing_trades ("RebalancingId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_rehypothecation_controls_ControlNumber" ON rehypothecation_controls ("ControlNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_rehypothecation_controls_CustodialTrustId" ON rehypothecation_controls ("CustodialTrustId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_rehypothecation_events_RehypothecationControlId" ON rehypothecation_events ("RehypothecationControlId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_requirement_assessments_ConformityAssessmentId" ON requirement_assessments ("ConformityAssessmentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_reserve_allocations_AllocationCode" ON reserve_allocations ("AllocationCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_reserve_allocations_TreasuryId" ON reserve_allocations ("TreasuryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_reserve_assets_AssetCode" ON reserve_assets ("AssetCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_reserve_assets_AssetType" ON reserve_assets ("AssetType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_reserve_assets_ReserveId" ON reserve_assets ("ReserveId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_reserve_assets_ValuationCurrency" ON reserve_assets ("ValuationCurrency");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_reserve_rebalancings_RebalancingNumber" ON reserve_rebalancings ("RebalancingNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_reserve_rebalancings_ReserveId" ON reserve_rebalancings ("ReserveId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_resolution_actions_ActionNumber" ON resolution_actions ("ActionNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_resolution_actions_ActionType" ON resolution_actions ("ActionType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_resolution_actions_CentralBankId" ON resolution_actions ("CentralBankId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_resolution_actions_TargetEntityId" ON resolution_actions ("TargetEntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_resolution_milestones_ResolutionActionId" ON resolution_milestones ("ResolutionActionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_ruling_orders_RulingId" ON ruling_orders ("RulingId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_settlement_instructions_SettlementId" ON settlement_instructions ("SettlementId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_settlement_positions_SettlementId" ON settlement_positions ("SettlementId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_sovereign_daos_CreatedAtUtc" ON sovereign_daos ("CreatedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_sovereign_daos_IsActive" ON sovereign_daos ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_sovereign_daos_Name" ON sovereign_daos ("Name");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_sovereign_guarantees_BeneficiaryId" ON sovereign_guarantees ("BeneficiaryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_sovereign_guarantees_GuaranteeNumber" ON sovereign_guarantees ("GuaranteeNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_sovereign_guarantees_TreasuryId" ON sovereign_guarantees ("TreasuryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_sovereign_guarantees_Type" ON sovereign_guarantees ("Type");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_sovereign_treasuries_Code" ON sovereign_treasuries ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_standard_requirements_StandardId" ON standard_requirements ("StandardId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_standards_StandardCode" ON standards ("StandardCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_standards_StandardsAuthorityId" ON standards ("StandardsAuthorityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_standards_authorities_Code" ON standards_authorities ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_supervisory_actions_ActionNumber" ON supervisory_actions ("ActionNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_supervisory_actions_ActionType" ON supervisory_actions ("ActionType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_supervisory_actions_CentralBankId" ON supervisory_actions ("CentralBankId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_supervisory_actions_TargetEntityId" ON supervisory_actions ("TargetEntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_supervisory_findings_SupervisoryActionId" ON supervisory_findings ("SupervisoryActionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_systemic_insurance_funds_Code" ON systemic_insurance_funds ("Code");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_title_encumbrances_TitleRegistrationId" ON title_encumbrances ("TitleRegistrationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_title_registrations_CustodialTrustId" ON title_registrations ("CustodialTrustId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_title_registrations_IsActive" ON title_registrations ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_title_registrations_LegalOwnerId" ON title_registrations ("LegalOwnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_title_registrations_TitleNumber" ON title_registrations ("TitleNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_title_registrations_TitleType" ON title_registrations ("TitleType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_title_transfers_TitleRegistrationId" ON title_transfers ("TitleRegistrationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_treasury_transactions_TransactionReference" ON treasury_transactions ("TransactionReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_treasury_transactions_TreasuryId" ON treasury_transactions ("TreasuryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_vault_attestation_lines_VaultAttestationId" ON vault_attestation_lines ("VaultAttestationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_vault_attestations_AttestationNumber" ON vault_attestations ("AttestationNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_vault_attestations_CustodialTrustId" ON vault_attestations ("CustodialTrustId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE UNIQUE INDEX "IX_waterfall_executions_ExecutionNumber" ON waterfall_executions ("ExecutionNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_waterfall_executions_TriggerEntityId" ON waterfall_executions ("TriggerEntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_waterfall_executions_TriggerEvent" ON waterfall_executions ("TriggerEvent");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_waterfall_tier_configs_WaterfallId" ON waterfall_tier_configs ("WaterfallId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    CREATE INDEX "IX_waterfall_tier_executions_WaterfallExecutionId" ON waterfall_tier_executions ("WaterfallExecutionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124025508_InitialSovereignSchema') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260124025508_InitialSovereignSchema', '9.0.13');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203928_SyncAllPendingModelChanges') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214203928_SyncAllPendingModelChanges', '9.0.13');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214659_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214659_EFSyncUpdate', '9.0.13');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034427_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034427_WorldExpertEnhancement', '9.0.13');
    END IF;
END $EF$;
COMMIT;

