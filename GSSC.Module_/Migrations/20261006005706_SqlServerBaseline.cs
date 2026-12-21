using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace GSSC.Module.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "gssc");

            migrationBuilder.CreateTable(
                name: "ReportSubscriptions",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SubscriptionId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    SubscriberId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ReportType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Frequency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DeliveryChannel = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DeliveryTarget = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ReportSubscriptions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "StabilityReports",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ReportId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ReportType = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Period = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PayloadJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    GeneratedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_StabilityReports", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SystemicDecisions",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    DecisionId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    DecisionType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ControlLoop = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    TriggerSignalIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Condition = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RecommendedActions = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Reasoning = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CurrentMode = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SriAtDecision = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    PolicyApproved = table.Column<bool>(type: "bit", nullable: false),
                    SovereignValidated = table.Column<bool>(type: "bit", nullable: false),
                    RollbackFeasible = table.Column<bool>(type: "bit", nullable: false),
                    Status = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Signature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IsSimulation = table.Column<bool>(type: "bit", nullable: false),
                    ExecutedAt = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicDecisions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SystemicDirectives",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    DirectiveId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    DecisionId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TargetSubsystem = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    DirectiveType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PayloadJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IdempotencyKey = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Status = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ResponseJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsReversible = table.Column<bool>(type: "bit", nullable: false),
                    RollbackPayloadJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Signature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IssuedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AcknowledgedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    IsSimulation = table.Column<bool>(type: "bit", nullable: false),
                    RolledBackAt = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicDirectives", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SystemicEvidencePackets",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    PacketId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    PacketType = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    TriggerEvent = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ContentJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ContentHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Signature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RelatedSignalIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RelatedDecisionIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RelatedDirectiveIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RelatedIncidentIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ModeAtGeneration = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SriAtGeneration = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    GeneratedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IsSimulation = table.Column<bool>(type: "bit", nullable: false),
                    RetainUntil = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicEvidencePackets", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SystemicIncidents",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    IncidentId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Title = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Description = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Severity = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ControlLoop = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RelatedDecisionIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RelatedDirectiveIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AffectedEntities = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Status = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ResolutionNotes = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EvidencePacketId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    OpenedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IsSimulation = table.Column<bool>(type: "bit", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicIncidents", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SystemicIndices",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    IndexId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    OverallScore = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    AssetRiskScore = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    LiquidityHealthScore = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    RailReliabilityScore = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    DependencyFragilityScore = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    IdentityAnomalyScore = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    SovereignConstraintScore = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    RiskTier = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ComponentsJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Signature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsSimulation = table.Column<bool>(type: "bit", nullable: false),
                    ComputedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicIndices", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SystemicModes",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ModeId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Mode = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PreviousMode = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TriggerReason = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SriAtTransition = table.Column<double>(type: "float(10)", precision: 10, scale: 4, nullable: false),
                    AuthorizedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Signature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EvidencePacketId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    NotificationsJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsSimulation = table.Column<bool>(type: "bit", nullable: false),
                    TransitionedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicModes", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SystemicSignals",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SignalId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Source = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    SignalType = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Category = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Value = table.Column<double>(type: "float", nullable: false),
                    Unit = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Severity = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AssetId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EntityId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RailId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Jurisdiction = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PayloadJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PayloadHash = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Signature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Timestamp = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IngestedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    Deduplicated = table.Column<bool>(type: "bit", nullable: false),
                    IsSimulation = table.Column<bool>(type: "bit", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicSignals", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_ReportSubscriptions_IsActive",
                schema: "gssc",
                table: "ReportSubscriptions",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_ReportSubscriptions_SubscriberId",
                schema: "gssc",
                table: "ReportSubscriptions",
                column: "SubscriberId");

            migrationBuilder.CreateIndex(
                name: "IX_ReportSubscriptions_SubscriptionId",
                schema: "gssc",
                table: "ReportSubscriptions",
                column: "SubscriptionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_StabilityReports_GeneratedAt",
                schema: "gssc",
                table: "StabilityReports",
                column: "GeneratedAt");

            migrationBuilder.CreateIndex(
                name: "IX_StabilityReports_ReportId",
                schema: "gssc",
                table: "StabilityReports",
                column: "ReportId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_StabilityReports_ReportType",
                schema: "gssc",
                table: "StabilityReports",
                column: "ReportType");

            migrationBuilder.CreateIndex(
                name: "IX_decision_simulation",
                schema: "gssc",
                table: "SystemicDecisions",
                column: "IsSimulation");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicDecisions_ControlLoop",
                schema: "gssc",
                table: "SystemicDecisions",
                column: "ControlLoop");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicDecisions_DecisionId",
                schema: "gssc",
                table: "SystemicDecisions",
                column: "DecisionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SystemicDecisions_Status",
                schema: "gssc",
                table: "SystemicDecisions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_directive_simulation",
                schema: "gssc",
                table: "SystemicDirectives",
                column: "IsSimulation");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicDirectives_DirectiveId",
                schema: "gssc",
                table: "SystemicDirectives",
                column: "DirectiveId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SystemicDirectives_IdempotencyKey",
                schema: "gssc",
                table: "SystemicDirectives",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SystemicDirectives_Status",
                schema: "gssc",
                table: "SystemicDirectives",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicDirectives_TargetSubsystem",
                schema: "gssc",
                table: "SystemicDirectives",
                column: "TargetSubsystem");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_simulation",
                schema: "gssc",
                table: "SystemicEvidencePackets",
                column: "IsSimulation");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicEvidencePackets_GeneratedAt",
                schema: "gssc",
                table: "SystemicEvidencePackets",
                column: "GeneratedAt");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicEvidencePackets_PacketId",
                schema: "gssc",
                table: "SystemicEvidencePackets",
                column: "PacketId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SystemicEvidencePackets_PacketType",
                schema: "gssc",
                table: "SystemicEvidencePackets",
                column: "PacketType");

            migrationBuilder.CreateIndex(
                name: "IX_incident_simulation",
                schema: "gssc",
                table: "SystemicIncidents",
                column: "IsSimulation");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicIncidents_IncidentId",
                schema: "gssc",
                table: "SystemicIncidents",
                column: "IncidentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SystemicIncidents_Severity",
                schema: "gssc",
                table: "SystemicIncidents",
                column: "Severity");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicIncidents_Status",
                schema: "gssc",
                table: "SystemicIncidents",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_index_simulation",
                schema: "gssc",
                table: "SystemicIndices",
                column: "IsSimulation");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicIndices_ComputedAt",
                schema: "gssc",
                table: "SystemicIndices",
                column: "ComputedAt");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicIndices_IndexId",
                schema: "gssc",
                table: "SystemicIndices",
                column: "IndexId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mode_simulation",
                schema: "gssc",
                table: "SystemicModes",
                column: "IsSimulation");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicModes_ModeId",
                schema: "gssc",
                table: "SystemicModes",
                column: "ModeId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SystemicModes_TransitionedAt",
                schema: "gssc",
                table: "SystemicModes",
                column: "TransitionedAt");

            migrationBuilder.CreateIndex(
                name: "IX_signal_dedup",
                schema: "gssc",
                table: "SystemicSignals",
                columns: new[] { "Source", "SignalType", "PayloadHash" });

            migrationBuilder.CreateIndex(
                name: "IX_signal_simulation",
                schema: "gssc",
                table: "SystemicSignals",
                column: "IsSimulation");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicSignals_Category",
                schema: "gssc",
                table: "SystemicSignals",
                column: "Category");

            migrationBuilder.CreateIndex(
                name: "IX_SystemicSignals_SignalId",
                schema: "gssc",
                table: "SystemicSignals",
                column: "SignalId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SystemicSignals_Timestamp",
                schema: "gssc",
                table: "SystemicSignals",
                column: "Timestamp");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "ReportSubscriptions",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "StabilityReports",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "SystemicDecisions",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "SystemicDirectives",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "SystemicEvidencePackets",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "SystemicIncidents",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "SystemicIndices",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "SystemicModes",
                schema: "gssc");

            migrationBuilder.DropTable(
                name: "SystemicSignals",
                schema: "gssc");
        }
    }
}
