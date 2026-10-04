using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Correspondent.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "AlieRouteResults",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    RequestId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SelectedCorridorId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    CorridorScore = table.Column<double>(type: "float", nullable: true),
                    CorridorLatencyMs = table.Column<double>(type: "float", nullable: true),
                    Routed = table.Column<bool>(type: "bit", nullable: false),
                    DenialReason = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ResolvedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AlieRouteResults", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ConnectorCertifications",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ConnectorId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    EvidenceScore = table.Column<int>(type: "int", nullable: false),
                    ReasonCodesScore = table.Column<int>(type: "int", nullable: false),
                    ReversalScore = table.Column<int>(type: "int", nullable: false),
                    IsoScore = table.Column<int>(type: "int", nullable: false),
                    AuditExportScore = table.Column<int>(type: "int", nullable: false),
                    TotalScore = table.Column<int>(type: "int", nullable: false),
                    Status = table.Column<int>(type: "int", nullable: false),
                    EvaluatedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ConnectorCertifications", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ConnectorExecutionStates",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ConnectorId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ExecutionEnabled = table.Column<bool>(type: "bit", nullable: false),
                    CurrentVisibility = table.Column<int>(type: "int", nullable: false),
                    CorridorScore = table.Column<double>(type: "float", nullable: false),
                    ConnectorScore = table.Column<double>(type: "float", nullable: false),
                    RollingSla = table.Column<double>(type: "float", nullable: false),
                    AmlPassing = table.Column<bool>(type: "bit", nullable: false),
                    SanctionsPassing = table.Column<bool>(type: "bit", nullable: false),
                    RegulatoryLock = table.Column<bool>(type: "bit", nullable: false),
                    DenialReason = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    UpdatedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ConnectorExecutionStates", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "Corridors",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Name = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SourceCountry = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    DestinationCountry = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    SourceCurrency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DestinationCurrency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    CreatedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Corridors", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CorridorScoreResults",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    CorridorId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SlaComponent = table.Column<double>(type: "float", nullable: false),
                    RejectionComponent = table.Column<double>(type: "float", nullable: false),
                    LatencyComponent = table.Column<double>(type: "float", nullable: false),
                    RegulatoryComponent = table.Column<double>(type: "float", nullable: false),
                    TotalScore = table.Column<double>(type: "float", nullable: false),
                    LatencyMs = table.Column<double>(type: "float", nullable: false),
                    ScoredUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CorridorScoreResults", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CorridorTelemetries",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    CorridorId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SlaPerformance = table.Column<double>(type: "float", nullable: false),
                    RejectionRate = table.Column<double>(type: "float", nullable: false),
                    LatencyMs = table.Column<double>(type: "float", nullable: false),
                    RegulatoryVolatility = table.Column<double>(type: "float", nullable: false),
                    RecordedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CorridorTelemetries", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CorridorTelemetryRollups",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    CorridorId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    AvgSlaPerformance = table.Column<double>(type: "float", nullable: false),
                    AvgRejectionRate = table.Column<double>(type: "float", nullable: false),
                    AvgLatencyMs = table.Column<double>(type: "float", nullable: false),
                    AvgRegulatoryVolatility = table.Column<double>(type: "float", nullable: false),
                    SampleCount = table.Column<int>(type: "int", nullable: false),
                    RollingWindowHours = table.Column<int>(type: "int", nullable: false),
                    WindowStart = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    WindowEnd = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    RolledUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CorridorTelemetryRollups", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "DeltaLedgers",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    GliId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    InternalBalanceEstimate = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ClosingBalance = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    Delta = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    Breached = table.Column<bool>(type: "bit", nullable: false),
                    BreachThreshold = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    CalculatedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_DeltaLedgers", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "EvidencePacks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    RequestId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    GliId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    FilePath = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TransactionCount = table.Column<int>(type: "int", nullable: false),
                    DeltaCount = table.Column<int>(type: "int", nullable: false),
                    StatementCount = table.Column<int>(type: "int", nullable: false),
                    GeneratedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EvidencePacks", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ExecutionDecisions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ExecutionRequestId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Approved = table.Column<bool>(type: "bit", nullable: false),
                    Reason = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CorridorScore = table.Column<double>(type: "float", nullable: false),
                    ConnectorScore = table.Column<double>(type: "float", nullable: false),
                    RollingSla = table.Column<double>(type: "float", nullable: false),
                    VisibilityState = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DecidedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ExecutionDecisions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "MirrorStatements",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    GliId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Format = table.Column<int>(type: "int", nullable: false),
                    AccountIdentifier = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    OpeningBalance = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ClosingBalance = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RawPayload = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    StatementDate = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    IngestedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_MirrorStatements", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CanonicalTransactions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    MirrorStatementId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ValueDate = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Direction = table.Column<int>(type: "int", nullable: false),
                    Reference = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Narrative = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CanonicalTransactions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_CanonicalTransactions_MirrorStatements_MirrorStatementId",
                        column: x => x.MirrorStatementId,
                        principalTable: "MirrorStatements",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_AlieRouteResults_RequestId",
                table: "AlieRouteResults",
                column: "RequestId");

            migrationBuilder.CreateIndex(
                name: "IX_CanonicalTransactions_MirrorStatementId",
                table: "CanonicalTransactions",
                column: "MirrorStatementId");

            migrationBuilder.CreateIndex(
                name: "IX_ConnectorCertifications_ConnectorId",
                table: "ConnectorCertifications",
                column: "ConnectorId");

            migrationBuilder.CreateIndex(
                name: "IX_ConnectorExecutionStates_ConnectorId",
                table: "ConnectorExecutionStates",
                column: "ConnectorId");

            migrationBuilder.CreateIndex(
                name: "IX_Corridors_SourceCountry_DestinationCountry",
                table: "Corridors",
                columns: new[] { "SourceCountry", "DestinationCountry" });

            migrationBuilder.CreateIndex(
                name: "IX_CorridorScoreResults_CorridorId",
                table: "CorridorScoreResults",
                column: "CorridorId");

            migrationBuilder.CreateIndex(
                name: "IX_CorridorTelemetries_CorridorId_RecordedUtc",
                table: "CorridorTelemetries",
                columns: new[] { "CorridorId", "RecordedUtc" });

            migrationBuilder.CreateIndex(
                name: "IX_CorridorTelemetryRollups_CorridorId",
                table: "CorridorTelemetryRollups",
                column: "CorridorId");

            migrationBuilder.CreateIndex(
                name: "IX_DeltaLedgers_GliId",
                table: "DeltaLedgers",
                column: "GliId");

            migrationBuilder.CreateIndex(
                name: "IX_EvidencePacks_RequestId",
                table: "EvidencePacks",
                column: "RequestId");

            migrationBuilder.CreateIndex(
                name: "IX_ExecutionDecisions_ExecutionRequestId",
                table: "ExecutionDecisions",
                column: "ExecutionRequestId");

            migrationBuilder.CreateIndex(
                name: "IX_MirrorStatements_GliId",
                table: "MirrorStatements",
                column: "GliId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "AlieRouteResults");

            migrationBuilder.DropTable(
                name: "CanonicalTransactions");

            migrationBuilder.DropTable(
                name: "ConnectorCertifications");

            migrationBuilder.DropTable(
                name: "ConnectorExecutionStates");

            migrationBuilder.DropTable(
                name: "Corridors");

            migrationBuilder.DropTable(
                name: "CorridorScoreResults");

            migrationBuilder.DropTable(
                name: "CorridorTelemetries");

            migrationBuilder.DropTable(
                name: "CorridorTelemetryRollups");

            migrationBuilder.DropTable(
                name: "DeltaLedgers");

            migrationBuilder.DropTable(
                name: "EvidencePacks");

            migrationBuilder.DropTable(
                name: "ExecutionDecisions");

            migrationBuilder.DropTable(
                name: "MirrorStatements");
        }
    }
}
