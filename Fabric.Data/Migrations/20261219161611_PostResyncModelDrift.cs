using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <inheritdoc />
    public partial class PostResyncModelDrift : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_AgeingBucket_LiquidityFacilities_FacilityAgeingLiquidityFacilityId",
                schema: "ledger",
                table: "AgeingBucket");

            migrationBuilder.AlterColumn<string>(
                name: "gl_account",
                schema: "fabric",
                table: "settlement_transactions",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "nvarchar(50)",
                oldMaxLength: 50,
                oldNullable: true);

            migrationBuilder.AddColumn<string>(
                name: "beneficiary_bic",
                schema: "fabric",
                table: "settlement_transactions",
                type: "nvarchar(11)",
                maxLength: 11,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "sender_bic",
                schema: "fabric",
                table: "settlement_transactions",
                type: "nvarchar(11)",
                maxLength: 11,
                nullable: true);

            migrationBuilder.CreateTable(
                name: "card_program_evidence",
                schema: "teams",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    program_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    gate_kind = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    requirement_code = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    outcome = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    evidence_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    evidence_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    detail = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    document_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    recorded_by = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    recorded_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    verified_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    superseded_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_program_evidence", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "card_program_gate",
                schema: "teams",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    gate_kind = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    program_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    readiness_status = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    readiness_report_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    readiness_report_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    evaluated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    attempt_number = table.Column<int>(type: "int", nullable: false),
                    approval_request_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    approval_reference = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true),
                    bound_configuration_id = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    bound_configuration_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    bound_scope_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    approved_change_scope_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    bound_readiness_report_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    approval_state = table.Column<string>(type: "nvarchar(24)", maxLength: 24, nullable: false),
                    approval_state_reason = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: true),
                    approval_requested_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    approval_expires_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    execution_state = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    production_status = table.Column<string>(type: "nvarchar(24)", maxLength: 24, nullable: false),
                    execution_started_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    execution_completed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    execution_receipt_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    execution_idempotency_key = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    execution_approval_reference = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true),
                    execution_configuration_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    last_correlation_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    version = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_program_gate", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "gl_account_mappings",
                schema: "fabric",
                columns: table => new
                {
                    id = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    payment_reference = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    bank_code = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    currency = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    account_code = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    account_name = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    mapping_type = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    priority = table.Column<int>(type: "int", nullable: false),
                    is_active = table.Column<bool>(type: "bit", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_gl_account_mappings", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_card_program_evidence_current",
                schema: "teams",
                table: "card_program_evidence",
                columns: new[] { "program_id", "gate_kind", "requirement_code", "superseded_at" });

            migrationBuilder.CreateIndex(
                name: "IX_card_program_gate_approval_reference",
                schema: "teams",
                table: "card_program_gate",
                column: "approval_reference");

            migrationBuilder.CreateIndex(
                name: "UX_card_program_gate_kind_program",
                schema: "teams",
                table: "card_program_gate",
                columns: new[] { "gate_kind", "program_id" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_gl_account_mappings_bank_code_currency_is_active",
                schema: "fabric",
                table: "gl_account_mappings",
                columns: new[] { "bank_code", "currency", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_gl_account_mappings_mapping_type_currency_is_active",
                schema: "fabric",
                table: "gl_account_mappings",
                columns: new[] { "mapping_type", "currency", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_gl_account_mappings_payment_reference_currency_is_active",
                schema: "fabric",
                table: "gl_account_mappings",
                columns: new[] { "payment_reference", "currency", "is_active" });

            migrationBuilder.AddForeignKey(
                name: "FK_AgeingBucket_LiquidityFacilities_FacilityAgeingLiquidityFacilityId",
                schema: "ledger",
                table: "AgeingBucket",
                column: "FacilityAgeingLiquidityFacilityId",
                principalSchema: "ledger",
                principalTable: "LiquidityFacilities",
                principalColumn: "Id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_AgeingBucket_LiquidityFacilities_FacilityAgeingLiquidityFacilityId",
                schema: "ledger",
                table: "AgeingBucket");

            migrationBuilder.DropTable(
                name: "card_program_evidence",
                schema: "teams");

            migrationBuilder.DropTable(
                name: "card_program_gate",
                schema: "teams");

            migrationBuilder.DropTable(
                name: "gl_account_mappings",
                schema: "fabric");

            migrationBuilder.DropColumn(
                name: "beneficiary_bic",
                schema: "fabric",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "sender_bic",
                schema: "fabric",
                table: "settlement_transactions");

            migrationBuilder.AlterColumn<string>(
                name: "gl_account",
                schema: "fabric",
                table: "settlement_transactions",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "nvarchar(100)",
                oldMaxLength: 100,
                oldNullable: true);

            migrationBuilder.AddForeignKey(
                name: "FK_AgeingBucket_LiquidityFacilities_FacilityAgeingLiquidityFacilityId",
                schema: "ledger",
                table: "AgeingBucket",
                column: "FacilityAgeingLiquidityFacilityId",
                principalSchema: "ledger",
                principalTable: "LiquidityFacilities",
                principalColumn: "Id",
                onDelete: ReferentialAction.Cascade);
        }
    }
}
