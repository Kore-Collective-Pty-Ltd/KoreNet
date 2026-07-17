CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "AuditHashChains" (
        "Id" uuid NOT NULL,
        "ChainId" text NOT NULL,
        "ChainName" text NOT NULL,
        "Layer" integer NOT NULL,
        "GenesisHash" text NOT NULL,
        "HeadHash" text NOT NULL,
        "MerkleRoot" text NOT NULL,
        "BlockCount" bigint NOT NULL,
        "LastBlockNumber" bigint NOT NULL,
        "IsActive" boolean NOT NULL,
        "IsSealed" boolean NOT NULL,
        "SealedAtUtc" timestamp with time zone,
        "SealedBy" text,
        "SealSignature" text,
        "SealReason" text,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "LastBlockAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "HashAlgorithm" text NOT NULL,
        CONSTRAINT "PK_AuditHashChains" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "CapitalImpact" (
        "Id" uuid NOT NULL,
        "EntryId" uuid NOT NULL,
        "RwaAmount" numeric NOT NULL,
        "RiskWeight" numeric NOT NULL,
        "ImpactClass" integer NOT NULL,
        "LiquidityUsage" numeric NOT NULL,
        "LcrImpact" numeric NOT NULL,
        "NsfrImpact" numeric NOT NULL,
        "ExposureAmount" numeric NOT NULL,
        "ExposureAtDefault" numeric NOT NULL,
        "ProbabilityOfDefault" numeric NOT NULL,
        "LossGivenDefault" numeric NOT NULL,
        "ExpectedLoss" numeric NOT NULL,
        "UnexpectedLoss" numeric NOT NULL,
        "AssessedAtUtc" timestamp with time zone NOT NULL,
        "AssessedBy" text NOT NULL,
        CONSTRAINT "PK_CapitalImpact" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "InstitutionalIdentities" (
        "Id" uuid NOT NULL,
        "InstitutionCode" text NOT NULL,
        "InstitutionName" text NOT NULL,
        "InstitutionType" text NOT NULL,
        "Lei" text,
        "BicCode" text,
        "Jurisdiction" text NOT NULL,
        "RegulatoryStatus" text NOT NULL,
        "IsActive" boolean NOT NULL,
        "IsSuspended" boolean NOT NULL,
        "SuspensionReason" text,
        "SuspendedAtUtc" timestamp with time zone,
        "SuspendedBy" text,
        "Country" text,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "ModifiedBy" text NOT NULL,
        CONSTRAINT "PK_InstitutionalIdentities" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "LiquidityFacilities" (
        "Id" uuid NOT NULL,
        "FacilityCode" text NOT NULL,
        "Name" text NOT NULL,
        "FacilityType" integer NOT NULL,
        "PrincipalInstitutionId" text NOT NULL,
        "PrincipalInstitutionName" text NOT NULL,
        "Currency" text NOT NULL,
        "TotalLimit" numeric(28,8) NOT NULL,
        "UtilizedAmount" numeric(28,8) NOT NULL,
        "SingleCounterpartyLimit" numeric(28,8) NOT NULL,
        "ConnectedCounterpartyLimit" numeric(28,8) NOT NULL,
        "DailyDrawdownLimit" numeric(28,8) NOT NULL,
        "CurrentDailyDrawdown" numeric(28,8) NOT NULL,
        "Pricing_BaseRate" text NOT NULL,
        "Pricing_BaseRateValue" numeric(18,8) NOT NULL,
        "Pricing_SpreadBps" numeric(18,4) NOT NULL,
        "Pricing_CommitmentFeeBps" numeric(18,4) NOT NULL,
        "Pricing_UtilizationFeeBps" numeric(18,4) NOT NULL,
        "Pricing_UtilizationFeeThreshold" numeric(18,4) NOT NULL,
        "Pricing_ArrangementFee" numeric(28,8) NOT NULL,
        "Pricing_AnnualFacilityFee" numeric(28,8) NOT NULL,
        "Pricing_DayCountConvention" text NOT NULL,
        "Pricing_InterestFrequency" text NOT NULL,
        "Ageing_MaxTenorDays" integer NOT NULL,
        "Ageing_GracePeriodDays" integer NOT NULL,
        "Ageing_OverduePenaltyBps" numeric(18,4) NOT NULL,
        "IsActive" boolean NOT NULL,
        "IsFrozen" boolean NOT NULL,
        "FreezeReason" text,
        "FrozenAtUtc" timestamp with time zone,
        "FrozenBy" text,
        "EffectiveDate" timestamp with time zone NOT NULL,
        "ExpiryDate" timestamp with time zone,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "ModifiedBy" text NOT NULL,
        CONSTRAINT "PK_LiquidityFacilities" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "SentinelAlerts" (
        "Id" uuid NOT NULL,
        "AlertReference" text NOT NULL,
        "AlertType" integer NOT NULL,
        "Severity" integer NOT NULL,
        "Title" text NOT NULL,
        "Description" text NOT NULL,
        "Amount" numeric(28,8),
        "AffectedKoreIds" jsonb NOT NULL,
        "Tags" jsonb NOT NULL,
        "RelatedEntryId" uuid,
        "RelatedKoreId" text,
        "RelatedFacilityId" uuid,
        "RelatedInstitutionId" uuid,
        "ActorId" text,
        "ActorName" text,
        "ActorIpAddress" text,
        "Status" integer NOT NULL,
        "IsAcknowledged" boolean NOT NULL,
        "AcknowledgedBy" text,
        "AcknowledgedAtUtc" timestamp with time zone,
        "IsResolved" boolean NOT NULL,
        "ResolvedBy" text,
        "ResolvedAtUtc" timestamp with time zone,
        "ResolutionNotes" text,
        "IsFalsePositive" boolean NOT NULL,
        "FalsePositiveReason" text,
        "FalsePositiveMarkedBy" text,
        "FalsePositiveMarkedAtUtc" timestamp with time zone,
        "AssignedTo" text,
        "AssignedBy" text,
        "AssignedAtUtc" timestamp with time zone,
        "EscalationTier" integer NOT NULL,
        "EscalatedBy" text,
        "EscalatedAtUtc" timestamp with time zone,
        "EscalationReason" text,
        "Resolution" text,
        "ClosedBy" text,
        "ClosedAtUtc" timestamp with time zone,
        "CloseReason" text,
        "DetectionRule" text NOT NULL,
        "DetectionRuleVersion" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "UpdatedAtUtc" timestamp with time zone NOT NULL,
        "AlertHash" text NOT NULL,
        "Metadata" text,
        CONSTRAINT "PK_SentinelAlerts" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "SentinelDetectionRules" (
        "Id" uuid NOT NULL,
        "RuleId" text NOT NULL,
        "RuleName" text NOT NULL,
        "RuleDescription" text NOT NULL,
        "RuleVersion" text NOT NULL,
        "AlertType" integer NOT NULL,
        "DefaultSeverity" integer NOT NULL,
        "DetectionLogic" text NOT NULL,
        "QueryLanguage" text,
        "Query" text,
        "ThresholdCount" integer NOT NULL,
        "ThresholdWindowMinutes" integer NOT NULL,
        "IsEnabled" boolean NOT NULL,
        "RequiresApproval" boolean NOT NULL,
        "AutomatedActions" integer[] NOT NULL,
        "NotificationChannels" text[] NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "ModifiedBy" text NOT NULL,
        "EnabledBy" text,
        "EnabledAtUtc" timestamp with time zone,
        "DisabledBy" text,
        "DisabledAtUtc" timestamp with time zone,
        "DisabledReason" text,
        CONSTRAINT "PK_SentinelDetectionRules" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "SigningSessions" (
        "Id" uuid NOT NULL,
        "MandateId" uuid NOT NULL,
        "EntryId" uuid NOT NULL,
        "InstitutionId" uuid NOT NULL,
        "SessionReference" text NOT NULL,
        "Status" integer NOT NULL,
        "RequiredSignatures" integer NOT NULL,
        "CollectedSignatures" integer NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "InitiatedAtUtc" timestamp with time zone NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "ExpiresAtUtc" timestamp with time zone,
        "InitiatedBy" text NOT NULL,
        "RejectionReason" text,
        CONSTRAINT "PK_SigningSessions" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "SovereignRepositoryEntries" (
        "Id" uuid NOT NULL,
        "RepositoryId" text NOT NULL,
        "EntryReference" text NOT NULL,
        "EntryType" text NOT NULL,
        "SourceChainId" uuid,
        "SourceBlockNumber" bigint,
        "SourceBlockHash" text NOT NULL,
        "ContentHash" text NOT NULL,
        "ContentSummary" text,
        "PublishedAtUtc" timestamp with time zone NOT NULL,
        "PublishedBy" text NOT NULL,
        "IsPublic" boolean NOT NULL,
        "AccessRestrictions" text,
        "ExternalUrl" text,
        "IpfsHash" text,
        "BlockchainAnchor" text,
        "LickSignature" text,
        "Tags" jsonb NOT NULL,
        CONSTRAINT "PK_SovereignRepositoryEntries" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "AuditBlocks" (
        "Id" uuid NOT NULL,
        "ChainId" uuid NOT NULL,
        "BlockNumber" bigint NOT NULL,
        "BlockHash" text NOT NULL,
        "PreviousBlockHash" text NOT NULL,
        "MerkleRoot" text NOT NULL,
        "TimestampUtc" timestamp with time zone NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "EntryCount" integer NOT NULL,
        "BlockSizeBytes" bigint NOT NULL,
        "CreatedBy" text NOT NULL,
        "LickSignature" text,
        "Nonce" bigint NOT NULL,
        "IsVerified" boolean NOT NULL,
        "LastVerifiedAtUtc" timestamp with time zone,
        "VerificationResult" text,
        CONSTRAINT "PK_AuditBlocks" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_AuditBlocks_AuditHashChains_ChainId" FOREIGN KEY ("ChainId") REFERENCES "AuditHashChains" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "ChainCheckpoints" (
        "Id" uuid NOT NULL,
        "ChainId" uuid NOT NULL,
        "BlockNumber" bigint NOT NULL,
        "BlockHash" text NOT NULL,
        "MerkleRoot" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "CheckpointAtUtc" timestamp with time zone NOT NULL,
        "CheckpointedBy" text NOT NULL,
        "ExternalAnchor" text,
        "ExternalAnchorType" text,
        "ExternalAnchorTxHash" text,
        "IsVerified" boolean NOT NULL,
        "VerifiedAtUtc" timestamp with time zone,
        "VerifiedBy" text,
        "AuditHashChainId" uuid,
        CONSTRAINT "PK_ChainCheckpoints" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_ChainCheckpoints_AuditHashChains_AuditHashChainId" FOREIGN KEY ("AuditHashChainId") REFERENCES "AuditHashChains" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "LedgerEntries" (
        "Id" uuid NOT NULL,
        "KoreId" text NOT NULL,
        "ParentEntryId" uuid,
        "CorrelationId" text NOT NULL,
        "Uetr" text,
        "Layer" integer NOT NULL,
        "LegalStatus" integer NOT NULL,
        "PromotionState" integer NOT NULL,
        "RecognitionState" integer NOT NULL,
        "EntryType" text NOT NULL,
        "Amount" numeric(28,8) NOT NULL,
        "OriginalAmount" numeric(28,8),
        "ExchangeRate" numeric(18,8),
        "Currency" text NOT NULL,
        "SourceAccountId" text NOT NULL,
        "TargetAccountId" text NOT NULL,
        "ValueDate" timestamp with time zone NOT NULL,
        "BookingDate" timestamp with time zone NOT NULL,
        "Narrative" text NOT NULL,
        "ExternalReference" text,
        "InternalReference" text NOT NULL,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "RecognizedAtUtc" timestamp with time zone,
        "PromotedAtUtc" timestamp with time zone,
        "SettledAtUtc" timestamp with time zone,
        "ImmutableAtUtc" timestamp with time zone,
        "CreatedBy" text NOT NULL,
        "ModifiedBy" text NOT NULL,
        "EntryHash" text NOT NULL,
        "PreviousEntryHash" text,
        "MerkleRoot" text,
        "LickSignature" text,
        "SequenceNumber" bigint NOT NULL,
        "Version" integer NOT NULL,
        "Metadata" jsonb,
        "SourceVaultId" text,
        "DestinationVaultId" text,
        "IsDeleted" boolean NOT NULL,
        "DeletedAtUtc" timestamp with time zone,
        "DeletedBy" text,
        "DeletionReason" text,
        "CapitalImpactId" uuid,
        CONSTRAINT "PK_LedgerEntries" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_LedgerEntries_CapitalImpact_CapitalImpactId" FOREIGN KEY ("CapitalImpactId") REFERENCES "CapitalImpact" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "StressTestResult" (
        "Id" uuid NOT NULL,
        "ScenarioType" integer NOT NULL,
        "ScenarioName" text NOT NULL,
        "StressedRwa" numeric NOT NULL,
        "StressedExposure" numeric NOT NULL,
        "StressedLoss" numeric NOT NULL,
        "CapitalShortfall" numeric NOT NULL,
        "LiquidityShortfall" numeric NOT NULL,
        "PassesThreshold" boolean NOT NULL,
        "Notes" text,
        "CalculatedAtUtc" timestamp with time zone NOT NULL,
        "CapitalImpactId" uuid,
        CONSTRAINT "PK_StressTestResult" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_StressTestResult_CapitalImpact_CapitalImpactId" FOREIGN KEY ("CapitalImpactId") REFERENCES "CapitalImpact" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "AuthorizedSignatories" (
        "Id" uuid NOT NULL,
        "InstitutionId" uuid NOT NULL,
        "UserId" text NOT NULL,
        "UserName" text NOT NULL,
        "Email" text NOT NULL,
        "Title" text NOT NULL,
        "Role" integer NOT NULL,
        "SigningAuthority" text NOT NULL,
        "SigningLimit" numeric(28,8),
        "SigningLimitCurrency" text,
        "IsActive" boolean NOT NULL,
        "IsSuspended" boolean NOT NULL,
        "SuspensionReason" text,
        "SuspendedAtUtc" timestamp with time zone,
        "SuspendedBy" text,
        "EffectiveFrom" timestamp with time zone NOT NULL,
        "EffectiveTo" timestamp with time zone,
        "PublicKeyFingerprint" text,
        "LickPublicKey" text,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "ModifiedBy" text NOT NULL,
        CONSTRAINT "PK_AuthorizedSignatories" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_AuthorizedSignatories_InstitutionalIdentities_InstitutionId" FOREIGN KEY ("InstitutionId") REFERENCES "InstitutionalIdentities" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "RoleAssignments" (
        "Id" uuid NOT NULL,
        "InstitutionId" uuid NOT NULL,
        "UserId" text NOT NULL,
        "UserName" text NOT NULL,
        "Role" integer NOT NULL,
        "Permissions" jsonb NOT NULL,
        "IsActive" boolean NOT NULL,
        "EffectiveFrom" timestamp with time zone NOT NULL,
        "EffectiveTo" timestamp with time zone,
        "AssignedBy" text,
        "AssignedAtUtc" timestamp with time zone,
        "RevokedBy" text,
        "RevokedAtUtc" timestamp with time zone,
        "RevocationReason" text,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_RoleAssignments" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_RoleAssignments_InstitutionalIdentities_InstitutionId" FOREIGN KEY ("InstitutionId") REFERENCES "InstitutionalIdentities" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "SigningMandates" (
        "Id" uuid NOT NULL,
        "InstitutionId" uuid NOT NULL,
        "MandateCode" text NOT NULL,
        "MandateName" text NOT NULL,
        "OperationType" text NOT NULL,
        "ThresholdType" integer NOT NULL,
        "RequiredSignatures" integer NOT NULL,
        "TotalSignatories" integer NOT NULL,
        "AmountThreshold" numeric(28,8),
        "AmountThresholdCurrency" text,
        "RequiredRoles" jsonb NOT NULL,
        "RequiresDualControl" boolean NOT NULL,
        "RequiresSegregationOfDuties" boolean NOT NULL,
        "TimeoutMinutes" integer,
        "IsActive" boolean NOT NULL,
        "EffectiveFrom" timestamp with time zone NOT NULL,
        "EffectiveTo" timestamp with time zone,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "CreatedBy" text NOT NULL,
        "ModifiedBy" text NOT NULL,
        CONSTRAINT "PK_SigningMandates" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_SigningMandates_InstitutionalIdentities_InstitutionId" FOREIGN KEY ("InstitutionId") REFERENCES "InstitutionalIdentities" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "AgeingBucket" (
        "FacilityAgeingLiquidityFacilityId" uuid NOT NULL,
        "Id" integer GENERATED BY DEFAULT AS IDENTITY,
        "Name" text NOT NULL,
        "BucketName" text NOT NULL,
        "MinDays" integer NOT NULL,
        "MaxDays" integer NOT NULL,
        "FromDays" integer NOT NULL,
        "ToDays" integer NOT NULL,
        "Amount" numeric(28,8) NOT NULL,
        "Count" integer NOT NULL,
        CONSTRAINT "PK_AgeingBucket" PRIMARY KEY ("FacilityAgeingLiquidityFacilityId", "Id"),
        CONSTRAINT "FK_AgeingBucket_LiquidityFacilities_FacilityAgeingLiquidityFac~" FOREIGN KEY ("FacilityAgeingLiquidityFacilityId") REFERENCES "LiquidityFacilities" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "CounterpartyExposures" (
        "Id" uuid NOT NULL,
        "FacilityId" uuid NOT NULL,
        "CounterpartyId" text NOT NULL,
        "CounterpartyName" text NOT NULL,
        "CounterpartyType" text NOT NULL,
        "Currency" text NOT NULL,
        "CurrentExposure" numeric(28,8) NOT NULL,
        "PotentialExposure" numeric(28,8) NOT NULL,
        "ExposureLimit" numeric(28,8) NOT NULL,
        "UtilizationPercentage" numeric(18,4) NOT NULL,
        "LastUpdatedUtc" timestamp with time zone NOT NULL,
        "RiskRating" text,
        "ConnectedCounterpartyIds" text[] NOT NULL,
        CONSTRAINT "PK_CounterpartyExposures" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_CounterpartyExposures_LiquidityFacilities_FacilityId" FOREIGN KEY ("FacilityId") REFERENCES "LiquidityFacilities" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "FacilityDrawdowns" (
        "Id" uuid NOT NULL,
        "FacilityId" uuid NOT NULL,
        "DrawdownReference" text NOT NULL,
        "BorrowerId" text NOT NULL,
        "BorrowerName" text NOT NULL,
        "CounterpartyId" text NOT NULL,
        "CounterpartyName" text NOT NULL,
        "Amount" numeric(28,8) NOT NULL,
        "Currency" text NOT NULL,
        "DrawdownDate" timestamp with time zone NOT NULL,
        "RepaymentDate" timestamp with time zone NOT NULL,
        "ExpectedRepaymentDate" timestamp with time zone,
        "ActualRepaymentDate" timestamp with time zone,
        "LastRepaymentDate" timestamp with time zone,
        "TenorDays" integer NOT NULL,
        "InterestRate" numeric(18,8) NOT NULL,
        "AccruedInterest" numeric(28,8) NOT NULL,
        "RepaidAmount" numeric(28,8) NOT NULL,
        "OutstandingAmount" numeric(28,8) NOT NULL,
        "Status" integer NOT NULL,
        "IsRepaid" boolean NOT NULL,
        "RepaidAtUtc" timestamp with time zone,
        "Purpose" text NOT NULL,
        "DrawnBy" text,
        "LinkedEntryId" uuid,
        "LickSignature" text,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        "MaturityDate" timestamp with time zone,
        CONSTRAINT "PK_FacilityDrawdowns" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_FacilityDrawdowns_LiquidityFacilities_FacilityId" FOREIGN KEY ("FacilityId") REFERENCES "LiquidityFacilities" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "LiquidityDeposits" (
        "Id" uuid NOT NULL,
        "FacilityId" uuid NOT NULL,
        "DepositReference" text NOT NULL,
        "DepositorId" text NOT NULL,
        "DepositorName" text NOT NULL,
        "SourceAccountId" text NOT NULL,
        "SourceAccountName" text NOT NULL,
        "ExternalReference" text,
        "Amount" numeric(28,8) NOT NULL,
        "Currency" text NOT NULL,
        "DepositDate" timestamp with time zone NOT NULL,
        "ValueDate" timestamp with time zone,
        "MaturityDate" timestamp with time zone NOT NULL,
        "RecognitionState" integer NOT NULL,
        "RecognizedAtUtc" timestamp with time zone,
        "RecognizedBy" text,
        "InterestRate" numeric(18,8) NOT NULL,
        "AccruedInterest" numeric(28,8) NOT NULL,
        "IsRollover" boolean NOT NULL,
        "IsActive" boolean NOT NULL,
        "PreviousDepositId" uuid,
        "LickSignature" text,
        "CreatedAtUtc" timestamp with time zone NOT NULL,
        "ModifiedAtUtc" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_LiquidityDeposits" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_LiquidityDeposits_LiquidityFacilities_FacilityId" FOREIGN KEY ("FacilityId") REFERENCES "LiquidityFacilities" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "AlertEvidence" (
        "Id" uuid NOT NULL,
        "AlertId" uuid NOT NULL,
        "EvidenceType" text NOT NULL,
        "EvidenceDescription" text NOT NULL,
        "EvidenceData" text,
        "EvidenceHash" text,
        "FilePath" text,
        "FileHash" text,
        "CollectedAtUtc" timestamp with time zone NOT NULL,
        "CollectedBy" text NOT NULL,
        "IsPreserved" boolean NOT NULL,
        "PreservedAtUtc" timestamp with time zone,
        "SentinelAlertId" uuid,
        CONSTRAINT "PK_AlertEvidence" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_AlertEvidence_SentinelAlerts_SentinelAlertId" FOREIGN KEY ("SentinelAlertId") REFERENCES "SentinelAlerts" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "SoarActions" (
        "Id" uuid NOT NULL,
        "AlertId" uuid NOT NULL,
        "ActionType" integer NOT NULL,
        "ActionName" text NOT NULL,
        "ActionDescription" text NOT NULL,
        "Status" integer NOT NULL,
        "InitiatedAtUtc" timestamp with time zone NOT NULL,
        "CompletedAtUtc" timestamp with time zone,
        "InitiatedBy" text NOT NULL,
        "CompletedBy" text,
        "ActionResult" text,
        "ErrorMessage" text,
        "RetryCount" integer NOT NULL,
        "MaxRetries" integer NOT NULL,
        "PlaybookId" text,
        "PlaybookVersion" text,
        "InputParameters" text,
        "OutputParameters" text,
        "SentinelAlertId" uuid,
        CONSTRAINT "PK_SoarActions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_SoarActions_SentinelAlerts_SentinelAlertId" FOREIGN KEY ("SentinelAlertId") REFERENCES "SentinelAlerts" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "SignatureRecords" (
        "Id" uuid NOT NULL,
        "SessionId" uuid NOT NULL,
        "SignatoryId" uuid NOT NULL,
        "SignatoryUserId" text NOT NULL,
        "SignatoryName" text NOT NULL,
        "SignatoryRole" integer NOT NULL,
        "SignedAtUtc" timestamp with time zone NOT NULL,
        "LickSignature" text NOT NULL,
        "SignatureHash" text NOT NULL,
        "Comments" text,
        "IpAddress" text,
        "DeviceFingerprint" text,
        "IsValid" boolean NOT NULL,
        "ValidationError" text,
        CONSTRAINT "PK_SignatureRecords" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_SignatureRecords_SigningSessions_SessionId" FOREIGN KEY ("SessionId") REFERENCES "SigningSessions" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "AuditEntries" (
        "Id" uuid NOT NULL,
        "BlockId" uuid NOT NULL,
        "Sequence" integer NOT NULL,
        "EntryHash" text NOT NULL,
        "PreviousEntryHash" text,
        "EventType" integer NOT NULL,
        "EntityType" text NOT NULL,
        "EntityId" uuid,
        "KoreId" text,
        "ActorId" text NOT NULL,
        "ActorName" text NOT NULL,
        "ActorRole" integer NOT NULL,
        "Action" text NOT NULL,
        "Description" text NOT NULL,
        "OldValue" text,
        "NewValue" text,
        "TimestampUtc" timestamp with time zone NOT NULL,
        "IpAddress" text,
        "UserAgent" text,
        "SessionId" text,
        "CorrelationId" text,
        "Metadata" jsonb,
        "LickSignature" text,
        CONSTRAINT "PK_AuditEntries" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_AuditEntries_AuditBlocks_BlockId" FOREIGN KEY ("BlockId") REFERENCES "AuditBlocks" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "AuditRecord" (
        "Id" uuid NOT NULL,
        "EntryId" uuid NOT NULL,
        "EventType" integer NOT NULL,
        "TimestampUtc" timestamp with time zone NOT NULL,
        "ActorId" text NOT NULL,
        "ActorName" text NOT NULL,
        "ActorRole" integer NOT NULL,
        "Description" text NOT NULL,
        "OldValue" text,
        "NewValue" text,
        "RecordHash" text NOT NULL,
        "PreviousRecordHash" text,
        "IpAddress" text,
        "UserAgent" text,
        "LedgerEntryId" uuid,
        CONSTRAINT "PK_AuditRecord" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_AuditRecord_LedgerEntries_LedgerEntryId" FOREIGN KEY ("LedgerEntryId") REFERENCES "LedgerEntries" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "EntryApproval" (
        "Id" uuid NOT NULL,
        "EntryId" uuid NOT NULL,
        "ApproverId" text NOT NULL,
        "ApproverName" text NOT NULL,
        "ApproverRole" integer NOT NULL,
        "ApprovedAtUtc" timestamp with time zone NOT NULL,
        "Comments" text,
        "LickSignature" text NOT NULL,
        "IsApproved" boolean NOT NULL,
        "RejectionReason" text,
        "LedgerEntryId" uuid,
        CONSTRAINT "PK_EntryApproval" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_EntryApproval_LedgerEntries_LedgerEntryId" FOREIGN KEY ("LedgerEntryId") REFERENCES "LedgerEntries" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE TABLE "PromotionHistory" (
        "Id" uuid NOT NULL,
        "EntryId" uuid NOT NULL,
        "PreviousState" integer NOT NULL,
        "NewState" integer NOT NULL,
        "FromState" integer NOT NULL,
        "ToState" integer NOT NULL,
        "TimestampUtc" timestamp with time zone NOT NULL,
        "ActorId" text NOT NULL,
        "ActorName" text NOT NULL,
        "PerformedBy" text NOT NULL,
        "Reason" text,
        "Comments" text,
        "TransitionHash" text NOT NULL,
        "LickSignature" text,
        "LedgerEntryId" uuid,
        CONSTRAINT "PK_PromotionHistory" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_PromotionHistory_LedgerEntries_LedgerEntryId" FOREIGN KEY ("LedgerEntryId") REFERENCES "LedgerEntries" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AlertEvidence_AlertId" ON "AlertEvidence" ("AlertId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AlertEvidence_SentinelAlertId" ON "AlertEvidence" ("SentinelAlertId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditBlocks_BlockHash" ON "AuditBlocks" ("BlockHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_AuditBlocks_ChainId_BlockNumber" ON "AuditBlocks" ("ChainId", "BlockNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditEntries_ActorId" ON "AuditEntries" ("ActorId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditEntries_BlockId" ON "AuditEntries" ("BlockId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditEntries_EntityId" ON "AuditEntries" ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditEntries_EntryHash" ON "AuditEntries" ("EntryHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditEntries_KoreId" ON "AuditEntries" ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditEntries_TimestampUtc" ON "AuditEntries" ("TimestampUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_AuditHashChains_ChainId" ON "AuditHashChains" ("ChainId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditHashChains_IsActive" ON "AuditHashChains" ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditHashChains_Layer" ON "AuditHashChains" ("Layer");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_AuditRecord_LedgerEntryId" ON "AuditRecord" ("LedgerEntryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_AuthorizedSignatories_InstitutionId_UserId" ON "AuthorizedSignatories" ("InstitutionId", "UserId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_ChainCheckpoints_AuditHashChainId" ON "ChainCheckpoints" ("AuditHashChainId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_ChainCheckpoints_ChainId_BlockNumber" ON "ChainCheckpoints" ("ChainId", "BlockNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_CounterpartyExposures_FacilityId_CounterpartyId" ON "CounterpartyExposures" ("FacilityId", "CounterpartyId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_EntryApproval_LedgerEntryId" ON "EntryApproval" ("LedgerEntryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_FacilityDrawdowns_DrawdownReference" ON "FacilityDrawdowns" ("DrawdownReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_FacilityDrawdowns_FacilityId" ON "FacilityDrawdowns" ("FacilityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_FacilityDrawdowns_Status" ON "FacilityDrawdowns" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_InstitutionalIdentities_BicCode" ON "InstitutionalIdentities" ("BicCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_InstitutionalIdentities_InstitutionCode" ON "InstitutionalIdentities" ("InstitutionCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_InstitutionalIdentities_IsActive" ON "InstitutionalIdentities" ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_InstitutionalIdentities_Lei" ON "InstitutionalIdentities" ("Lei");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LedgerEntries_CapitalImpactId" ON "LedgerEntries" ("CapitalImpactId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LedgerEntries_CorrelationId" ON "LedgerEntries" ("CorrelationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LedgerEntries_CreatedAtUtc" ON "LedgerEntries" ("CreatedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_LedgerEntries_KoreId" ON "LedgerEntries" ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LedgerEntries_Layer" ON "LedgerEntries" ("Layer");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LedgerEntries_PromotionState" ON "LedgerEntries" ("PromotionState");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_LiquidityDeposits_DepositReference" ON "LiquidityDeposits" ("DepositReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LiquidityDeposits_FacilityId" ON "LiquidityDeposits" ("FacilityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_LiquidityFacilities_FacilityCode" ON "LiquidityFacilities" ("FacilityCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LiquidityFacilities_FacilityType" ON "LiquidityFacilities" ("FacilityType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_LiquidityFacilities_IsActive" ON "LiquidityFacilities" ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_PromotionHistory_EntryId" ON "PromotionHistory" ("EntryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_PromotionHistory_LedgerEntryId" ON "PromotionHistory" ("LedgerEntryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_PromotionHistory_TimestampUtc" ON "PromotionHistory" ("TimestampUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_RoleAssignments_InstitutionId_UserId_Role" ON "RoleAssignments" ("InstitutionId", "UserId", "Role");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_SentinelAlerts_AlertReference" ON "SentinelAlerts" ("AlertReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SentinelAlerts_AlertType" ON "SentinelAlerts" ("AlertType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SentinelAlerts_CreatedAtUtc" ON "SentinelAlerts" ("CreatedAtUtc");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SentinelAlerts_Severity" ON "SentinelAlerts" ("Severity");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SentinelAlerts_Status" ON "SentinelAlerts" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SentinelDetectionRules_IsEnabled" ON "SentinelDetectionRules" ("IsEnabled");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_SentinelDetectionRules_RuleId" ON "SentinelDetectionRules" ("RuleId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SignatureRecords_SessionId" ON "SignatureRecords" ("SessionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SigningMandates_InstitutionId" ON "SigningMandates" ("InstitutionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_SigningMandates_MandateCode" ON "SigningMandates" ("MandateCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SigningSessions_MandateId" ON "SigningSessions" ("MandateId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_SigningSessions_SessionReference" ON "SigningSessions" ("SessionReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SigningSessions_Status" ON "SigningSessions" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SoarActions_AlertId" ON "SoarActions" ("AlertId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SoarActions_SentinelAlertId" ON "SoarActions" ("SentinelAlertId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SoarActions_Status" ON "SoarActions" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE UNIQUE INDEX "IX_SovereignRepositoryEntries_EntryReference" ON "SovereignRepositoryEntries" ("EntryReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SovereignRepositoryEntries_RepositoryId" ON "SovereignRepositoryEntries" ("RepositoryId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_SovereignRepositoryEntries_SourceChainId" ON "SovereignRepositoryEntries" ("SourceChainId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    CREATE INDEX "IX_StressTestResult_CapitalImpactId" ON "StressTestResult" ("CapitalImpactId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260124004304_InitialLedgerSchema') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260124004304_InitialLedgerSchema', '9.0.13');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203906_SyncAllPendingModelChanges') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214203906_SyncAllPendingModelChanges', '9.0.13');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214707_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214707_EFSyncUpdate', '9.0.13');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034256_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034256_WorldExpertEnhancement', '9.0.13');
    END IF;
END $EF$;
COMMIT;

