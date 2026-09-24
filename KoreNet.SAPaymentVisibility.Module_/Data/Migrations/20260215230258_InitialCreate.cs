using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace KoreNet.SAPaymentVisibility.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "sa_visibility");

            migrationBuilder.CreateTable(
                name: "audit_records",
                schema: "sa_visibility",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityAlwaysColumn),
                    KoreId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventDataJson = table.Column<string>(type: "jsonb", nullable: false),
                    Hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    BlobUri = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_records", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "samos_reconciliations",
                schema: "sa_visibility",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityAlwaysColumn),
                    KoreId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SamosReference = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SarbDailyReportReference = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    Amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    SettlementDate = table.Column<DateOnly>(type: "date", nullable: false),
                    Matched = table.Column<bool>(type: "boolean", nullable: false),
                    AmountDiscrepancy = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    ReconciledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_samos_reconciliations", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "suspense_detections",
                schema: "sa_visibility",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityAlwaysColumn),
                    KoreId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SuspenseAccountId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    Reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    DetectedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionAction = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_suspense_detections", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "visibility_entries",
                schema: "sa_visibility",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityAlwaysColumn),
                    KoreId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    CorrelationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    State = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    PreviousState = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    Rail = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    SourceBankSwift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    SourceAccount = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    BeneficiaryBankSwift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    BeneficiaryAccount = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    BeneficiaryName = table.Column<string>(type: "character varying(140)", maxLength: 140, nullable: false),
                    ValueDate = table.Column<DateOnly>(type: "date", nullable: false),
                    ValueDateValidated = table.Column<bool>(type: "boolean", nullable: false),
                    RailReference = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    SamosReference = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    SettlementConfirmedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LedgerPostedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LedgerHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    DebitCreditBalanced = table.Column<bool>(type: "boolean", nullable: true),
                    ChannelSynced = table.Column<bool>(type: "boolean", nullable: true),
                    ComplianceHoldType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    ComplianceHoldAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ComplianceHoldReleasedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ComplianceHoldReleasedBy = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    ReturnReasonCode = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    ReturnReasonCategory = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    ReturnReasonDescription = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    SuspenseDetected = table.Column<bool>(type: "boolean", nullable: false),
                    SuspenseAccountId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ReconciledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHashChain = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_visibility_entries", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "state_transitions",
                schema: "sa_visibility",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityAlwaysColumn),
                    VisibilityEntryId = table.Column<long>(type: "bigint", nullable: false),
                    KoreId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    FromState = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    ToState = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    Trigger = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    MetadataJson = table.Column<string>(type: "jsonb", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousAuditHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    TransitionedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_state_transitions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_state_transitions_visibility_entries_VisibilityEntryId",
                        column: x => x.VisibilityEntryId,
                        principalSchema: "sa_visibility",
                        principalTable: "visibility_entries",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_audit_records_CreatedAt",
                schema: "sa_visibility",
                table: "audit_records",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_audit_records_EventType",
                schema: "sa_visibility",
                table: "audit_records",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_audit_records_Hash",
                schema: "sa_visibility",
                table: "audit_records",
                column: "Hash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_audit_records_KoreId",
                schema: "sa_visibility",
                table: "audit_records",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_samos_reconciliations_KoreId",
                schema: "sa_visibility",
                table: "samos_reconciliations",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_samos_reconciliations_Matched",
                schema: "sa_visibility",
                table: "samos_reconciliations",
                column: "Matched");

            migrationBuilder.CreateIndex(
                name: "IX_samos_reconciliations_SamosReference",
                schema: "sa_visibility",
                table: "samos_reconciliations",
                column: "SamosReference");

            migrationBuilder.CreateIndex(
                name: "IX_samos_reconciliations_SettlementDate",
                schema: "sa_visibility",
                table: "samos_reconciliations",
                column: "SettlementDate");

            migrationBuilder.CreateIndex(
                name: "IX_state_transitions_KoreId",
                schema: "sa_visibility",
                table: "state_transitions",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_state_transitions_KoreId_TransitionedAt",
                schema: "sa_visibility",
                table: "state_transitions",
                columns: new[] { "KoreId", "TransitionedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_state_transitions_TransitionedAt",
                schema: "sa_visibility",
                table: "state_transitions",
                column: "TransitionedAt");

            migrationBuilder.CreateIndex(
                name: "IX_state_transitions_VisibilityEntryId",
                schema: "sa_visibility",
                table: "state_transitions",
                column: "VisibilityEntryId");

            migrationBuilder.CreateIndex(
                name: "IX_suspense_detections_DetectedAt",
                schema: "sa_visibility",
                table: "suspense_detections",
                column: "DetectedAt");

            migrationBuilder.CreateIndex(
                name: "IX_suspense_detections_KoreId",
                schema: "sa_visibility",
                table: "suspense_detections",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_suspense_detections_ResolvedAt",
                schema: "sa_visibility",
                table: "suspense_detections",
                column: "ResolvedAt");

            migrationBuilder.CreateIndex(
                name: "IX_suspense_detections_SuspenseAccountId",
                schema: "sa_visibility",
                table: "suspense_detections",
                column: "SuspenseAccountId");

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_BeneficiaryBankSwift",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "BeneficiaryBankSwift");

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_CorrelationId",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_KoreId",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "KoreId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_Rail",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "Rail");

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_SamosReference",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "SamosReference");

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_State",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "State");

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_State_ComplianceHoldType",
                schema: "sa_visibility",
                table: "visibility_entries",
                columns: new[] { "State", "ComplianceHoldType" });

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_State_Rail",
                schema: "sa_visibility",
                table: "visibility_entries",
                columns: new[] { "State", "Rail" });

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_Uetr",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "Uetr");

            migrationBuilder.CreateIndex(
                name: "IX_visibility_entries_ValueDate",
                schema: "sa_visibility",
                table: "visibility_entries",
                column: "ValueDate");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "audit_records",
                schema: "sa_visibility");

            migrationBuilder.DropTable(
                name: "samos_reconciliations",
                schema: "sa_visibility");

            migrationBuilder.DropTable(
                name: "state_transitions",
                schema: "sa_visibility");

            migrationBuilder.DropTable(
                name: "suspense_detections",
                schema: "sa_visibility");

            migrationBuilder.DropTable(
                name: "visibility_entries",
                schema: "sa_visibility");
        }
    }
}
