using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace GSSC.Module.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "gssc");

            migrationBuilder.CreateTable(
                name: "SystemicDecisions",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DecisionId = table.Column<string>(type: "text", nullable: false),
                    DecisionType = table.Column<string>(type: "text", nullable: false),
                    ControlLoop = table.Column<string>(type: "text", nullable: false),
                    TriggerSignalIds = table.Column<string>(type: "text", nullable: false),
                    Condition = table.Column<string>(type: "text", nullable: false),
                    RecommendedActions = table.Column<string>(type: "text", nullable: false),
                    Reasoning = table.Column<string>(type: "text", nullable: false),
                    CurrentMode = table.Column<string>(type: "text", nullable: false),
                    SriAtDecision = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    PolicyApproved = table.Column<bool>(type: "boolean", nullable: false),
                    SovereignValidated = table.Column<bool>(type: "boolean", nullable: false),
                    RollbackFeasible = table.Column<bool>(type: "boolean", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    Signature = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsSimulation = table.Column<bool>(type: "boolean", nullable: false),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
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
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    DirectiveId = table.Column<string>(type: "text", nullable: false),
                    DecisionId = table.Column<string>(type: "text", nullable: false),
                    TargetSubsystem = table.Column<string>(type: "text", nullable: false),
                    DirectiveType = table.Column<string>(type: "text", nullable: false),
                    PayloadJson = table.Column<string>(type: "text", nullable: false),
                    IdempotencyKey = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    ResponseJson = table.Column<string>(type: "text", nullable: false),
                    IsReversible = table.Column<bool>(type: "boolean", nullable: false),
                    RollbackPayloadJson = table.Column<string>(type: "text", nullable: false),
                    Signature = table.Column<string>(type: "text", nullable: false),
                    IssuedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AcknowledgedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsSimulation = table.Column<bool>(type: "boolean", nullable: false),
                    RolledBackAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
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
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    PacketId = table.Column<string>(type: "text", nullable: false),
                    PacketType = table.Column<string>(type: "text", nullable: false),
                    TriggerEvent = table.Column<string>(type: "text", nullable: false),
                    ContentJson = table.Column<string>(type: "text", nullable: false),
                    ContentHash = table.Column<string>(type: "text", nullable: false),
                    Signature = table.Column<string>(type: "text", nullable: false),
                    RelatedSignalIds = table.Column<string>(type: "text", nullable: false),
                    RelatedDecisionIds = table.Column<string>(type: "text", nullable: false),
                    RelatedDirectiveIds = table.Column<string>(type: "text", nullable: false),
                    RelatedIncidentIds = table.Column<string>(type: "text", nullable: false),
                    ModeAtGeneration = table.Column<string>(type: "text", nullable: false),
                    SriAtGeneration = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsSimulation = table.Column<bool>(type: "boolean", nullable: false),
                    RetainUntil = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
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
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    IncidentId = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Severity = table.Column<string>(type: "text", nullable: false),
                    ControlLoop = table.Column<string>(type: "text", nullable: false),
                    RelatedDecisionIds = table.Column<string>(type: "text", nullable: false),
                    RelatedDirectiveIds = table.Column<string>(type: "text", nullable: false),
                    AffectedEntities = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    ResolutionNotes = table.Column<string>(type: "text", nullable: false),
                    EvidencePacketId = table.Column<string>(type: "text", nullable: false),
                    OpenedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsSimulation = table.Column<bool>(type: "boolean", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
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
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    IndexId = table.Column<string>(type: "text", nullable: false),
                    OverallScore = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    AssetRiskScore = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    LiquidityHealthScore = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    RailReliabilityScore = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    DependencyFragilityScore = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    IdentityAnomalyScore = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    SovereignConstraintScore = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    RiskTier = table.Column<string>(type: "text", nullable: false),
                    ComponentsJson = table.Column<string>(type: "text", nullable: false),
                    Signature = table.Column<string>(type: "text", nullable: false),
                    IsSimulation = table.Column<bool>(type: "boolean", nullable: false),
                    ComputedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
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
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ModeId = table.Column<string>(type: "text", nullable: false),
                    Mode = table.Column<string>(type: "text", nullable: false),
                    PreviousMode = table.Column<string>(type: "text", nullable: false),
                    TriggerReason = table.Column<string>(type: "text", nullable: false),
                    SriAtTransition = table.Column<double>(type: "double precision", precision: 10, scale: 4, nullable: false),
                    AuthorizedBy = table.Column<string>(type: "text", nullable: false),
                    Signature = table.Column<string>(type: "text", nullable: false),
                    EvidencePacketId = table.Column<string>(type: "text", nullable: false),
                    NotificationsJson = table.Column<string>(type: "text", nullable: false),
                    IsSimulation = table.Column<bool>(type: "boolean", nullable: false),
                    TransitionedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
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
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    SignalId = table.Column<string>(type: "text", nullable: false),
                    Source = table.Column<string>(type: "text", nullable: false),
                    SignalType = table.Column<string>(type: "text", nullable: false),
                    Category = table.Column<string>(type: "text", nullable: false),
                    Value = table.Column<double>(type: "double precision", nullable: false),
                    Unit = table.Column<string>(type: "text", nullable: false),
                    Severity = table.Column<string>(type: "text", nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    EntityId = table.Column<string>(type: "text", nullable: false),
                    RailId = table.Column<string>(type: "text", nullable: false),
                    Jurisdiction = table.Column<string>(type: "text", nullable: false),
                    PayloadJson = table.Column<string>(type: "text", nullable: false),
                    PayloadHash = table.Column<string>(type: "text", nullable: false),
                    Signature = table.Column<string>(type: "text", nullable: false),
                    Timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IngestedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Deduplicated = table.Column<bool>(type: "boolean", nullable: false),
                    IsSimulation = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SystemicSignals", x => x.Id);
                });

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
