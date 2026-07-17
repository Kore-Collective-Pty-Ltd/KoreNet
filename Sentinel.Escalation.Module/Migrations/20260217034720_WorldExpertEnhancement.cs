using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Sentinel.Escalation.Module.Migrations
{
    /// <inheritdoc />
    public partial class WorldExpertEnhancement : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "SentinelCases",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CorrelationId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    Bank = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    SwiftBic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    Channel = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    ValueDate = table.Column<DateOnly>(type: "date", nullable: false),
                    PostedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    LedgerHashSha256 = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PostingReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    AckStatus = table.Column<string>(type: "text", nullable: false),
                    AckTypesSeenJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CurrentTier = table.Column<int>(type: "integer", nullable: false),
                    CurrentState = table.Column<string>(type: "text", nullable: false),
                    RiskFlagsJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    LastResponseClassification = table.Column<string>(type: "text", nullable: true),
                    Materiality = table.Column<string>(type: "text", nullable: false),
                    TierEnteredAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    SlaDeadlineAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    SlaProfile = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    NextAction = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Owner = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    EvidencePackUrisJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AuditHashManifestUri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CreatedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    UpdatedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    ClosedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    ClosureReason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    IsTerminal = table.Column<bool>(type: "boolean", nullable: false),
                    LastEvidenceJson = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SentinelCases", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SentinelEscalationEvents",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EventId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CaseId = table.Column<Guid>(type: "uuid", nullable: false),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CorrelationId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    RequestId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TimestampUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    Tier = table.Column<int>(type: "integer", nullable: true),
                    PreviousState = table.Column<string>(type: "text", nullable: true),
                    NewState = table.Column<string>(type: "text", nullable: true),
                    Action = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Outcome = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    ActorType = table.Column<string>(type: "text", nullable: false),
                    ActorEmail = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    HumanGateRequired = table.Column<bool>(type: "boolean", nullable: false),
                    HumanGateAcknowledged = table.Column<bool>(type: "boolean", nullable: false),
                    HumanGateAcknowledger = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    ArtifactUri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    ArtifactHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    HashManifestUri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    EvidenceJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RequestPayloadJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    IsDryRun = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SentinelEscalationEvents", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SentinelEscalationEvents_SentinelCases_CaseId",
                        column: x => x.CaseId,
                        principalTable: "SentinelCases",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "SentinelTimers",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CaseId = table.Column<Guid>(type: "uuid", nullable: false),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TimerType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Tier = table.Column<int>(type: "integer", nullable: false),
                    DueAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    CreatedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    IsProcessed = table.Column<bool>(type: "boolean", nullable: false),
                    ProcessedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    IsCancelled = table.Column<bool>(type: "boolean", nullable: false),
                    CancelledAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    CancellationReason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SentinelTimers", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SentinelTimers_SentinelCases_CaseId",
                        column: x => x.CaseId,
                        principalTable: "SentinelCases",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_Bank",
                table: "SentinelCases",
                column: "Bank");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_Bank_State_Tier",
                table: "SentinelCases",
                columns: new[] { "Bank", "CurrentState", "CurrentTier" });

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_CorrelationId",
                table: "SentinelCases",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_Currency",
                table: "SentinelCases",
                column: "Currency");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_IsTerminal",
                table: "SentinelCases",
                column: "IsTerminal");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_KoreId",
                table: "SentinelCases",
                column: "KoreId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_Materiality",
                table: "SentinelCases",
                column: "Materiality");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_SlaDeadlineAtUtc",
                table: "SentinelCases",
                column: "SlaDeadlineAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_State",
                table: "SentinelCases",
                column: "CurrentState");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_State_Tier_SlaDeadline",
                table: "SentinelCases",
                columns: new[] { "CurrentState", "CurrentTier", "SlaDeadlineAtUtc" });

            migrationBuilder.CreateIndex(
                name: "IX_SentinelCases_Tier",
                table: "SentinelCases",
                column: "CurrentTier");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelEscalationEvents_CaseId",
                table: "SentinelEscalationEvents",
                column: "CaseId");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelEscalationEvents_CorrelationId",
                table: "SentinelEscalationEvents",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelEscalationEvents_EventId",
                table: "SentinelEscalationEvents",
                column: "EventId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SentinelEscalationEvents_KoreId",
                table: "SentinelEscalationEvents",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelEscalationEvents_RequestId",
                table: "SentinelEscalationEvents",
                column: "RequestId");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelEscalationEvents_TimestampUtc",
                table: "SentinelEscalationEvents",
                column: "TimestampUtc");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelTimers_CaseId",
                table: "SentinelTimers",
                column: "CaseId");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelTimers_DueAtUtc",
                table: "SentinelTimers",
                column: "DueAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelTimers_KoreId",
                table: "SentinelTimers",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelTimers_Pending",
                table: "SentinelTimers",
                columns: new[] { "IsProcessed", "IsCancelled", "DueAtUtc" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "SentinelEscalationEvents");

            migrationBuilder.DropTable(
                name: "SentinelTimers");

            migrationBuilder.DropTable(
                name: "SentinelCases");
        }
    }
}
