using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace MLG.AnomalyHunt.Module.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "mlg_accounts",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    AccountId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    EntityName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    AccountToken = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AccountType = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    Status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    SwiftCode = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    RoutingNumber = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    IBAN = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    AccountHolderName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    AttorneyName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    IsIOLTA = table.Column<bool>(type: "boolean", nullable: false),
                    IsTrustAccount = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    MetadataJson = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_accounts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "mlg_correlations",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    CorrelationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SourceTransactionId = table.Column<long>(type: "bigint", nullable: false),
                    TargetTransactionId = table.Column<long>(type: "bigint", nullable: false),
                    CorrelationType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    ConfidenceScore = table.Column<decimal>(type: "numeric(5,4)", precision: 5, scale: 4, nullable: false),
                    MatchExplanation = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    MatchDetailsJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_correlations", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "mlg_detection_runs",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    RunId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    DetectorType = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    BankCodeFilter = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    WindowStart = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    WindowEnd = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    TransactionsAnalyzed = table.Column<int>(type: "integer", nullable: false),
                    CasesDetected = table.Column<int>(type: "integer", nullable: false),
                    TotalCasesDetected = table.Column<int>(type: "integer", nullable: false),
                    IOLTALimboCases = table.Column<int>(type: "integer", nullable: false),
                    SilentCreditRejectCases = table.Column<int>(type: "integer", nullable: false),
                    Severity5Count = table.Column<int>(type: "integer", nullable: false),
                    Severity4Count = table.Column<int>(type: "integer", nullable: false),
                    Severity3Count = table.Column<int>(type: "integer", nullable: false),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    RunConfigJson = table.Column<string>(type: "jsonb", nullable: true),
                    RunSummaryJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_detection_runs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "mlg_ingestion_jobs",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    JobId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    BankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    SourceType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    SourcePath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    Status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    RecordsProcessed = table.Column<int>(type: "integer", nullable: false),
                    RecordsFailed = table.Column<int>(type: "integer", nullable: false),
                    RecordsSkipped = table.Column<int>(type: "integer", nullable: false),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    JobMetadataJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_ingestion_jobs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "mlg_transactions",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    TransactionId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    BankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    AccountId = table.Column<long>(type: "bigint", nullable: false),
                    Direction = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    ValueDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    BookingDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Narrative = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CounterpartyName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    CounterpartyAccount = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CounterpartySwift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    ReferenceIdsJson = table.Column<string>(type: "jsonb", nullable: true),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    IMAD = table.Column<string>(type: "character varying(22)", maxLength: 22, nullable: true),
                    OMAD = table.Column<string>(type: "character varying(22)", maxLength: 22, nullable: true),
                    ACHTraceNumber = table.Column<string>(type: "character varying(15)", maxLength: 15, nullable: true),
                    SEPAEndToEndId = table.Column<string>(type: "character varying(35)", maxLength: 35, nullable: true),
                    InternalTxnId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    MT103Reference = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    PACS008MsgId = table.Column<string>(type: "character varying(35)", maxLength: 35, nullable: true),
                    TransactionStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    IsSettlementRelated = table.Column<bool>(type: "boolean", nullable: false),
                    IsTenderRelated = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    MetadataJson = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_transactions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_transactions_mlg_accounts_AccountId",
                        column: x => x.AccountId,
                        principalTable: "mlg_accounts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "mlg_cases",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    CaseId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    BankCode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AccountToken = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    ScenarioType = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Severity = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    TransactionId = table.Column<long>(type: "bigint", nullable: true),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    IMAD = table.Column<string>(type: "character varying(22)", maxLength: 22, nullable: true),
                    OMAD = table.Column<string>(type: "character varying(22)", maxLength: 22, nullable: true),
                    ACHTraceNumber = table.Column<string>(type: "character varying(15)", maxLength: 15, nullable: true),
                    MT103Reference = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    ExplanationSummary = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    KeyIdentifiersJson = table.Column<string>(type: "jsonb", nullable: true),
                    MatchedConditionsJson = table.Column<string>(type: "jsonb", nullable: true),
                    UnmatchedConditionsJson = table.Column<string>(type: "jsonb", nullable: true),
                    TimelineJson = table.Column<string>(type: "jsonb", nullable: true),
                    CustodyEvidenceJson = table.Column<string>(type: "jsonb", nullable: true),
                    RejectionEvidenceJson = table.Column<string>(type: "jsonb", nullable: true),
                    MissingNoticeEvidenceJson = table.Column<string>(type: "jsonb", nullable: true),
                    BankAskJson = table.Column<string>(type: "jsonb", nullable: true),
                    DetectedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionNotes = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CaseFolderPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CaseSummaryPdfPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    EvidenceBundlePath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    LICKManifestSignaturesJson = table.Column<string>(type: "jsonb", nullable: true),
                    UVVerificationReportJson = table.Column<string>(type: "jsonb", nullable: true),
                    OmnivisionChainId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_cases", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_cases_mlg_transactions_TransactionId",
                        column: x => x.TransactionId,
                        principalTable: "mlg_transactions",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "mlg_credits",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    CreditId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<long>(type: "bigint", nullable: false),
                    CreditTimeUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreditType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    Source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    RawPayloadHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RawPayloadLocation = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CreditAmount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    IsProvisional = table.Column<bool>(type: "boolean", nullable: false),
                    IsSuspense = table.Column<bool>(type: "boolean", nullable: false),
                    IsPosted = table.Column<bool>(type: "boolean", nullable: false),
                    IsGpiReceived = table.Column<bool>(type: "boolean", nullable: false),
                    CreditDataJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_credits", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_credits_mlg_transactions_TransactionId",
                        column: x => x.TransactionId,
                        principalTable: "mlg_transactions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "mlg_notifications",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    NotificationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<long>(type: "bigint", nullable: true),
                    AccountId = table.Column<long>(type: "bigint", nullable: true),
                    Channel = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    NotifyTimeUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    NotifyType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    EvidencePointer = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    MessageId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Subject = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    Sender = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Recipient = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    IsVerified = table.Column<bool>(type: "boolean", nullable: false),
                    NotificationDataJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_notifications", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_notifications_mlg_accounts_AccountId",
                        column: x => x.AccountId,
                        principalTable: "mlg_accounts",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_mlg_notifications_mlg_transactions_TransactionId",
                        column: x => x.TransactionId,
                        principalTable: "mlg_transactions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "mlg_rejections",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    RejectionId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<long>(type: "bigint", nullable: false),
                    RejectTimeUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RejectCode = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    RejectReason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    Source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    RawPayloadHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RawPayloadLocation = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    RejectionType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    RejectionDataJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_rejections", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_rejections_mlg_transactions_TransactionId",
                        column: x => x.TransactionId,
                        principalTable: "mlg_transactions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "mlg_status_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EventId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<long>(type: "bigint", nullable: false),
                    Source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EventType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EventTimeUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RawPayloadHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RawPayloadLocation = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    GpiStatus = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    BankInternalStatus = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    EventDataJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_status_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_status_events_mlg_transactions_TransactionId",
                        column: x => x.TransactionId,
                        principalTable: "mlg_transactions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "mlg_case_timeline_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EventId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CaseId = table.Column<long>(type: "bigint", nullable: false),
                    EventOrder = table.Column<int>(type: "integer", nullable: false),
                    EventTimeUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EventType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    SourceHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    EventDataJson = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_case_timeline_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_case_timeline_events_mlg_cases_CaseId",
                        column: x => x.CaseId,
                        principalTable: "mlg_cases",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "mlg_evidence_artifacts",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ArtifactId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CaseId = table.Column<long>(type: "bigint", nullable: false),
                    ArtifactType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    StoragePointer = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    LICKSignaturesJson = table.Column<string>(type: "jsonb", nullable: true),
                    UVVerificationsJson = table.Column<string>(type: "jsonb", nullable: true),
                    OmnivisionTraceId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    BlockchainAnchorHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    BlockchainAnchorTxId = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    MetadataJson = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mlg_evidence_artifacts", x => x.Id);
                    table.ForeignKey(
                        name: "FK_mlg_evidence_artifacts_mlg_cases_CaseId",
                        column: x => x.CaseId,
                        principalTable: "mlg_cases",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_AccountId",
                table: "mlg_accounts",
                column: "AccountId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_AccountToken",
                table: "mlg_accounts",
                column: "AccountToken");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_AccountType",
                table: "mlg_accounts",
                column: "AccountType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_BankCode",
                table: "mlg_accounts",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_BankCode_AccountType",
                table: "mlg_accounts",
                columns: new[] { "BankCode", "AccountType" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_EntityName",
                table: "mlg_accounts",
                column: "EntityName");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_IsIOLTA",
                table: "mlg_accounts",
                column: "IsIOLTA");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_IsIOLTA_IsTrustAccount",
                table: "mlg_accounts",
                columns: new[] { "IsIOLTA", "IsTrustAccount" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_accounts_IsTrustAccount",
                table: "mlg_accounts",
                column: "IsTrustAccount");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_case_timeline_events_CaseId",
                table: "mlg_case_timeline_events",
                column: "CaseId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_case_timeline_events_CaseId_EventOrder",
                table: "mlg_case_timeline_events",
                columns: new[] { "CaseId", "EventOrder" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_case_timeline_events_EventId",
                table: "mlg_case_timeline_events",
                column: "EventId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_case_timeline_events_EventOrder",
                table: "mlg_case_timeline_events",
                column: "EventOrder");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_case_timeline_events_EventTimeUtc",
                table: "mlg_case_timeline_events",
                column: "EventTimeUtc");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_case_timeline_events_EventType",
                table: "mlg_case_timeline_events",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_case_timeline_events_Source",
                table: "mlg_case_timeline_events",
                column: "Source");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_AccountToken",
                table: "mlg_cases",
                column: "AccountToken");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_ACHTraceNumber",
                table: "mlg_cases",
                column: "ACHTraceNumber");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_BankCode",
                table: "mlg_cases",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_BankCode_Severity",
                table: "mlg_cases",
                columns: new[] { "BankCode", "Severity" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_BankName",
                table: "mlg_cases",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_CaseId",
                table: "mlg_cases",
                column: "CaseId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_DetectedAt",
                table: "mlg_cases",
                column: "DetectedAt");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_MT103Reference",
                table: "mlg_cases",
                column: "MT103Reference");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_OmnivisionChainId",
                table: "mlg_cases",
                column: "OmnivisionChainId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_ScenarioType",
                table: "mlg_cases",
                column: "ScenarioType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_ScenarioType_Severity",
                table: "mlg_cases",
                columns: new[] { "ScenarioType", "Severity" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_Severity",
                table: "mlg_cases",
                column: "Severity");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_Status",
                table: "mlg_cases",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_Status_DetectedAt",
                table: "mlg_cases",
                columns: new[] { "Status", "DetectedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_TransactionId",
                table: "mlg_cases",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_cases_UETR",
                table: "mlg_cases",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_correlations_ConfidenceScore",
                table: "mlg_correlations",
                column: "ConfidenceScore");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_correlations_CorrelationId",
                table: "mlg_correlations",
                column: "CorrelationId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_correlations_CorrelationType",
                table: "mlg_correlations",
                column: "CorrelationType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_correlations_SourceTransactionId",
                table: "mlg_correlations",
                column: "SourceTransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_correlations_SourceTransactionId_TargetTransactionId",
                table: "mlg_correlations",
                columns: new[] { "SourceTransactionId", "TargetTransactionId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_correlations_TargetTransactionId",
                table: "mlg_correlations",
                column: "TargetTransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_CreditId",
                table: "mlg_credits",
                column: "CreditId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_CreditTimeUtc",
                table: "mlg_credits",
                column: "CreditTimeUtc");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_CreditType",
                table: "mlg_credits",
                column: "CreditType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_CreditType_CreditTimeUtc",
                table: "mlg_credits",
                columns: new[] { "CreditType", "CreditTimeUtc" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_IsGpiReceived",
                table: "mlg_credits",
                column: "IsGpiReceived");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_IsPosted",
                table: "mlg_credits",
                column: "IsPosted");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_IsProvisional",
                table: "mlg_credits",
                column: "IsProvisional");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_IsSuspense",
                table: "mlg_credits",
                column: "IsSuspense");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_RawPayloadHash",
                table: "mlg_credits",
                column: "RawPayloadHash");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_Source",
                table: "mlg_credits",
                column: "Source");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_TransactionId",
                table: "mlg_credits",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_credits_TransactionId_CreditTimeUtc",
                table: "mlg_credits",
                columns: new[] { "TransactionId", "CreditTimeUtc" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_detection_runs_DetectorType",
                table: "mlg_detection_runs",
                column: "DetectorType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_detection_runs_DetectorType_Status",
                table: "mlg_detection_runs",
                columns: new[] { "DetectorType", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_detection_runs_RunId",
                table: "mlg_detection_runs",
                column: "RunId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_detection_runs_StartedAt",
                table: "mlg_detection_runs",
                column: "StartedAt");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_detection_runs_Status",
                table: "mlg_detection_runs",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_evidence_artifacts_ArtifactId",
                table: "mlg_evidence_artifacts",
                column: "ArtifactId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_evidence_artifacts_ArtifactType",
                table: "mlg_evidence_artifacts",
                column: "ArtifactType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_evidence_artifacts_BlockchainAnchorHash",
                table: "mlg_evidence_artifacts",
                column: "BlockchainAnchorHash");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_evidence_artifacts_CaseId",
                table: "mlg_evidence_artifacts",
                column: "CaseId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_evidence_artifacts_CaseId_ArtifactType",
                table: "mlg_evidence_artifacts",
                columns: new[] { "CaseId", "ArtifactType" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_evidence_artifacts_Hash",
                table: "mlg_evidence_artifacts",
                column: "Hash");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_evidence_artifacts_OmnivisionTraceId",
                table: "mlg_evidence_artifacts",
                column: "OmnivisionTraceId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_ingestion_jobs_BankCode",
                table: "mlg_ingestion_jobs",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_ingestion_jobs_BankCode_Status",
                table: "mlg_ingestion_jobs",
                columns: new[] { "BankCode", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_ingestion_jobs_JobId",
                table: "mlg_ingestion_jobs",
                column: "JobId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_ingestion_jobs_SourceType",
                table: "mlg_ingestion_jobs",
                column: "SourceType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_ingestion_jobs_StartedAt",
                table: "mlg_ingestion_jobs",
                column: "StartedAt");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_ingestion_jobs_Status",
                table: "mlg_ingestion_jobs",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_AccountId",
                table: "mlg_notifications",
                column: "AccountId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_Channel",
                table: "mlg_notifications",
                column: "Channel");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_Channel_NotifyTimeUtc",
                table: "mlg_notifications",
                columns: new[] { "Channel", "NotifyTimeUtc" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_IsVerified",
                table: "mlg_notifications",
                column: "IsVerified");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_NotificationId",
                table: "mlg_notifications",
                column: "NotificationId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_NotifyTimeUtc",
                table: "mlg_notifications",
                column: "NotifyTimeUtc");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_NotifyType",
                table: "mlg_notifications",
                column: "NotifyType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_TransactionId",
                table: "mlg_notifications",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_notifications_TransactionId_NotifyType",
                table: "mlg_notifications",
                columns: new[] { "TransactionId", "NotifyType" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_RawPayloadHash",
                table: "mlg_rejections",
                column: "RawPayloadHash");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_RejectCode",
                table: "mlg_rejections",
                column: "RejectCode");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_RejectionId",
                table: "mlg_rejections",
                column: "RejectionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_RejectionType",
                table: "mlg_rejections",
                column: "RejectionType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_RejectTimeUtc",
                table: "mlg_rejections",
                column: "RejectTimeUtc");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_Source",
                table: "mlg_rejections",
                column: "Source");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_TransactionId",
                table: "mlg_rejections",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_rejections_TransactionId_RejectTimeUtc",
                table: "mlg_rejections",
                columns: new[] { "TransactionId", "RejectTimeUtc" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_EventId",
                table: "mlg_status_events",
                column: "EventId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_EventTimeUtc",
                table: "mlg_status_events",
                column: "EventTimeUtc");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_EventType",
                table: "mlg_status_events",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_RawPayloadHash",
                table: "mlg_status_events",
                column: "RawPayloadHash");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_Source",
                table: "mlg_status_events",
                column: "Source");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_Source_EventType",
                table: "mlg_status_events",
                columns: new[] { "Source", "EventType" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_TransactionId",
                table: "mlg_status_events",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_status_events_TransactionId_EventTimeUtc",
                table: "mlg_status_events",
                columns: new[] { "TransactionId", "EventTimeUtc" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_AccountId",
                table: "mlg_transactions",
                column: "AccountId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_AccountId_Direction",
                table: "mlg_transactions",
                columns: new[] { "AccountId", "Direction" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_ACHTraceNumber",
                table: "mlg_transactions",
                column: "ACHTraceNumber");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_Amount_Currency_ValueDate",
                table: "mlg_transactions",
                columns: new[] { "Amount", "Currency", "ValueDate" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_BankCode",
                table: "mlg_transactions",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_BankCode_ValueDate",
                table: "mlg_transactions",
                columns: new[] { "BankCode", "ValueDate" });

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_BookingDate",
                table: "mlg_transactions",
                column: "BookingDate");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_Direction",
                table: "mlg_transactions",
                column: "Direction");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_IMAD",
                table: "mlg_transactions",
                column: "IMAD");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_InternalTxnId",
                table: "mlg_transactions",
                column: "InternalTxnId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_IsSettlementRelated",
                table: "mlg_transactions",
                column: "IsSettlementRelated");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_IsTenderRelated",
                table: "mlg_transactions",
                column: "IsTenderRelated");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_MT103Reference",
                table: "mlg_transactions",
                column: "MT103Reference");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_OMAD",
                table: "mlg_transactions",
                column: "OMAD");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_PACS008MsgId",
                table: "mlg_transactions",
                column: "PACS008MsgId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_SEPAEndToEndId",
                table: "mlg_transactions",
                column: "SEPAEndToEndId");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_TransactionId",
                table: "mlg_transactions",
                column: "TransactionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_TransactionStatus",
                table: "mlg_transactions",
                column: "TransactionStatus");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_UETR",
                table: "mlg_transactions",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_mlg_transactions_ValueDate",
                table: "mlg_transactions",
                column: "ValueDate");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "mlg_case_timeline_events");

            migrationBuilder.DropTable(
                name: "mlg_correlations");

            migrationBuilder.DropTable(
                name: "mlg_credits");

            migrationBuilder.DropTable(
                name: "mlg_detection_runs");

            migrationBuilder.DropTable(
                name: "mlg_evidence_artifacts");

            migrationBuilder.DropTable(
                name: "mlg_ingestion_jobs");

            migrationBuilder.DropTable(
                name: "mlg_notifications");

            migrationBuilder.DropTable(
                name: "mlg_rejections");

            migrationBuilder.DropTable(
                name: "mlg_status_events");

            migrationBuilder.DropTable(
                name: "mlg_cases");

            migrationBuilder.DropTable(
                name: "mlg_transactions");

            migrationBuilder.DropTable(
                name: "mlg_accounts");
        }
    }
}
