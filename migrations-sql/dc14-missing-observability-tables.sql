-- dc14: empty observability/governance tables that were spec-classified but empty
-- in the PG sources and therefore never created by the consolidation run.
-- Idempotent: every statement is guarded by OBJECT_ID / sys.indexes checks.
-- Schemas: ledger_finality.* matches EF ToTable; unqualified raw-SQL tables land in dbo.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'ledger_finality')
    EXEC('CREATE SCHEMA [ledger_finality]');
GO

-- ledger_finality.* (11 tables) generated from LedgerFinalityDbContextModelSnapshot
IF OBJECT_ID(N'[ledger_finality].[hard_sla_clock_entries]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[hard_sla_clock_entries] (
    [Id] uniqueidentifier NOT NULL,
    [ActionExecuted] bit NULL,
    [ActionExecutedAt] datetimeoffset(7) NULL,
    [ActionResult] nvarchar(2000) NULL,
    [ActionType] int NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [Deadline] datetimeoffset(7) NULL,
    [DeadlineReached] bit NULL,
    [DeadlineReachedAt] datetimeoffset(7) NULL,
    [HoursFromSettlement] int NULL,
    [IsActive] bit NULL,
    [LickSignature] nvarchar(500) NULL,
    [NoticeContent] nvarchar(max) NULL,
    [NoticeSentAt] datetimeoffset(7) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [RegulatorBundleId] uniqueidentifier NULL,
    [SlaMet] bit NULL,
    [SlaMetAt] datetimeoffset(7) NULL,
    [SlaTier] nvarchar(20) NOT NULL,
    [TargetContactEmail] nvarchar(200) NULL,
    [TargetEntity] nvarchar(200) NULL,
    [TransactionId] uniqueidentifier NULL,
    [TreasuryInstructionId] nvarchar(100) NULL,
    [UpdatedAt] datetimeoffset(7) NULL,
    CONSTRAINT [PK_hard_sla_clock_entries] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[state_transitions]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[state_transitions] (
    [Id] uniqueidentifier NOT NULL,
    [EvidenceType] nvarchar(50) NULL,
    [FromState] int NULL,
    [KoreId] nvarchar(100) NOT NULL,
    [LickSignature] nvarchar(500) NOT NULL,
    [MetadataJson] nvarchar(max) NULL,
    [NextTransitionSlaDeadline] datetimeoffset(7) NULL,
    [PreviousTransitionHash] nvarchar(128) NULL,
    [ToState] int NULL,
    [TransactionId] uniqueidentifier NULL,
    [TransactionReference] nvarchar(100) NULL,
    [TransitionHash] nvarchar(128) NOT NULL,
    [TransitionedAt] datetimeoffset(7) NULL,
    [TriggerEvidence] nvarchar(2000) NULL,
    [WithinSla] bit NULL,
    CONSTRAINT [PK_state_transitions] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[violation_events]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[violation_events] (
    [Id] uniqueidentifier NOT NULL,
    [AcknowledgedAt] datetimeoffset(7) NULL,
    [AcknowledgedBy] nvarchar(200) NULL,
    [ActualState] int NULL,
    [AutoEscalationTriggeredAt] datetimeoffset(7) NULL,
    [BreachedSla] nvarchar(50) NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [Description] nvarchar(2000) NOT NULL,
    [DetectedAt] datetimeoffset(7) NULL,
    [EscalationTierAtViolation] int NULL,
    [EvidenceJson] nvarchar(max) NULL,
    [ExpectedState] int NULL,
    [HasRegulatorBundle] bit NULL,
    [HasTriggeredAutoEscalation] bit NULL,
    [IsAcknowledged] bit NULL,
    [IsResolved] bit NULL,
    [LickSignature] nvarchar(500) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [RegulatorBundleId] uniqueidentifier NULL,
    [ResolutionDescription] nvarchar(2000) NULL,
    [ResolvedAt] datetimeoffset(7) NULL,
    [ResponsibleBankCode] nvarchar(20) NULL,
    [Severity] int NULL,
    [SlaDeadline] datetimeoffset(7) NULL,
    [SlaOverage] nvarchar(64) NULL,
    [TransactionId] uniqueidentifier NULL,
    [ViolationCode] nvarchar(50) NOT NULL,
    [ViolationType] int NULL,
    CONSTRAINT [PK_violation_events] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[narrative_locks]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[narrative_locks] (
    [Id] uniqueidentifier NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [CredibilityBreachAt] datetimeoffset(7) NULL,
    [CredibilityBreachTriggered] bit NULL,
    [DeltaExplanation] nvarchar(2000) NULL,
    [DriftDetected] bit NULL,
    [DriftScore] int NULL,
    [IsFirstNarrative] bit NULL,
    [LickSignature] nvarchar(500) NULL,
    [NarrativeHash] nvarchar(128) NOT NULL,
    [NarrativeProvider] nvarchar(200) NULL,
    [NarrativeSource] nvarchar(50) NOT NULL,
    [NarrativeText] nvarchar(max) NOT NULL,
    [PriorNarrativeHash] nvarchar(128) NULL,
    [ReceivedAt] datetimeoffset(7) NULL,
    [SequenceNumber] int NULL,
    [Status] int NULL,
    [TransactionId] uniqueidentifier NULL,
    CONSTRAINT [PK_narrative_locks] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[pattern_exposure_reports]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[pattern_exposure_reports] (
    [Id] uniqueidentifier NOT NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [ExecutiveSummary] nvarchar(max) NOT NULL,
    [GeneratedAt] datetimeoffset(7) NULL,
    [IsSubmittedToRegulator] bit NULL,
    [LickSignature] nvarchar(500) NULL,
    [OverallRiskScore] int NULL,
    [PatternCount] int NULL,
    [PatternDetailsJson] nvarchar(max) NULL,
    [PdfBase64] nvarchar(max) NULL,
    [PdfHash] nvarchar(128) NULL,
    [PeriodEnd] datetimeoffset(7) NULL,
    [PeriodStart] datetimeoffset(7) NULL,
    [RecommendationsJson] nvarchar(max) NULL,
    [RegulatorAckReference] nvarchar(100) NULL,
    [ReportHash] nvarchar(128) NOT NULL,
    [ReportReference] nvarchar(100) NOT NULL,
    [StatisticalAnalysisJson] nvarchar(max) NULL,
    [SubmittedAt] datetimeoffset(7) NULL,
    [TargetBankCode] nvarchar(20) NULL,
    [TargetBankName] nvarchar(200) NULL,
    [TargetCorridor] nvarchar(20) NULL,
    [Title] nvarchar(500) NOT NULL,
    [TotalTransactionsAnalyzed] int NULL,
    [TotalViolationsDetected] int NULL,
    CONSTRAINT [PK_pattern_exposure_reports] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[pattern_trackers]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[pattern_trackers] (
    [Id] uniqueidentifier NOT NULL,
    [AccountType] nvarchar(50) NULL,
    [AmountThresholdMinorUnits] bigint NULL,
    [AnalysisDataJson] nvarchar(max) NULL,
    [AverageDelayMinutes] float NULL,
    [BankCode] nvarchar(20) NULL,
    [BankName] nvarchar(200) NULL,
    [ConfidenceScore] int NULL,
    [ContributingTransactionIdsJson] nvarchar(max) NULL,
    [Corridor] nvarchar(20) NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [Currency] nvarchar(10) NULL,
    [Description] nvarchar(2000) NOT NULL,
    [ExposedAt] datetimeoffset(7) NULL,
    [FirstOccurrenceAt] datetimeoffset(7) NULL,
    [HasElevatedRisk] bit NULL,
    [IsActive] bit NULL,
    [IsExposed] bit NULL,
    [LastOccurrenceAt] datetimeoffset(7) NULL,
    [LickSignature] nvarchar(500) NULL,
    [MaxDelayMinutes] float NULL,
    [MinDelayMinutes] float NULL,
    [OccurrenceCount] int NULL,
    [PatternCode] nvarchar(100) NOT NULL,
    [PatternType] int NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [RegulatorBundleId] uniqueidentifier NULL,
    [RiskElevatedAt] datetimeoffset(7) NULL,
    [RiskWeight] int NULL,
    [TimeOfDayEnd] nvarchar(64) NULL,
    [TimeOfDayStart] nvarchar(64) NULL,
    [UpdatedAt] datetimeoffset(7) NULL,
    CONSTRAINT [PK_pattern_trackers] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[posting_attestations]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[posting_attestations] (
    [Id] uniqueidentifier NOT NULL,
    [BankCode] nvarchar(20) NOT NULL,
    [BankName] nvarchar(200) NOT NULL,
    [BankSignature] nvarchar(500) NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [EscalationTriggeredAt] datetimeoffset(7) NULL,
    [HasTriggeredEscalation] bit NULL,
    [IssuerId] nvarchar(100) NULL,
    [IssuerName] nvarchar(200) NULL,
    [IssuerType] nvarchar(20) NOT NULL,
    [LastReminderAt] datetimeoffset(7) NULL,
    [LickSignature] nvarchar(500) NULL,
    [RawResponseJson] nvarchar(max) NULL,
    [RecordHash] nvarchar(128) NULL,
    [ReminderCount] int NULL,
    [RequestedAt] datetimeoffset(7) NULL,
    [RespondedAt] datetimeoffset(7) NULL,
    [SlaDeadline] datetimeoffset(7) NULL,
    [Statement] nvarchar(2000) NULL,
    [Status] int NULL,
    [TransactionId] uniqueidentifier NULL,
    [UpdatedAt] datetimeoffset(7) NULL,
    [WithinSla] bit NULL,
    CONSTRAINT [PK_posting_attestations] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[regulator_bundles]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[regulator_bundles] (
    [Id] uniqueidentifier NOT NULL,
    [AcknowledgedAt] datetimeoffset(7) NULL,
    [AcknowledgementReference] nvarchar(100) NULL,
    [AutoSubmissionAttempted] bit NULL,
    [AutoSubmissionHookUrl] nvarchar(500) NULL,
    [AutoSubmissionResult] nvarchar(2000) NULL,
    [BankAcknowledgementsJson] nvarchar(max) NULL,
    [BundleHash] nvarchar(128) NOT NULL,
    [BundleReference] nvarchar(100) NOT NULL,
    [CanonicalJson] nvarchar(max) NULL,
    [CompilationCompletedAt] datetimeoffset(7) NULL,
    [CompilationStartedAt] datetimeoffset(7) NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [LegalFraming] nvarchar(max) NOT NULL,
    [LickSignature] nvarchar(500) NULL,
    [MissingLedgerStepJson] nvarchar(max) NULL,
    [NarrativeLockHistoryJson] nvarchar(max) NULL,
    [PatternCorrelationJson] nvarchar(max) NULL,
    [PdfHash] nvarchar(128) NULL,
    [PostingAttestationHistoryJson] nvarchar(max) NULL,
    [RegulatorCode] nvarchar(20) NOT NULL,
    [RegulatorName] nvarchar(200) NOT NULL,
    [SettlementProofJson] nvarchar(max) NULL,
    [SignedPdfBase64] nvarchar(max) NULL,
    [SpendabilityTestResultsJson] nvarchar(max) NULL,
    [Status] int NULL,
    [SubmissionReference] nvarchar(100) NULL,
    [SubmittedAt] datetimeoffset(7) NULL,
    [TargetBankCode] nvarchar(20) NOT NULL,
    [TargetBankName] nvarchar(200) NOT NULL,
    [TransactionId] uniqueidentifier NULL,
    [TransactionTimelineJson] nvarchar(max) NULL,
    [UpdatedAt] datetimeoffset(7) NULL,
    CONSTRAINT [PK_regulator_bundles] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[replay_settlement_records]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[replay_settlement_records] (
    [Id] uniqueidentifier NOT NULL,
    [ClearingAccountsDetailsJson] nvarchar(max) NULL,
    [ClearingAccountsReconciled] bit NULL,
    [CompletedAt] datetimeoffset(7) NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [DiscrepanciesJson] nvarchar(max) NULL,
    [EvidenceCollectedJson] nvarchar(max) NULL,
    [FailureReason] nvarchar(2000) NULL,
    [InitiatedAt] datetimeoffset(7) NULL,
    [InitiatedBy] nvarchar(200) NOT NULL,
    [IsSuccessful] bit NULL,
    [LickSignature] nvarchar(500) NULL,
    [Mode] int NULL,
    [NostroDetailsJson] nvarchar(max) NULL,
    [NostroReconciled] bit NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [ReplayReference] nvarchar(100) NOT NULL,
    [ReportGenerated] bit NULL,
    [ReportHash] nvarchar(128) NULL,
    [ReportPdfBase64] nvarchar(max) NULL,
    [SettlementProof] nvarchar(200) NOT NULL,
    [SettlementProofType] nvarchar(50) NOT NULL,
    [SuspenseLedgerDetailsJson] nvarchar(max) NULL,
    [SuspenseLedgerReconciled] bit NULL,
    [TransactionId] uniqueidentifier NULL,
    CONSTRAINT [PK_replay_settlement_records] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[auto_action_logs]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[auto_action_logs] (
    [Id] uniqueidentifier NOT NULL,
    [ActionCode] nvarchar(50) NOT NULL,
    [ActionPayloadJson] nvarchar(max) NULL,
    [ActionResultJson] nvarchar(max) NULL,
    [ActionType] int NULL,
    [CompletedAt] datetimeoffset(7) NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [Description] nvarchar(2000) NOT NULL,
    [FailureReason] nvarchar(2000) NULL,
    [HumanNotified] bit NULL,
    [HumanNotifiedAt] datetimeoffset(7) NULL,
    [InitiatedAt] datetimeoffset(7) NULL,
    [IsIrreversible] bit NULL,
    [IsSuccessful] bit NULL,
    [LickSignature] nvarchar(500) NULL,
    [NotifiedOperator] nvarchar(200) NULL,
    [RecordHash] nvarchar(128) NOT NULL,
    [TargetContactEmail] nvarchar(200) NULL,
    [TargetEntity] nvarchar(200) NULL,
    [TransactionId] uniqueidentifier NULL,
    [TriggerEventId] uniqueidentifier NULL,
    [TriggerType] nvarchar(100) NOT NULL,
    CONSTRAINT [PK_auto_action_logs] PRIMARY KEY ([Id])
    );
GO

IF OBJECT_ID(N'[ledger_finality].[spendability_tests]', N'U') IS NULL
    CREATE TABLE [ledger_finality].[spendability_tests] (
    [Id] uniqueidentifier NOT NULL,
    [CompletedAt] datetimeoffset(7) NULL,
    [CreatedAt] datetimeoffset(7) NULL,
    [FailureCode] nvarchar(50) NULL,
    [FailureReason] nvarchar(2000) NULL,
    [HasTriggeredViolation] bit NULL,
    [InitiatedAt] datetimeoffset(7) NULL,
    [LickSignature] nvarchar(500) NULL,
    [RawResponseJson] nvarchar(max) NULL,
    [RecordHash] nvarchar(128) NULL,
    [Result] int NULL,
    [TestAmountMinorUnits] bigint NULL,
    [TestCurrency] nvarchar(10) NULL,
    [TestReferenceId] nvarchar(100) NULL,
    [TestType] int NULL,
    [TimeoutDeadline] datetimeoffset(7) NULL,
    [TransactionId] uniqueidentifier NULL,
    [UpdatedAt] datetimeoffset(7) NULL,
    [ViolationTriggeredAt] datetimeoffset(7) NULL,
    CONSTRAINT [PK_spendability_tests] PRIMARY KEY ([Id])
    );
GO
IF OBJECT_ID(N'dbo.governance_audit_records', N'U') IS NULL
    CREATE TABLE dbo.governance_audit_records (
        id                          bigint IDENTITY(1,1) PRIMARY KEY,
        evaluation_id               nvarchar(64)  NOT NULL,
        transaction_id              nvarchar(64)  NOT NULL,
        correlation_id              nvarchar(64)  NOT NULL,
        operation_type              nvarchar(128) NOT NULL,
        decision                    int           NOT NULL,
        allowed                     bit           NOT NULL,
        reason_code                 nvarchar(256) NOT NULL,
        severity                    int           NOT NULL,
        banking_layer_results_json  nvarchar(max) NOT NULL DEFAULT '[]',
        omega_layer_results_json    nvarchar(max) NOT NULL DEFAULT '[]',
        conditions_json             nvarchar(max) NOT NULL DEFAULT '[]',
        transaction_context_json    nvarchar(max) NOT NULL DEFAULT '{}',
        payload_hash                nvarchar(128) NOT NULL,
        merkle_root                 nvarchar(128) NULL,
        evaluation_duration_ms      float         NOT NULL DEFAULT 0,
        currency                    nvarchar(8)   NOT NULL DEFAULT 'USD',
        amount                      decimal(28,8) NOT NULL DEFAULT 0,
        is_revalidation             bit           NOT NULL DEFAULT 0,
        actor_user_id               nvarchar(128) NULL,
        actor_service_id            nvarchar(128) NULL,
        evaluated_by                nvarchar(256) NOT NULL,
        evaluated_at_utc            datetimeoffset NOT NULL,
        created_at_utc              datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME()
    );
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_governance_audit_records_evaluation_id')
    CREATE UNIQUE INDEX IX_governance_audit_records_evaluation_id ON dbo.governance_audit_records (evaluation_id);
GO

IF OBJECT_ID(N'dbo.genesis_audit_logs', N'U') IS NULL
    CREATE TABLE dbo.genesis_audit_logs (
        id            bigint IDENTITY(1,1) PRIMARY KEY,
        epoch_id      nvarchar(64)    NOT NULL,
        timestamp_utc datetimeoffset  NOT NULL,
        entry_json    nvarchar(max)   NOT NULL
    );
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_genesis_audit_logs_epoch_id')
    CREATE INDEX IX_genesis_audit_logs_epoch_id ON dbo.genesis_audit_logs (epoch_id);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_genesis_audit_logs_timestamp_utc')
    CREATE INDEX IX_genesis_audit_logs_timestamp_utc ON dbo.genesis_audit_logs (timestamp_utc);
GO

IF OBJECT_ID(N'dbo.treasury_vault_entitlements', N'U') IS NULL
    CREATE TABLE dbo.treasury_vault_entitlements (
        tenant_id      nvarchar(256)   NOT NULL,
        principal_id   nvarchar(256)   NOT NULL,
        vault_id       nvarchar(256)   NOT NULL,
        currency       nvarchar(8)     NOT NULL,
        max_amount     decimal(18,2)   NOT NULL,
        is_active      bit             NOT NULL DEFAULT 1,
        granted_by     nvarchar(256)   NOT NULL,
        granted_at_utc datetimeoffset  NOT NULL DEFAULT SYSUTCDATETIME(),
        expires_at_utc datetimeoffset  NULL,
        evidence_ref   nvarchar(512)   NOT NULL DEFAULT '',
        CONSTRAINT PK_treasury_vault_entitlements
            PRIMARY KEY (tenant_id, principal_id, vault_id, currency)
    );
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_treasury_vault_entitlements_vault')
    CREATE INDEX IX_treasury_vault_entitlements_vault ON dbo.treasury_vault_entitlements (vault_id, is_active);
GO

IF OBJECT_ID(N'dbo.treasury_vault_beneficiaries', N'U') IS NULL
    CREATE TABLE dbo.treasury_vault_beneficiaries (
        tenant_id           nvarchar(256)  NOT NULL,
        vault_id            nvarchar(256)  NOT NULL,
        beneficiary_account nvarchar(128)  NOT NULL,
        currency            nvarchar(8)    NOT NULL,
        beneficiary_name    nvarchar(256)  NOT NULL DEFAULT '',
        purpose             nvarchar(512)  NOT NULL DEFAULT '',
        is_active           bit            NOT NULL DEFAULT 1,
        approved_by         nvarchar(256)  NOT NULL,
        approved_at_utc     datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME(),
        expires_at_utc      datetimeoffset NULL,
        evidence_ref        nvarchar(512)  NOT NULL DEFAULT '',
        CONSTRAINT PK_treasury_vault_beneficiaries
            PRIMARY KEY (tenant_id, vault_id, beneficiary_account, currency)
    );
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_treasury_vault_beneficiaries_vault')
    CREATE INDEX IX_treasury_vault_beneficiaries_vault ON dbo.treasury_vault_beneficiaries (vault_id, is_active);
GO

IF OBJECT_ID(N'dbo.krpt_events', N'U') IS NULL
    CREATE TABLE dbo.krpt_events (
        id                   uniqueidentifier NOT NULL DEFAULT NEWID(),
        event_id             nvarchar(128) NOT NULL,
        trigger_id           nvarchar(128) NOT NULL,
        event_type           nvarchar(64)  NOT NULL,
        name                 nvarchar(256) NOT NULL,
        severity             nvarchar(32)  NOT NULL DEFAULT 'info',
        source_system        nvarchar(128) NULL,
        vault_id             nvarchar(256) NULL,
        environment_id       nvarchar(128) NULL,
        incident_id          nvarchar(128) NULL,
        sentinel_operator_id nvarchar(128) NULL,
        payload_json         nvarchar(max) NULL,
        result_json          nvarchar(max) NULL,
        metadata             nvarchar(max) NULL,
        status               nvarchar(32)  NOT NULL DEFAULT 'pending',
        error_message        nvarchar(max) NULL,
        is_archived          bit           NOT NULL DEFAULT 0,
        archived_at          datetimeoffset NULL,
        archived_by          nvarchar(256) NULL,
        archive_reason       nvarchar(max) NULL,
        raised_at_utc        datetimeoffset NOT NULL,
        ingested_at_utc      datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME(),
        processed_at_utc     datetimeoffset NULL,
        completed_at_utc     datetimeoffset NULL,
        created_at           datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME(),
        row_version          rowversion,
        CONSTRAINT PK_krpt_events PRIMARY KEY (id)
    );
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_krpt_events_event_id')
    CREATE UNIQUE INDEX IX_krpt_events_event_id ON dbo.krpt_events (event_id);
GO

-- Sentinel persistence stores (queried by PostgresAnomalyRepository / InMemoryKrptEventStore)
IF OBJECT_ID(N'dbo.sentinel_anomalies', N'U') IS NULL
    CREATE TABLE dbo.sentinel_anomalies (
        id            int IDENTITY(1,1) PRIMARY KEY,
        anomaly_id    nvarchar(128)   NOT NULL,
        epoch_id      nvarchar(128)   NULL,
        vault_id      nvarchar(256)   NULL,
        anomaly_type  nvarchar(64)    NOT NULL,
        severity      nvarchar(32)    NOT NULL,
        status        nvarchar(32)    NOT NULL,
        description   nvarchar(max)   NULL,
        detected_at   datetimeoffset  NOT NULL,
        evidence_json nvarchar(max)   NULL
    );
GO
IF OBJECT_ID(N'dbo.sentinel_pending_transactions', N'U') IS NULL
    CREATE TABLE dbo.sentinel_pending_transactions (
        id            int IDENTITY(1,1) PRIMARY KEY,
        vault_id      nvarchar(256)  NOT NULL,
        epoch_id      nvarchar(128)  NOT NULL,
        evidence_json nvarchar(max)  NULL,
        created_at    datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME()
    );
GO
IF OBJECT_ID(N'dbo.sentinel_transaction_states', N'U') IS NULL
    CREATE TABLE dbo.sentinel_transaction_states (
        id             int IDENTITY(1,1) PRIMARY KEY,
        transaction_id nvarchar(128) NOT NULL,
        state_json     nvarchar(max) NULL
    );
GO
IF OBJECT_ID(N'dbo.sentinel_lock_states', N'U') IS NULL
    CREATE TABLE dbo.sentinel_lock_states (
        id             int IDENTITY(1,1) PRIMARY KEY,
        transaction_id nvarchar(128) NOT NULL,
        vault_id       nvarchar(256) NOT NULL,
        state_json     nvarchar(max) NULL
    );
GO
IF OBJECT_ID(N'dbo.sentinel_balance_states', N'U') IS NULL
    CREATE TABLE dbo.sentinel_balance_states (
        id          int IDENTITY(1,1) PRIMARY KEY,
        vault_id    nvarchar(256)  NOT NULL,
        state_json  nvarchar(max)  NULL,
        recorded_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME()
    );
GO
