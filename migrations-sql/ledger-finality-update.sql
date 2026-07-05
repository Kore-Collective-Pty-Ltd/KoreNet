DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'ledger_finality') THEN
        CREATE SCHEMA ledger_finality;
    END IF;
END $EF$;
CREATE TABLE IF NOT EXISTS ledger_finality."__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'ledger_finality') THEN
            CREATE SCHEMA ledger_finality;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.transactions (
        "Id" uuid NOT NULL,
        "KoreId" character varying(100) NOT NULL,
        "Uetr" character varying(50),
        "Imad" character varying(50),
        "Omad" character varying(50),
        "CurrentState" integer NOT NULL,
        "PreviousState" integer,
        "StateVersion" integer NOT NULL,
        "AmountMinorUnits" bigint NOT NULL,
        "Currency" character varying(10) NOT NULL,
        "SenderBankCode" character varying(20) NOT NULL,
        "ReceiverBankCode" character varying(20) NOT NULL,
        "Corridor" character varying(20) NOT NULL,
        "AccountType" character varying(50) NOT NULL,
        "RailType" character varying(50) NOT NULL,
        "InitiatedAt" timestamp with time zone NOT NULL,
        "AcknowledgedAt" timestamp with time zone,
        "SettledAt" timestamp with time zone,
        "PostedAt" timestamp with time zone,
        "AvailableAt" timestamp with time zone,
        "SpendableAt" timestamp with time zone,
        "IsInViolation" boolean NOT NULL,
        "ViolationType" integer,
        "ViolationDetectedAt" timestamp with time zone,
        "IsFrozen" boolean NOT NULL,
        "FreezeReason" character varying(500),
        "EscalationTier" integer NOT NULL,
        "LickSignature" character varying(500),
        "LickSignedAt" timestamp with time zone,
        "StateChainHash" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_transactions" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.state_transitions (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "FromState" integer NOT NULL,
        "ToState" integer NOT NULL,
        "TransitionedAt" timestamp with time zone NOT NULL,
        "EvidenceType" character varying(50),
        "TriggerEvidence" character varying(2000),
        "KoreId" character varying(100) NOT NULL,
        "TransactionReference" character varying(100),
        "LickSignature" character varying(500) NOT NULL,
        "TransitionHash" character varying(128) NOT NULL,
        "PreviousTransitionHash" character varying(128),
        "NextTransitionSlaDeadline" timestamp with time zone,
        "WithinSla" boolean NOT NULL,
        "MetadataJson" jsonb,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_state_transitions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_state_transitions_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.posting_attestations (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "BankCode" character varying(20) NOT NULL,
        "BankName" character varying(200) NOT NULL,
        "Statement" character varying(2000),
        "Status" integer NOT NULL,
        "IssuerType" character varying(20) NOT NULL,
        "IssuerId" character varying(100),
        "IssuerName" character varying(200),
        "BankSignature" character varying(500),
        "RequestedAt" timestamp with time zone NOT NULL,
        "RespondedAt" timestamp with time zone,
        "SlaDeadline" timestamp with time zone NOT NULL,
        "WithinSla" boolean NOT NULL,
        "ReminderCount" integer NOT NULL,
        "LastReminderAt" timestamp with time zone,
        "HasTriggeredEscalation" boolean NOT NULL,
        "EscalationTriggeredAt" timestamp with time zone,
        "LickSignature" character varying(500),
        "RecordHash" character varying(128),
        "RawResponseJson" jsonb,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_posting_attestations" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_posting_attestations_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.hard_sla_clock_entries (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "SlaTier" character varying(20) NOT NULL,
        "ActionType" integer NOT NULL,
        "Deadline" timestamp with time zone NOT NULL,
        "HoursFromSettlement" integer NOT NULL,
        "DeadlineReached" boolean NOT NULL,
        "DeadlineReachedAt" timestamp with time zone,
        "ActionExecuted" boolean NOT NULL,
        "ActionExecutedAt" timestamp with time zone,
        "ActionResult" character varying(2000),
        "IsActive" boolean NOT NULL,
        "SlaMet" boolean NOT NULL,
        "SlaMetAt" timestamp with time zone,
        "TargetEntity" character varying(200),
        "TargetContactEmail" character varying(200),
        "NoticeContent" character varying(5000),
        "NoticeSentAt" timestamp with time zone,
        "RegulatorBundleId" uuid,
        "TreasuryInstructionId" character varying(100),
        "LickSignature" character varying(500),
        "RecordHash" character varying(128) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_hard_sla_clock_entries" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_hard_sla_clock_entries_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.regulator_bundles (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "Status" integer NOT NULL,
        "RegulatorCode" character varying(20) NOT NULL,
        "RegulatorName" character varying(200) NOT NULL,
        "TargetBankCode" character varying(20) NOT NULL,
        "TargetBankName" character varying(200) NOT NULL,
        "BundleReference" character varying(100) NOT NULL,
        "LegalFraming" character varying(5000) NOT NULL,
        "TransactionTimelineJson" jsonb,
        "SettlementProofJson" jsonb,
        "BankAcknowledgementsJson" jsonb,
        "MissingLedgerStepJson" jsonb,
        "PostingAttestationHistoryJson" jsonb,
        "SpendabilityTestResultsJson" jsonb,
        "NarrativeLockHistoryJson" jsonb,
        "PatternCorrelationJson" jsonb,
        "CanonicalJson" jsonb,
        "SignedPdfBase64" text,
        "PdfHash" character varying(128),
        "CompilationStartedAt" timestamp with time zone NOT NULL,
        "CompilationCompletedAt" timestamp with time zone,
        "SubmittedAt" timestamp with time zone,
        "SubmissionReference" character varying(100),
        "AcknowledgedAt" timestamp with time zone,
        "AcknowledgementReference" character varying(100),
        "AutoSubmissionHookUrl" character varying(500),
        "AutoSubmissionAttempted" boolean NOT NULL,
        "AutoSubmissionResult" character varying(2000),
        "LickSignature" character varying(500),
        "BundleHash" character varying(128) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_regulator_bundles" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_regulator_bundles_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.narrative_locks (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "BankCode" character varying(20) NOT NULL,
        "SequenceNumber" integer NOT NULL,
        "NarrativeText" character varying(5000) NOT NULL,
        "NarrativeHash" character varying(128) NOT NULL,
        "Status" integer NOT NULL,
        "IsFirstNarrative" boolean NOT NULL,
        "PriorNarrativeHash" character varying(128),
        "DeltaExplanation" character varying(2000),
        "DriftDetected" boolean NOT NULL,
        "DriftScore" integer NOT NULL,
        "CredibilityBreachTriggered" boolean NOT NULL,
        "CredibilityBreachAt" timestamp with time zone,
        "NarrativeSource" character varying(50) NOT NULL,
        "NarrativeProvider" character varying(200),
        "ReceivedAt" timestamp with time zone NOT NULL,
        "LickSignature" character varying(500),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_narrative_locks" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_narrative_locks_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.replay_settlement_records (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "Mode" integer NOT NULL,
        "ReplayReference" character varying(100) NOT NULL,
        "SettlementProof" character varying(200) NOT NULL,
        "SettlementProofType" character varying(50) NOT NULL,
        "InitiatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "IsSuccessful" boolean NOT NULL,
        "FailureReason" character varying(2000),
        "SuspenseLedgerReconciled" boolean NOT NULL,
        "SuspenseLedgerDetailsJson" jsonb,
        "NostroReconciled" boolean NOT NULL,
        "NostroDetailsJson" jsonb,
        "ClearingAccountsReconciled" boolean NOT NULL,
        "ClearingAccountsDetailsJson" jsonb,
        "EvidenceCollectedJson" jsonb,
        "DiscrepanciesJson" jsonb,
        "ReportGenerated" boolean NOT NULL,
        "ReportPdfBase64" text,
        "ReportHash" character varying(128),
        "InitiatedBy" character varying(200) NOT NULL,
        "LickSignature" character varying(500),
        "RecordHash" character varying(128) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_replay_settlement_records" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_replay_settlement_records_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.spendability_tests (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "TestType" integer NOT NULL,
        "Result" integer NOT NULL,
        "TestAmountMinorUnits" bigint NOT NULL,
        "TestCurrency" character varying(10),
        "InitiatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "TimeoutDeadline" timestamp with time zone NOT NULL,
        "TestReferenceId" character varying(100),
        "FailureReason" character varying(2000),
        "FailureCode" character varying(50),
        "HasTriggeredViolation" boolean NOT NULL,
        "ViolationTriggeredAt" timestamp with time zone,
        "RawResponseJson" jsonb,
        "LickSignature" character varying(500),
        "RecordHash" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_spendability_tests" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_spendability_tests_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.pattern_trackers (
        "Id" uuid NOT NULL,
        "PatternType" integer NOT NULL,
        "PatternCode" character varying(100) NOT NULL,
        "Description" character varying(2000) NOT NULL,
        "BankCode" character varying(20),
        "BankName" character varying(200),
        "Corridor" character varying(20),
        "AccountType" character varying(50),
        "Currency" character varying(10),
        "AmountThresholdMinorUnits" bigint,
        "TimeOfDayStart" integer,
        "TimeOfDayEnd" integer,
        "OccurrenceCount" integer NOT NULL,
        "FirstOccurrenceAt" timestamp with time zone NOT NULL,
        "LastOccurrenceAt" timestamp with time zone NOT NULL,
        "AverageDelayMinutes" double precision NOT NULL,
        "MaxDelayMinutes" integer NOT NULL,
        "MinDelayMinutes" integer NOT NULL,
        "ConfidenceScore" double precision NOT NULL,
        "IsExposed" boolean NOT NULL,
        "ExposedAt" timestamp with time zone,
        "RegulatorBundleId" uuid,
        "RiskWeight" integer NOT NULL,
        "HasElevatedRisk" boolean NOT NULL,
        "RiskElevatedAt" timestamp with time zone,
        "ContributingTransactionIdsJson" jsonb,
        "AnalysisDataJson" jsonb,
        "LickSignature" character varying(500),
        "RecordHash" character varying(128) NOT NULL,
        "IsActive" boolean NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_pattern_trackers" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.pattern_exposure_reports (
        "Id" uuid NOT NULL,
        "ReportReference" character varying(100) NOT NULL,
        "Title" character varying(500) NOT NULL,
        "PeriodStart" timestamp with time zone NOT NULL,
        "PeriodEnd" timestamp with time zone NOT NULL,
        "TargetBankCode" character varying(20),
        "TargetBankName" character varying(200),
        "TargetCorridor" character varying(20),
        "PatternCount" integer NOT NULL,
        "TotalTransactionsAnalyzed" integer NOT NULL,
        "TotalViolationsDetected" integer NOT NULL,
        "OverallRiskScore" integer NOT NULL,
        "ExecutiveSummary" character varying(5000) NOT NULL,
        "PatternDetailsJson" jsonb,
        "StatisticalAnalysisJson" jsonb,
        "RecommendationsJson" jsonb,
        "GeneratedAt" timestamp with time zone NOT NULL,
        "PdfBase64" text,
        "PdfHash" character varying(128),
        "IsSubmittedToRegulator" boolean NOT NULL,
        "SubmittedAt" timestamp with time zone,
        "RegulatorAckReference" character varying(100),
        "LickSignature" character varying(500),
        "ReportHash" character varying(128) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_pattern_exposure_reports" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.violation_events (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "ViolationType" integer NOT NULL,
        "ViolationCode" character varying(50) NOT NULL,
        "Description" character varying(2000) NOT NULL,
        "Severity" integer NOT NULL,
        "ExpectedState" integer,
        "ActualState" integer,
        "BreachedSla" character varying(50),
        "SlaDeadline" timestamp with time zone,
        "SlaOverage" interval,
        "ResponsibleBankCode" character varying(20),
        "DetectedAt" timestamp with time zone NOT NULL,
        "IsAcknowledged" boolean NOT NULL,
        "AcknowledgedBy" character varying(200),
        "AcknowledgedAt" timestamp with time zone,
        "HasTriggeredAutoEscalation" boolean NOT NULL,
        "AutoEscalationTriggeredAt" timestamp with time zone,
        "EscalationTierAtViolation" integer NOT NULL,
        "HasRegulatorBundle" boolean NOT NULL,
        "RegulatorBundleId" uuid,
        "EvidenceJson" jsonb,
        "LickSignature" character varying(500),
        "RecordHash" character varying(128) NOT NULL,
        "IsResolved" boolean NOT NULL,
        "ResolutionDescription" character varying(2000),
        "ResolvedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_violation_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_violation_events_regulator_bundles_RegulatorBundleId" FOREIGN KEY ("RegulatorBundleId") REFERENCES ledger_finality.regulator_bundles ("Id") ON DELETE SET NULL,
        CONSTRAINT "FK_violation_events_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE TABLE ledger_finality.auto_action_logs (
        "Id" uuid NOT NULL,
        "TransactionId" uuid NOT NULL,
        "ActionType" integer NOT NULL,
        "ActionCode" character varying(50) NOT NULL,
        "Description" character varying(2000) NOT NULL,
        "TriggerType" character varying(100) NOT NULL,
        "TriggerEventId" uuid,
        "InitiatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "IsSuccessful" boolean NOT NULL,
        "FailureReason" character varying(2000),
        "TargetEntity" character varying(200),
        "TargetContactEmail" character varying(200),
        "ActionPayloadJson" jsonb,
        "ActionResultJson" jsonb,
        "HumanNotified" boolean NOT NULL,
        "HumanNotifiedAt" timestamp with time zone,
        "NotifiedOperator" character varying(200),
        "IsIrreversible" boolean NOT NULL,
        "LickSignature" character varying(500),
        "RecordHash" character varying(128) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        CONSTRAINT "PK_auto_action_logs" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_auto_action_logs_transactions_TransactionId" FOREIGN KEY ("TransactionId") REFERENCES ledger_finality.transactions ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_transactions_KoreId" ON ledger_finality.transactions ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_Uetr" ON ledger_finality.transactions ("Uetr");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_Imad" ON ledger_finality.transactions ("Imad");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_Omad" ON ledger_finality.transactions ("Omad");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_CurrentState" ON ledger_finality.transactions ("CurrentState");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_IsInViolation" ON ledger_finality.transactions ("IsInViolation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_IsFrozen" ON ledger_finality.transactions ("IsFrozen");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_SenderBankCode" ON ledger_finality.transactions ("SenderBankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_ReceiverBankCode" ON ledger_finality.transactions ("ReceiverBankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_Corridor" ON ledger_finality.transactions ("Corridor");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_SettledAt" ON ledger_finality.transactions ("SettledAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_CurrentState_IsInViolation" ON ledger_finality.transactions ("CurrentState", "IsInViolation");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_transactions_ReceiverBankCode_CurrentState" ON ledger_finality.transactions ("ReceiverBankCode", "CurrentState");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_state_transitions_TransactionId" ON ledger_finality.state_transitions ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_state_transitions_TransitionedAt" ON ledger_finality.state_transitions ("TransitionedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_state_transitions_TransactionId_TransitionedAt" ON ledger_finality.state_transitions ("TransactionId", "TransitionedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_posting_attestations_TransactionId" ON ledger_finality.posting_attestations ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_posting_attestations_BankCode" ON ledger_finality.posting_attestations ("BankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_posting_attestations_Status" ON ledger_finality.posting_attestations ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_posting_attestations_SlaDeadline" ON ledger_finality.posting_attestations ("SlaDeadline");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_posting_attestations_Status_SlaDeadline" ON ledger_finality.posting_attestations ("Status", "SlaDeadline");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_hard_sla_clock_entries_TransactionId" ON ledger_finality.hard_sla_clock_entries ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_hard_sla_clock_entries_Deadline" ON ledger_finality.hard_sla_clock_entries ("Deadline");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_hard_sla_clock_entries_IsActive" ON ledger_finality.hard_sla_clock_entries ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_hard_sla_clock_entries_IsActive_Deadline" ON ledger_finality.hard_sla_clock_entries ("IsActive", "Deadline");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_hard_sla_clock_entries_DeadlineReached_ActionExecuted" ON ledger_finality.hard_sla_clock_entries ("DeadlineReached", "ActionExecuted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_regulator_bundles_TransactionId" ON ledger_finality.regulator_bundles ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_regulator_bundles_BundleReference" ON ledger_finality.regulator_bundles ("BundleReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_regulator_bundles_Status" ON ledger_finality.regulator_bundles ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_regulator_bundles_RegulatorCode" ON ledger_finality.regulator_bundles ("RegulatorCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_regulator_bundles_TargetBankCode" ON ledger_finality.regulator_bundles ("TargetBankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_narrative_locks_TransactionId" ON ledger_finality.narrative_locks ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_narrative_locks_BankCode" ON ledger_finality.narrative_locks ("BankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_narrative_locks_NarrativeHash" ON ledger_finality.narrative_locks ("NarrativeHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_narrative_locks_Status" ON ledger_finality.narrative_locks ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_narrative_locks_TransactionId_SequenceNumber" ON ledger_finality.narrative_locks ("TransactionId", "SequenceNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_replay_settlement_records_TransactionId" ON ledger_finality.replay_settlement_records ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_replay_settlement_records_ReplayReference" ON ledger_finality.replay_settlement_records ("ReplayReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_replay_settlement_records_InitiatedAt" ON ledger_finality.replay_settlement_records ("InitiatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_spendability_tests_TransactionId" ON ledger_finality.spendability_tests ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_spendability_tests_TestType" ON ledger_finality.spendability_tests ("TestType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_spendability_tests_Result" ON ledger_finality.spendability_tests ("Result");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_spendability_tests_TransactionId_TestType" ON ledger_finality.spendability_tests ("TransactionId", "TestType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_pattern_trackers_PatternCode" ON ledger_finality.pattern_trackers ("PatternCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_trackers_PatternType" ON ledger_finality.pattern_trackers ("PatternType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_trackers_BankCode" ON ledger_finality.pattern_trackers ("BankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_trackers_Corridor" ON ledger_finality.pattern_trackers ("Corridor");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_trackers_IsActive" ON ledger_finality.pattern_trackers ("IsActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_trackers_ConfidenceScore" ON ledger_finality.pattern_trackers ("ConfidenceScore");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_trackers_BankCode_PatternType" ON ledger_finality.pattern_trackers ("BankCode", "PatternType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_pattern_exposure_reports_ReportReference" ON ledger_finality.pattern_exposure_reports ("ReportReference");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_exposure_reports_TargetBankCode" ON ledger_finality.pattern_exposure_reports ("TargetBankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_pattern_exposure_reports_GeneratedAt" ON ledger_finality.pattern_exposure_reports ("GeneratedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_violation_events_TransactionId" ON ledger_finality.violation_events ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_violation_events_ViolationType" ON ledger_finality.violation_events ("ViolationType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_violation_events_DetectedAt" ON ledger_finality.violation_events ("DetectedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_violation_events_IsResolved" ON ledger_finality.violation_events ("IsResolved");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_violation_events_ResponsibleBankCode" ON ledger_finality.violation_events ("ResponsibleBankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_violation_events_ViolationType_IsResolved" ON ledger_finality.violation_events ("ViolationType", "IsResolved");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_violation_events_RegulatorBundleId" ON ledger_finality.violation_events ("RegulatorBundleId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_auto_action_logs_TransactionId" ON ledger_finality.auto_action_logs ("TransactionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_auto_action_logs_ActionType" ON ledger_finality.auto_action_logs ("ActionType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_auto_action_logs_InitiatedAt" ON ledger_finality.auto_action_logs ("InitiatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_auto_action_logs_IsSuccessful" ON ledger_finality.auto_action_logs ("IsSuccessful");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    CREATE INDEX "IX_auto_action_logs_ActionType_InitiatedAt" ON ledger_finality.auto_action_logs ("ActionType", "InitiatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260116000000_InitialCreate') THEN
    INSERT INTO ledger_finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260116000000_InitialCreate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.violation_events DROP COLUMN "UpdatedAt";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.state_transitions DROP COLUMN "CreatedAt";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.replay_settlement_records DROP COLUMN "UpdatedAt";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.pattern_exposure_reports DROP COLUMN "UpdatedAt";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.narrative_locks DROP COLUMN "UpdatedAt";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.auto_action_logs DROP COLUMN "UpdatedAt";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    UPDATE ledger_finality.transactions SET "UpdatedAt" = TIMESTAMPTZ '-infinity' WHERE "UpdatedAt" IS NULL;
    ALTER TABLE ledger_finality.transactions ALTER COLUMN "UpdatedAt" SET NOT NULL;
    ALTER TABLE ledger_finality.transactions ALTER COLUMN "UpdatedAt" SET DEFAULT TIMESTAMPTZ '-infinity';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    UPDATE ledger_finality.spendability_tests SET "UpdatedAt" = TIMESTAMPTZ '-infinity' WHERE "UpdatedAt" IS NULL;
    ALTER TABLE ledger_finality.spendability_tests ALTER COLUMN "UpdatedAt" SET NOT NULL;
    ALTER TABLE ledger_finality.spendability_tests ALTER COLUMN "UpdatedAt" SET DEFAULT TIMESTAMPTZ '-infinity';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.spendability_tests ALTER COLUMN "TestAmountMinorUnits" DROP NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    UPDATE ledger_finality.regulator_bundles SET "UpdatedAt" = TIMESTAMPTZ '-infinity' WHERE "UpdatedAt" IS NULL;
    ALTER TABLE ledger_finality.regulator_bundles ALTER COLUMN "UpdatedAt" SET NOT NULL;
    ALTER TABLE ledger_finality.regulator_bundles ALTER COLUMN "UpdatedAt" SET DEFAULT TIMESTAMPTZ '-infinity';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    UPDATE ledger_finality.posting_attestations SET "UpdatedAt" = TIMESTAMPTZ '-infinity' WHERE "UpdatedAt" IS NULL;
    ALTER TABLE ledger_finality.posting_attestations ALTER COLUMN "UpdatedAt" SET NOT NULL;
    ALTER TABLE ledger_finality.posting_attestations ALTER COLUMN "UpdatedAt" SET DEFAULT TIMESTAMPTZ '-infinity';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    UPDATE ledger_finality.pattern_trackers SET "UpdatedAt" = TIMESTAMPTZ '-infinity' WHERE "UpdatedAt" IS NULL;
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "UpdatedAt" SET NOT NULL;
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "UpdatedAt" SET DEFAULT TIMESTAMPTZ '-infinity';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "TimeOfDayStart" TYPE interval;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "TimeOfDayEnd" TYPE interval;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "MinDelayMinutes" TYPE double precision;
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "MinDelayMinutes" DROP NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "MaxDelayMinutes" TYPE double precision;
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "MaxDelayMinutes" DROP NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "ConfidenceScore" TYPE integer;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN "AverageDelayMinutes" DROP NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    ALTER TABLE ledger_finality.narrative_locks ALTER COLUMN "DriftScore" DROP NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    UPDATE ledger_finality.hard_sla_clock_entries SET "UpdatedAt" = TIMESTAMPTZ '-infinity' WHERE "UpdatedAt" IS NULL;
    ALTER TABLE ledger_finality.hard_sla_clock_entries ALTER COLUMN "UpdatedAt" SET NOT NULL;
    ALTER TABLE ledger_finality.hard_sla_clock_entries ALTER COLUMN "UpdatedAt" SET DEFAULT TIMESTAMPTZ '-infinity';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214203856_SyncAllPendingModelChanges') THEN
    INSERT INTO ledger_finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214203856_SyncAllPendingModelChanges', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260214214920_EFSyncUpdate') THEN
    INSERT INTO ledger_finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214920_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM ledger_finality."__EFMigrationsHistory" WHERE "MigrationId" = '20260217034507_WorldExpertEnhancement') THEN
    INSERT INTO ledger_finality."__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034507_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

