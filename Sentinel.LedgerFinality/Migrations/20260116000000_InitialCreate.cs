using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable enable

namespace Sentinel.LedgerFinality.Migrations;

/// <summary>
/// Initial migration for Sentinel Ledger Finality Enforcement System.
/// Creates all tables for the 10-phase system.
/// </summary>
public partial class InitialCreate : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        // Create schema
        migrationBuilder.EnsureSchema(name: "ledger_finality");

        // Create transactions table (Phase 0-1: Canonical Ledger State Machine)
        migrationBuilder.CreateTable(
            name: "transactions",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                Uetr = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                Imad = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                Omad = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                CurrentState = table.Column<int>(type: "integer", nullable: false),
                PreviousState = table.Column<int>(type: "integer", nullable: true),
                StateVersion = table.Column<int>(type: "integer", nullable: false),
                AmountMinorUnits = table.Column<long>(type: "bigint", nullable: false),
                Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                SenderBankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                ReceiverBankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                Corridor = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                AccountType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                RailType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                AcknowledgedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                SettledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                PostedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                AvailableAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                SpendableAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                IsInViolation = table.Column<bool>(type: "boolean", nullable: false),
                ViolationType = table.Column<int>(type: "integer", nullable: true),
                ViolationDetectedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                IsFrozen = table.Column<bool>(type: "boolean", nullable: false),
                FreezeReason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                EscalationTier = table.Column<int>(type: "integer", nullable: false),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                LickSignedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                StateChainHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_transactions", x => x.Id);
            });

        // Create state_transitions table (Phase 1: Audit Trail)
        migrationBuilder.CreateTable(
            name: "state_transitions",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                FromState = table.Column<int>(type: "integer", nullable: false),
                ToState = table.Column<int>(type: "integer", nullable: false),
                TransitionedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                EvidenceType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                TriggerEvidence = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                TransactionReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                TransitionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                PreviousTransitionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                NextTransitionSlaDeadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                WithinSla = table.Column<bool>(type: "boolean", nullable: false),
                MetadataJson = table.Column<string>(type: "jsonb", nullable: true),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_state_transitions", x => x.Id);
                table.ForeignKey(
                    name: "FK_state_transitions_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create posting_attestations table (Phase 2: Posting Attestation Enforcement)
        migrationBuilder.CreateTable(
            name: "posting_attestations",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                BankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                BankName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                Statement = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                Status = table.Column<int>(type: "integer", nullable: false),
                IssuerType = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                IssuerId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                IssuerName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                BankSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RequestedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                RespondedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                SlaDeadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                WithinSla = table.Column<bool>(type: "boolean", nullable: false),
                ReminderCount = table.Column<int>(type: "integer", nullable: false),
                LastReminderAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                HasTriggeredEscalation = table.Column<bool>(type: "boolean", nullable: false),
                EscalationTriggeredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RecordHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                RawResponseJson = table.Column<string>(type: "jsonb", nullable: true),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_posting_attestations", x => x.Id);
                table.ForeignKey(
                    name: "FK_posting_attestations_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create hard_sla_clock_entries table (Phase 3: Hard SLA Clock)
        migrationBuilder.CreateTable(
            name: "hard_sla_clock_entries",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                SlaTier = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                ActionType = table.Column<int>(type: "integer", nullable: false),
                Deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                HoursFromSettlement = table.Column<int>(type: "integer", nullable: false),
                DeadlineReached = table.Column<bool>(type: "boolean", nullable: false),
                DeadlineReachedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                ActionExecuted = table.Column<bool>(type: "boolean", nullable: false),
                ActionExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                ActionResult = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                IsActive = table.Column<bool>(type: "boolean", nullable: false),
                SlaMet = table.Column<bool>(type: "boolean", nullable: false),
                SlaMetAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                TargetEntity = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                TargetContactEmail = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                NoticeContent = table.Column<string>(type: "character varying(5000)", maxLength: 5000, nullable: true),
                NoticeSentAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                RegulatorBundleId = table.Column<Guid>(type: "uuid", nullable: true),
                TreasuryInstructionId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RecordHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_hard_sla_clock_entries", x => x.Id);
                table.ForeignKey(
                    name: "FK_hard_sla_clock_entries_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create regulator_bundles table (Phase 4: Regulator Event Bundle)
        migrationBuilder.CreateTable(
            name: "regulator_bundles",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                Status = table.Column<int>(type: "integer", nullable: false),
                RegulatorCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                RegulatorName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                TargetBankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                TargetBankName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                BundleReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                LegalFraming = table.Column<string>(type: "character varying(5000)", maxLength: 5000, nullable: false),
                TransactionTimelineJson = table.Column<string>(type: "jsonb", nullable: true),
                SettlementProofJson = table.Column<string>(type: "jsonb", nullable: true),
                BankAcknowledgementsJson = table.Column<string>(type: "jsonb", nullable: true),
                MissingLedgerStepJson = table.Column<string>(type: "jsonb", nullable: true),
                PostingAttestationHistoryJson = table.Column<string>(type: "jsonb", nullable: true),
                SpendabilityTestResultsJson = table.Column<string>(type: "jsonb", nullable: true),
                NarrativeLockHistoryJson = table.Column<string>(type: "jsonb", nullable: true),
                PatternCorrelationJson = table.Column<string>(type: "jsonb", nullable: true),
                CanonicalJson = table.Column<string>(type: "jsonb", nullable: true),
                SignedPdfBase64 = table.Column<string>(type: "text", nullable: true),
                PdfHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                CompilationStartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                CompilationCompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                SubmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                SubmissionReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                AcknowledgedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                AcknowledgementReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                AutoSubmissionHookUrl = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                AutoSubmissionAttempted = table.Column<bool>(type: "boolean", nullable: false),
                AutoSubmissionResult = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                BundleHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_regulator_bundles", x => x.Id);
                table.ForeignKey(
                    name: "FK_regulator_bundles_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create narrative_locks table (Phase 5: Bank Narrative Lock)
        migrationBuilder.CreateTable(
            name: "narrative_locks",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                BankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                SequenceNumber = table.Column<int>(type: "integer", nullable: false),
                NarrativeText = table.Column<string>(type: "character varying(5000)", maxLength: 5000, nullable: false),
                NarrativeHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                Status = table.Column<int>(type: "integer", nullable: false),
                IsFirstNarrative = table.Column<bool>(type: "boolean", nullable: false),
                PriorNarrativeHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                DeltaExplanation = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                DriftDetected = table.Column<bool>(type: "boolean", nullable: false),
                DriftScore = table.Column<int>(type: "integer", nullable: false),
                CredibilityBreachTriggered = table.Column<bool>(type: "boolean", nullable: false),
                CredibilityBreachAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                NarrativeSource = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                NarrativeProvider = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                ReceivedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_narrative_locks", x => x.Id);
                table.ForeignKey(
                    name: "FK_narrative_locks_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create replay_settlement_records table (Phase 6: Replay & Forced Reconciliation)
        migrationBuilder.CreateTable(
            name: "replay_settlement_records",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                Mode = table.Column<int>(type: "integer", nullable: false),
                ReplayReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                SettlementProof = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                SettlementProofType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                IsSuccessful = table.Column<bool>(type: "boolean", nullable: false),
                FailureReason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                SuspenseLedgerReconciled = table.Column<bool>(type: "boolean", nullable: false),
                SuspenseLedgerDetailsJson = table.Column<string>(type: "jsonb", nullable: true),
                NostroReconciled = table.Column<bool>(type: "boolean", nullable: false),
                NostroDetailsJson = table.Column<string>(type: "jsonb", nullable: true),
                ClearingAccountsReconciled = table.Column<bool>(type: "boolean", nullable: false),
                ClearingAccountsDetailsJson = table.Column<string>(type: "jsonb", nullable: true),
                EvidenceCollectedJson = table.Column<string>(type: "jsonb", nullable: true),
                DiscrepanciesJson = table.Column<string>(type: "jsonb", nullable: true),
                ReportGenerated = table.Column<bool>(type: "boolean", nullable: false),
                ReportPdfBase64 = table.Column<string>(type: "text", nullable: true),
                ReportHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                InitiatedBy = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RecordHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_replay_settlement_records", x => x.Id);
                table.ForeignKey(
                    name: "FK_replay_settlement_records_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create spendability_tests table (Phase 7: Spendability Assertion)
        migrationBuilder.CreateTable(
            name: "spendability_tests",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                TestType = table.Column<int>(type: "integer", nullable: false),
                Result = table.Column<int>(type: "integer", nullable: false),
                TestAmountMinorUnits = table.Column<long>(type: "bigint", nullable: false),
                TestCurrency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                TimeoutDeadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                TestReferenceId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                FailureReason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                FailureCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                HasTriggeredViolation = table.Column<bool>(type: "boolean", nullable: false),
                ViolationTriggeredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                RawResponseJson = table.Column<string>(type: "jsonb", nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RecordHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_spendability_tests", x => x.Id);
                table.ForeignKey(
                    name: "FK_spendability_tests_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create pattern_trackers table (Phase 8: Cross-Bank Pattern Correlation)
        migrationBuilder.CreateTable(
            name: "pattern_trackers",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                PatternType = table.Column<int>(type: "integer", nullable: false),
                PatternCode = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                Description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                BankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                BankName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                Corridor = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                AccountType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                AmountThresholdMinorUnits = table.Column<long>(type: "bigint", nullable: true),
                TimeOfDayStart = table.Column<int>(type: "integer", nullable: true),
                TimeOfDayEnd = table.Column<int>(type: "integer", nullable: true),
                OccurrenceCount = table.Column<int>(type: "integer", nullable: false),
                FirstOccurrenceAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                LastOccurrenceAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                AverageDelayMinutes = table.Column<double>(type: "double precision", nullable: false),
                MaxDelayMinutes = table.Column<int>(type: "integer", nullable: false),
                MinDelayMinutes = table.Column<int>(type: "integer", nullable: false),
                ConfidenceScore = table.Column<double>(type: "double precision", nullable: false),
                IsExposed = table.Column<bool>(type: "boolean", nullable: false),
                ExposedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                RegulatorBundleId = table.Column<Guid>(type: "uuid", nullable: true),
                RiskWeight = table.Column<int>(type: "integer", nullable: false),
                HasElevatedRisk = table.Column<bool>(type: "boolean", nullable: false),
                RiskElevatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                ContributingTransactionIdsJson = table.Column<string>(type: "jsonb", nullable: true),
                AnalysisDataJson = table.Column<string>(type: "jsonb", nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RecordHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                IsActive = table.Column<bool>(type: "boolean", nullable: false),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_pattern_trackers", x => x.Id);
            });

        // Create pattern_exposure_reports table (Phase 8: Pattern Exposure Reports)
        migrationBuilder.CreateTable(
            name: "pattern_exposure_reports",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                ReportReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                Title = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                PeriodStart = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                PeriodEnd = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                TargetBankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                TargetBankName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                TargetCorridor = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                PatternCount = table.Column<int>(type: "integer", nullable: false),
                TotalTransactionsAnalyzed = table.Column<int>(type: "integer", nullable: false),
                TotalViolationsDetected = table.Column<int>(type: "integer", nullable: false),
                OverallRiskScore = table.Column<int>(type: "integer", nullable: false),
                ExecutiveSummary = table.Column<string>(type: "character varying(5000)", maxLength: 5000, nullable: false),
                PatternDetailsJson = table.Column<string>(type: "jsonb", nullable: true),
                StatisticalAnalysisJson = table.Column<string>(type: "jsonb", nullable: true),
                RecommendationsJson = table.Column<string>(type: "jsonb", nullable: true),
                GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                PdfBase64 = table.Column<string>(type: "text", nullable: true),
                PdfHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                IsSubmittedToRegulator = table.Column<bool>(type: "boolean", nullable: false),
                SubmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                RegulatorAckReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                ReportHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_pattern_exposure_reports", x => x.Id);
            });

        // Create violation_events table (Violation Tracking)
        migrationBuilder.CreateTable(
            name: "violation_events",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                ViolationType = table.Column<int>(type: "integer", nullable: false),
                ViolationCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                Description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                Severity = table.Column<int>(type: "integer", nullable: false),
                ExpectedState = table.Column<int>(type: "integer", nullable: true),
                ActualState = table.Column<int>(type: "integer", nullable: true),
                BreachedSla = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                SlaDeadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                SlaOverage = table.Column<TimeSpan>(type: "interval", nullable: true),
                ResponsibleBankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                DetectedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                IsAcknowledged = table.Column<bool>(type: "boolean", nullable: false),
                AcknowledgedBy = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                AcknowledgedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                HasTriggeredAutoEscalation = table.Column<bool>(type: "boolean", nullable: false),
                AutoEscalationTriggeredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                EscalationTierAtViolation = table.Column<int>(type: "integer", nullable: false),
                HasRegulatorBundle = table.Column<bool>(type: "boolean", nullable: false),
                RegulatorBundleId = table.Column<Guid>(type: "uuid", nullable: true),
                EvidenceJson = table.Column<string>(type: "jsonb", nullable: true),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RecordHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                IsResolved = table.Column<bool>(type: "boolean", nullable: false),
                ResolutionDescription = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_violation_events", x => x.Id);
                table.ForeignKey(
                    name: "FK_violation_events_regulator_bundles_RegulatorBundleId",
                    column: x => x.RegulatorBundleId,
                    principalSchema: "ledger_finality",
                    principalTable: "regulator_bundles",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.SetNull);
                table.ForeignKey(
                    name: "FK_violation_events_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create auto_action_logs table (Phase 9: Sentinel Auto-Execution)
        migrationBuilder.CreateTable(
            name: "auto_action_logs",
            schema: "ledger_finality",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                ActionType = table.Column<int>(type: "integer", nullable: false),
                ActionCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                Description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                TriggerType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                TriggerEventId = table.Column<Guid>(type: "uuid", nullable: true),
                InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                IsSuccessful = table.Column<bool>(type: "boolean", nullable: false),
                FailureReason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                TargetEntity = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                TargetContactEmail = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                ActionPayloadJson = table.Column<string>(type: "jsonb", nullable: true),
                ActionResultJson = table.Column<string>(type: "jsonb", nullable: true),
                HumanNotified = table.Column<bool>(type: "boolean", nullable: false),
                HumanNotifiedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                NotifiedOperator = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                IsIrreversible = table.Column<bool>(type: "boolean", nullable: false),
                LickSignature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                RecordHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_auto_action_logs", x => x.Id);
                table.ForeignKey(
                    name: "FK_auto_action_logs_transactions_TransactionId",
                    column: x => x.TransactionId,
                    principalSchema: "ledger_finality",
                    principalTable: "transactions",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        // Create indexes
        migrationBuilder.CreateIndex(
            name: "IX_transactions_KoreId",
            schema: "ledger_finality",
            table: "transactions",
            column: "KoreId",
            unique: true);

        migrationBuilder.CreateIndex(
            name: "IX_transactions_Uetr",
            schema: "ledger_finality",
            table: "transactions",
            column: "Uetr");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_Imad",
            schema: "ledger_finality",
            table: "transactions",
            column: "Imad");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_Omad",
            schema: "ledger_finality",
            table: "transactions",
            column: "Omad");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_CurrentState",
            schema: "ledger_finality",
            table: "transactions",
            column: "CurrentState");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_IsInViolation",
            schema: "ledger_finality",
            table: "transactions",
            column: "IsInViolation");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_IsFrozen",
            schema: "ledger_finality",
            table: "transactions",
            column: "IsFrozen");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_SenderBankCode",
            schema: "ledger_finality",
            table: "transactions",
            column: "SenderBankCode");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_ReceiverBankCode",
            schema: "ledger_finality",
            table: "transactions",
            column: "ReceiverBankCode");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_Corridor",
            schema: "ledger_finality",
            table: "transactions",
            column: "Corridor");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_SettledAt",
            schema: "ledger_finality",
            table: "transactions",
            column: "SettledAt");

        migrationBuilder.CreateIndex(
            name: "IX_transactions_CurrentState_IsInViolation",
            schema: "ledger_finality",
            table: "transactions",
            columns: new[] { "CurrentState", "IsInViolation" });

        migrationBuilder.CreateIndex(
            name: "IX_transactions_ReceiverBankCode_CurrentState",
            schema: "ledger_finality",
            table: "transactions",
            columns: new[] { "ReceiverBankCode", "CurrentState" });

        migrationBuilder.CreateIndex(
            name: "IX_state_transitions_TransactionId",
            schema: "ledger_finality",
            table: "state_transitions",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_state_transitions_TransitionedAt",
            schema: "ledger_finality",
            table: "state_transitions",
            column: "TransitionedAt");

        migrationBuilder.CreateIndex(
            name: "IX_state_transitions_TransactionId_TransitionedAt",
            schema: "ledger_finality",
            table: "state_transitions",
            columns: new[] { "TransactionId", "TransitionedAt" });

        migrationBuilder.CreateIndex(
            name: "IX_posting_attestations_TransactionId",
            schema: "ledger_finality",
            table: "posting_attestations",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_posting_attestations_BankCode",
            schema: "ledger_finality",
            table: "posting_attestations",
            column: "BankCode");

        migrationBuilder.CreateIndex(
            name: "IX_posting_attestations_Status",
            schema: "ledger_finality",
            table: "posting_attestations",
            column: "Status");

        migrationBuilder.CreateIndex(
            name: "IX_posting_attestations_SlaDeadline",
            schema: "ledger_finality",
            table: "posting_attestations",
            column: "SlaDeadline");

        migrationBuilder.CreateIndex(
            name: "IX_posting_attestations_Status_SlaDeadline",
            schema: "ledger_finality",
            table: "posting_attestations",
            columns: new[] { "Status", "SlaDeadline" });

        migrationBuilder.CreateIndex(
            name: "IX_hard_sla_clock_entries_TransactionId",
            schema: "ledger_finality",
            table: "hard_sla_clock_entries",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_hard_sla_clock_entries_Deadline",
            schema: "ledger_finality",
            table: "hard_sla_clock_entries",
            column: "Deadline");

        migrationBuilder.CreateIndex(
            name: "IX_hard_sla_clock_entries_IsActive",
            schema: "ledger_finality",
            table: "hard_sla_clock_entries",
            column: "IsActive");

        migrationBuilder.CreateIndex(
            name: "IX_hard_sla_clock_entries_IsActive_Deadline",
            schema: "ledger_finality",
            table: "hard_sla_clock_entries",
            columns: new[] { "IsActive", "Deadline" });

        migrationBuilder.CreateIndex(
            name: "IX_hard_sla_clock_entries_DeadlineReached_ActionExecuted",
            schema: "ledger_finality",
            table: "hard_sla_clock_entries",
            columns: new[] { "DeadlineReached", "ActionExecuted" });

        migrationBuilder.CreateIndex(
            name: "IX_regulator_bundles_TransactionId",
            schema: "ledger_finality",
            table: "regulator_bundles",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_regulator_bundles_BundleReference",
            schema: "ledger_finality",
            table: "regulator_bundles",
            column: "BundleReference",
            unique: true);

        migrationBuilder.CreateIndex(
            name: "IX_regulator_bundles_Status",
            schema: "ledger_finality",
            table: "regulator_bundles",
            column: "Status");

        migrationBuilder.CreateIndex(
            name: "IX_regulator_bundles_RegulatorCode",
            schema: "ledger_finality",
            table: "regulator_bundles",
            column: "RegulatorCode");

        migrationBuilder.CreateIndex(
            name: "IX_regulator_bundles_TargetBankCode",
            schema: "ledger_finality",
            table: "regulator_bundles",
            column: "TargetBankCode");

        migrationBuilder.CreateIndex(
            name: "IX_narrative_locks_TransactionId",
            schema: "ledger_finality",
            table: "narrative_locks",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_narrative_locks_BankCode",
            schema: "ledger_finality",
            table: "narrative_locks",
            column: "BankCode");

        migrationBuilder.CreateIndex(
            name: "IX_narrative_locks_NarrativeHash",
            schema: "ledger_finality",
            table: "narrative_locks",
            column: "NarrativeHash");

        migrationBuilder.CreateIndex(
            name: "IX_narrative_locks_Status",
            schema: "ledger_finality",
            table: "narrative_locks",
            column: "Status");

        migrationBuilder.CreateIndex(
            name: "IX_narrative_locks_TransactionId_SequenceNumber",
            schema: "ledger_finality",
            table: "narrative_locks",
            columns: new[] { "TransactionId", "SequenceNumber" });

        migrationBuilder.CreateIndex(
            name: "IX_replay_settlement_records_TransactionId",
            schema: "ledger_finality",
            table: "replay_settlement_records",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_replay_settlement_records_ReplayReference",
            schema: "ledger_finality",
            table: "replay_settlement_records",
            column: "ReplayReference",
            unique: true);

        migrationBuilder.CreateIndex(
            name: "IX_replay_settlement_records_InitiatedAt",
            schema: "ledger_finality",
            table: "replay_settlement_records",
            column: "InitiatedAt");

        migrationBuilder.CreateIndex(
            name: "IX_spendability_tests_TransactionId",
            schema: "ledger_finality",
            table: "spendability_tests",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_spendability_tests_TestType",
            schema: "ledger_finality",
            table: "spendability_tests",
            column: "TestType");

        migrationBuilder.CreateIndex(
            name: "IX_spendability_tests_Result",
            schema: "ledger_finality",
            table: "spendability_tests",
            column: "Result");

        migrationBuilder.CreateIndex(
            name: "IX_spendability_tests_TransactionId_TestType",
            schema: "ledger_finality",
            table: "spendability_tests",
            columns: new[] { "TransactionId", "TestType" });

        migrationBuilder.CreateIndex(
            name: "IX_pattern_trackers_PatternCode",
            schema: "ledger_finality",
            table: "pattern_trackers",
            column: "PatternCode",
            unique: true);

        migrationBuilder.CreateIndex(
            name: "IX_pattern_trackers_PatternType",
            schema: "ledger_finality",
            table: "pattern_trackers",
            column: "PatternType");

        migrationBuilder.CreateIndex(
            name: "IX_pattern_trackers_BankCode",
            schema: "ledger_finality",
            table: "pattern_trackers",
            column: "BankCode");

        migrationBuilder.CreateIndex(
            name: "IX_pattern_trackers_Corridor",
            schema: "ledger_finality",
            table: "pattern_trackers",
            column: "Corridor");

        migrationBuilder.CreateIndex(
            name: "IX_pattern_trackers_IsActive",
            schema: "ledger_finality",
            table: "pattern_trackers",
            column: "IsActive");

        migrationBuilder.CreateIndex(
            name: "IX_pattern_trackers_ConfidenceScore",
            schema: "ledger_finality",
            table: "pattern_trackers",
            column: "ConfidenceScore");

        migrationBuilder.CreateIndex(
            name: "IX_pattern_trackers_BankCode_PatternType",
            schema: "ledger_finality",
            table: "pattern_trackers",
            columns: new[] { "BankCode", "PatternType" });

        migrationBuilder.CreateIndex(
            name: "IX_pattern_exposure_reports_ReportReference",
            schema: "ledger_finality",
            table: "pattern_exposure_reports",
            column: "ReportReference",
            unique: true);

        migrationBuilder.CreateIndex(
            name: "IX_pattern_exposure_reports_TargetBankCode",
            schema: "ledger_finality",
            table: "pattern_exposure_reports",
            column: "TargetBankCode");

        migrationBuilder.CreateIndex(
            name: "IX_pattern_exposure_reports_GeneratedAt",
            schema: "ledger_finality",
            table: "pattern_exposure_reports",
            column: "GeneratedAt");

        migrationBuilder.CreateIndex(
            name: "IX_violation_events_TransactionId",
            schema: "ledger_finality",
            table: "violation_events",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_violation_events_ViolationType",
            schema: "ledger_finality",
            table: "violation_events",
            column: "ViolationType");

        migrationBuilder.CreateIndex(
            name: "IX_violation_events_DetectedAt",
            schema: "ledger_finality",
            table: "violation_events",
            column: "DetectedAt");

        migrationBuilder.CreateIndex(
            name: "IX_violation_events_IsResolved",
            schema: "ledger_finality",
            table: "violation_events",
            column: "IsResolved");

        migrationBuilder.CreateIndex(
            name: "IX_violation_events_ResponsibleBankCode",
            schema: "ledger_finality",
            table: "violation_events",
            column: "ResponsibleBankCode");

        migrationBuilder.CreateIndex(
            name: "IX_violation_events_ViolationType_IsResolved",
            schema: "ledger_finality",
            table: "violation_events",
            columns: new[] { "ViolationType", "IsResolved" });

        migrationBuilder.CreateIndex(
            name: "IX_violation_events_RegulatorBundleId",
            schema: "ledger_finality",
            table: "violation_events",
            column: "RegulatorBundleId");

        migrationBuilder.CreateIndex(
            name: "IX_auto_action_logs_TransactionId",
            schema: "ledger_finality",
            table: "auto_action_logs",
            column: "TransactionId");

        migrationBuilder.CreateIndex(
            name: "IX_auto_action_logs_ActionType",
            schema: "ledger_finality",
            table: "auto_action_logs",
            column: "ActionType");

        migrationBuilder.CreateIndex(
            name: "IX_auto_action_logs_InitiatedAt",
            schema: "ledger_finality",
            table: "auto_action_logs",
            column: "InitiatedAt");

        migrationBuilder.CreateIndex(
            name: "IX_auto_action_logs_IsSuccessful",
            schema: "ledger_finality",
            table: "auto_action_logs",
            column: "IsSuccessful");

        migrationBuilder.CreateIndex(
            name: "IX_auto_action_logs_ActionType_InitiatedAt",
            schema: "ledger_finality",
            table: "auto_action_logs",
            columns: new[] { "ActionType", "InitiatedAt" });
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.DropTable(name: "auto_action_logs", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "violation_events", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "pattern_exposure_reports", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "pattern_trackers", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "spendability_tests", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "replay_settlement_records", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "narrative_locks", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "regulator_bundles", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "hard_sla_clock_entries", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "posting_attestations", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "state_transitions", schema: "ledger_finality");
        migrationBuilder.DropTable(name: "transactions", schema: "ledger_finality");
    }
}
