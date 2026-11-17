using System;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using Sentinel.LedgerFinality.Data;

#nullable disable

namespace Sentinel.LedgerFinality.Migrations
{
    /// <inheritdoc />
    [DbContext(typeof(LedgerFinalityDbContext))]
    [Migration("20261006005919_SqlServerBaseline")]
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "ledger_finality");

            migrationBuilder.CreateTable(
                name: "pattern_exposure_reports",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ReportReference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    Title = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    PeriodStart = table.Column<DateTime>(type: "datetime2", nullable: false),
                    PeriodEnd = table.Column<DateTime>(type: "datetime2", nullable: false),
                    TargetBankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    TargetBankName = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    TargetCorridor = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    PatternCount = table.Column<int>(type: "int", nullable: false),
                    TotalTransactionsAnalyzed = table.Column<int>(type: "int", nullable: false),
                    TotalViolationsDetected = table.Column<int>(type: "int", nullable: false),
                    OverallRiskScore = table.Column<int>(type: "int", nullable: false),
                    ExecutiveSummary = table.Column<string>(type: "nvarchar(max)", maxLength: 5000, nullable: false),
                    PatternDetailsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    StatisticalAnalysisJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RecommendationsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    GeneratedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    PdfBase64 = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PdfHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    IsSubmittedToRegulator = table.Column<bool>(type: "bit", nullable: false),
                    SubmittedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RegulatorAckReference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    ReportHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_pattern_exposure_reports", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "pattern_trackers",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    PatternType = table.Column<int>(type: "int", nullable: false),
                    PatternCode = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    Description = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    BankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    BankName = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    Corridor = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    AccountType = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    Currency = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: true),
                    AmountThresholdMinorUnits = table.Column<long>(type: "bigint", nullable: true),
                    TimeOfDayStart = table.Column<TimeSpan>(type: "time", nullable: true),
                    TimeOfDayEnd = table.Column<TimeSpan>(type: "time", nullable: true),
                    OccurrenceCount = table.Column<int>(type: "int", nullable: false),
                    FirstOccurrenceAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastOccurrenceAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AverageDelayMinutes = table.Column<double>(type: "float", nullable: true),
                    MaxDelayMinutes = table.Column<double>(type: "float", nullable: true),
                    MinDelayMinutes = table.Column<double>(type: "float", nullable: true),
                    ConfidenceScore = table.Column<int>(type: "int", nullable: false),
                    IsExposed = table.Column<bool>(type: "bit", nullable: false),
                    ExposedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RegulatorBundleId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    RiskWeight = table.Column<int>(type: "int", nullable: false),
                    HasElevatedRisk = table.Column<bool>(type: "bit", nullable: false),
                    RiskElevatedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ContributingTransactionIdsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AnalysisDataJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_pattern_trackers", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "transactions",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    KoreId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    Uetr = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    Imad = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    Omad = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    CurrentState = table.Column<int>(type: "int", nullable: false),
                    PreviousState = table.Column<int>(type: "int", nullable: true),
                    StateVersion = table.Column<int>(type: "int", nullable: false),
                    AmountMinorUnits = table.Column<long>(type: "bigint", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    SenderBankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    ReceiverBankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    Corridor = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    AccountType = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    RailType = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    InitiatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AcknowledgedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SettledAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    PostedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    AvailableAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SpendableAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    IsInViolation = table.Column<bool>(type: "bit", nullable: false),
                    ViolationType = table.Column<int>(type: "int", nullable: true),
                    ViolationDetectedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    IsFrozen = table.Column<bool>(type: "bit", nullable: false),
                    FreezeReason = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    EscalationTier = table.Column<int>(type: "int", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    LickSignedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    StateChainHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_transactions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "auto_action_logs",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ActionType = table.Column<int>(type: "int", nullable: false),
                    ActionCode = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    Description = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    TriggerType = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    TriggerEventId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    InitiatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    IsSuccessful = table.Column<bool>(type: "bit", nullable: false),
                    FailureReason = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    TargetEntity = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    TargetContactEmail = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    ActionPayloadJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ActionResultJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    HumanNotified = table.Column<bool>(type: "bit", nullable: false),
                    HumanNotifiedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    NotifiedOperator = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    IsIrreversible = table.Column<bool>(type: "bit", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateTable(
                name: "hard_sla_clock_entries",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SlaTier = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    ActionType = table.Column<int>(type: "int", nullable: false),
                    Deadline = table.Column<DateTime>(type: "datetime2", nullable: false),
                    HoursFromSettlement = table.Column<int>(type: "int", nullable: false),
                    DeadlineReached = table.Column<bool>(type: "bit", nullable: false),
                    DeadlineReachedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ActionExecuted = table.Column<bool>(type: "bit", nullable: false),
                    ActionExecutedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ActionResult = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    SlaMet = table.Column<bool>(type: "bit", nullable: false),
                    SlaMetAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    TargetEntity = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    TargetContactEmail = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    NoticeContent = table.Column<string>(type: "nvarchar(max)", maxLength: 5000, nullable: true),
                    NoticeSentAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RegulatorBundleId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    TreasuryInstructionId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateTable(
                name: "narrative_locks",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    BankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    SequenceNumber = table.Column<int>(type: "int", nullable: false),
                    NarrativeText = table.Column<string>(type: "nvarchar(max)", maxLength: 5000, nullable: false),
                    NarrativeHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    Status = table.Column<int>(type: "int", nullable: false),
                    IsFirstNarrative = table.Column<bool>(type: "bit", nullable: false),
                    PriorNarrativeHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    DeltaExplanation = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    DriftDetected = table.Column<bool>(type: "bit", nullable: false),
                    DriftScore = table.Column<int>(type: "int", nullable: true),
                    CredibilityBreachTriggered = table.Column<bool>(type: "bit", nullable: false),
                    CredibilityBreachAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    NarrativeSource = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    NarrativeProvider = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    ReceivedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateTable(
                name: "posting_attestations",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    BankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    BankName = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    Statement = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    Status = table.Column<int>(type: "int", nullable: false),
                    IssuerType = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    IssuerId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    IssuerName = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    BankSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RequestedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    RespondedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SlaDeadline = table.Column<DateTime>(type: "datetime2", nullable: false),
                    WithinSla = table.Column<bool>(type: "bit", nullable: false),
                    ReminderCount = table.Column<int>(type: "int", nullable: false),
                    LastReminderAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    HasTriggeredEscalation = table.Column<bool>(type: "bit", nullable: false),
                    EscalationTriggeredAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    RawResponseJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateTable(
                name: "regulator_bundles",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Status = table.Column<int>(type: "int", nullable: false),
                    RegulatorCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    RegulatorName = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    TargetBankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    TargetBankName = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    BundleReference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    LegalFraming = table.Column<string>(type: "nvarchar(max)", maxLength: 5000, nullable: false),
                    TransactionTimelineJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SettlementProofJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    BankAcknowledgementsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    MissingLedgerStepJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PostingAttestationHistoryJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SpendabilityTestResultsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    NarrativeLockHistoryJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PatternCorrelationJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CanonicalJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SignedPdfBase64 = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PdfHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    CompilationStartedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CompilationCompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SubmittedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SubmissionReference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    AcknowledgedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    AcknowledgementReference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    AutoSubmissionHookUrl = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    AutoSubmissionAttempted = table.Column<bool>(type: "bit", nullable: false),
                    AutoSubmissionResult = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    BundleHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateTable(
                name: "replay_settlement_records",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Mode = table.Column<int>(type: "int", nullable: false),
                    ReplayReference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    SettlementProof = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    SettlementProofType = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    InitiatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    IsSuccessful = table.Column<bool>(type: "bit", nullable: false),
                    FailureReason = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    SuspenseLedgerReconciled = table.Column<bool>(type: "bit", nullable: false),
                    SuspenseLedgerDetailsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    NostroReconciled = table.Column<bool>(type: "bit", nullable: false),
                    NostroDetailsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ClearingAccountsReconciled = table.Column<bool>(type: "bit", nullable: false),
                    ClearingAccountsDetailsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EvidenceCollectedJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    DiscrepanciesJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ReportGenerated = table.Column<bool>(type: "bit", nullable: false),
                    ReportPdfBase64 = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ReportHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    InitiatedBy = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateTable(
                name: "spendability_tests",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TestType = table.Column<int>(type: "int", nullable: false),
                    Result = table.Column<int>(type: "int", nullable: false),
                    TestAmountMinorUnits = table.Column<long>(type: "bigint", nullable: true),
                    TestCurrency = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: true),
                    InitiatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    TimeoutDeadline = table.Column<DateTime>(type: "datetime2", nullable: false),
                    TestReferenceId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    FailureReason = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    FailureCode = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    HasTriggeredViolation = table.Column<bool>(type: "bit", nullable: false),
                    ViolationTriggeredAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RawResponseJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateTable(
                name: "state_transitions",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    FromState = table.Column<int>(type: "int", nullable: false),
                    ToState = table.Column<int>(type: "int", nullable: false),
                    TransitionedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    TriggerEvidence = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    EvidenceType = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    KoreId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    TransactionReference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    TransitionHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    PreviousTransitionHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    NextTransitionSlaDeadline = table.Column<DateTime>(type: "datetime2", nullable: true),
                    WithinSla = table.Column<bool>(type: "bit", nullable: false),
                    MetadataJson = table.Column<string>(type: "nvarchar(max)", nullable: true)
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

            migrationBuilder.CreateTable(
                name: "violation_events",
                schema: "ledger_finality",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ViolationType = table.Column<int>(type: "int", nullable: false),
                    ViolationCode = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    Description = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    Severity = table.Column<int>(type: "int", nullable: false),
                    ExpectedState = table.Column<int>(type: "int", nullable: true),
                    ActualState = table.Column<int>(type: "int", nullable: true),
                    BreachedSla = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    SlaDeadline = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SlaOverage = table.Column<TimeSpan>(type: "time", nullable: true),
                    ResponsibleBankCode = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    DetectedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IsAcknowledged = table.Column<bool>(type: "bit", nullable: false),
                    AcknowledgedBy = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    AcknowledgedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    HasTriggeredAutoEscalation = table.Column<bool>(type: "bit", nullable: false),
                    AutoEscalationTriggeredAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    EscalationTierAtViolation = table.Column<int>(type: "int", nullable: false),
                    HasRegulatorBundle = table.Column<bool>(type: "bit", nullable: false),
                    RegulatorBundleId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    EvidenceJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    IsResolved = table.Column<bool>(type: "bit", nullable: false),
                    ResolutionDescription = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    ResolvedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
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

            migrationBuilder.CreateIndex(
                name: "IX_auto_action_logs_ActionType",
                schema: "ledger_finality",
                table: "auto_action_logs",
                column: "ActionType");

            migrationBuilder.CreateIndex(
                name: "IX_auto_action_logs_ActionType_InitiatedAt",
                schema: "ledger_finality",
                table: "auto_action_logs",
                columns: new[] { "ActionType", "InitiatedAt" });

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
                name: "IX_auto_action_logs_TransactionId",
                schema: "ledger_finality",
                table: "auto_action_logs",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_hard_sla_clock_entries_Deadline",
                schema: "ledger_finality",
                table: "hard_sla_clock_entries",
                column: "Deadline");

            migrationBuilder.CreateIndex(
                name: "IX_hard_sla_clock_entries_DeadlineReached_ActionExecuted",
                schema: "ledger_finality",
                table: "hard_sla_clock_entries",
                columns: new[] { "DeadlineReached", "ActionExecuted" });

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
                name: "IX_hard_sla_clock_entries_TransactionId",
                schema: "ledger_finality",
                table: "hard_sla_clock_entries",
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
                name: "IX_narrative_locks_TransactionId",
                schema: "ledger_finality",
                table: "narrative_locks",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_narrative_locks_TransactionId_SequenceNumber",
                schema: "ledger_finality",
                table: "narrative_locks",
                columns: new[] { "TransactionId", "SequenceNumber" });

            migrationBuilder.CreateIndex(
                name: "IX_pattern_exposure_reports_GeneratedAt",
                schema: "ledger_finality",
                table: "pattern_exposure_reports",
                column: "GeneratedAt");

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
                name: "IX_pattern_trackers_BankCode",
                schema: "ledger_finality",
                table: "pattern_trackers",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_pattern_trackers_BankCode_PatternType",
                schema: "ledger_finality",
                table: "pattern_trackers",
                columns: new[] { "BankCode", "PatternType" });

            migrationBuilder.CreateIndex(
                name: "IX_pattern_trackers_ConfidenceScore",
                schema: "ledger_finality",
                table: "pattern_trackers",
                column: "ConfidenceScore");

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
                name: "IX_posting_attestations_BankCode",
                schema: "ledger_finality",
                table: "posting_attestations",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_posting_attestations_SlaDeadline",
                schema: "ledger_finality",
                table: "posting_attestations",
                column: "SlaDeadline");

            migrationBuilder.CreateIndex(
                name: "IX_posting_attestations_Status",
                schema: "ledger_finality",
                table: "posting_attestations",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_posting_attestations_Status_SlaDeadline",
                schema: "ledger_finality",
                table: "posting_attestations",
                columns: new[] { "Status", "SlaDeadline" });

            migrationBuilder.CreateIndex(
                name: "IX_posting_attestations_TransactionId",
                schema: "ledger_finality",
                table: "posting_attestations",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_regulator_bundles_BundleReference",
                schema: "ledger_finality",
                table: "regulator_bundles",
                column: "BundleReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_regulator_bundles_RegulatorCode",
                schema: "ledger_finality",
                table: "regulator_bundles",
                column: "RegulatorCode");

            migrationBuilder.CreateIndex(
                name: "IX_regulator_bundles_Status",
                schema: "ledger_finality",
                table: "regulator_bundles",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_regulator_bundles_TargetBankCode",
                schema: "ledger_finality",
                table: "regulator_bundles",
                column: "TargetBankCode");

            migrationBuilder.CreateIndex(
                name: "IX_regulator_bundles_TransactionId",
                schema: "ledger_finality",
                table: "regulator_bundles",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_replay_settlement_records_InitiatedAt",
                schema: "ledger_finality",
                table: "replay_settlement_records",
                column: "InitiatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_replay_settlement_records_ReplayReference",
                schema: "ledger_finality",
                table: "replay_settlement_records",
                column: "ReplayReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_replay_settlement_records_TransactionId",
                schema: "ledger_finality",
                table: "replay_settlement_records",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_spendability_tests_Result",
                schema: "ledger_finality",
                table: "spendability_tests",
                column: "Result");

            migrationBuilder.CreateIndex(
                name: "IX_spendability_tests_TestType",
                schema: "ledger_finality",
                table: "spendability_tests",
                column: "TestType");

            migrationBuilder.CreateIndex(
                name: "IX_spendability_tests_TransactionId",
                schema: "ledger_finality",
                table: "spendability_tests",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_spendability_tests_TransactionId_TestType",
                schema: "ledger_finality",
                table: "spendability_tests",
                columns: new[] { "TransactionId", "TestType" });

            migrationBuilder.CreateIndex(
                name: "IX_state_transitions_TransactionId",
                schema: "ledger_finality",
                table: "state_transitions",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_state_transitions_TransactionId_TransitionedAt",
                schema: "ledger_finality",
                table: "state_transitions",
                columns: new[] { "TransactionId", "TransitionedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_state_transitions_TransitionedAt",
                schema: "ledger_finality",
                table: "state_transitions",
                column: "TransitionedAt");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_Corridor",
                schema: "ledger_finality",
                table: "transactions",
                column: "Corridor");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_CurrentState",
                schema: "ledger_finality",
                table: "transactions",
                column: "CurrentState");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_CurrentState_IsInViolation",
                schema: "ledger_finality",
                table: "transactions",
                columns: new[] { "CurrentState", "IsInViolation" });

            migrationBuilder.CreateIndex(
                name: "IX_transactions_Imad",
                schema: "ledger_finality",
                table: "transactions",
                column: "Imad");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_IsFrozen",
                schema: "ledger_finality",
                table: "transactions",
                column: "IsFrozen");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_IsInViolation",
                schema: "ledger_finality",
                table: "transactions",
                column: "IsInViolation");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_KoreId",
                schema: "ledger_finality",
                table: "transactions",
                column: "KoreId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_transactions_Omad",
                schema: "ledger_finality",
                table: "transactions",
                column: "Omad");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_ReceiverBankCode",
                schema: "ledger_finality",
                table: "transactions",
                column: "ReceiverBankCode");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_ReceiverBankCode_CurrentState",
                schema: "ledger_finality",
                table: "transactions",
                columns: new[] { "ReceiverBankCode", "CurrentState" });

            migrationBuilder.CreateIndex(
                name: "IX_transactions_SenderBankCode",
                schema: "ledger_finality",
                table: "transactions",
                column: "SenderBankCode");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_SettledAt",
                schema: "ledger_finality",
                table: "transactions",
                column: "SettledAt");

            migrationBuilder.CreateIndex(
                name: "IX_transactions_Uetr",
                schema: "ledger_finality",
                table: "transactions",
                column: "Uetr");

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
                name: "IX_violation_events_RegulatorBundleId",
                schema: "ledger_finality",
                table: "violation_events",
                column: "RegulatorBundleId");

            migrationBuilder.CreateIndex(
                name: "IX_violation_events_ResponsibleBankCode",
                schema: "ledger_finality",
                table: "violation_events",
                column: "ResponsibleBankCode");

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
                name: "IX_violation_events_ViolationType_IsResolved",
                schema: "ledger_finality",
                table: "violation_events",
                columns: new[] { "ViolationType", "IsResolved" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "auto_action_logs",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "hard_sla_clock_entries",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "narrative_locks",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "pattern_exposure_reports",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "pattern_trackers",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "posting_attestations",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "replay_settlement_records",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "spendability_tests",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "state_transitions",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "violation_events",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "regulator_bundles",
                schema: "ledger_finality");

            migrationBuilder.DropTable(
                name: "transactions",
                schema: "ledger_finality");
        }
    }
}
