using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddAuditVisibilityRepairs : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "audit_visibility_repairs",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    repair_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operation_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    target_entity_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    target_entity_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    new_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_visibility_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    new_visibility_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    repair_action = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    repair_details = table.Column<string>(type: "text", nullable: true),
                    sql_executed = table.Column<string>(type: "text", nullable: true),
                    affected_rows = table.Column<int>(type: "integer", nullable: false),
                    operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    operator_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    is_idempotent = table.Column<bool>(type: "boolean", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    was_already_repaired = table.Column<bool>(type: "boolean", nullable: false),
                    success = table.Column<bool>(type: "boolean", nullable: false),
                    error_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    kore_chain_anchor_hash = table.Column<string>(type: "character varying(66)", maxLength: 66, nullable: true),
                    kore_chain_block_number = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    ull_broadcast_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_visibility_repairs", x => x.id);
                });

            // Create indexes for efficient querying
            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_repair_job_id",
                table: "audit_visibility_repairs",
                column: "repair_job_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_target_entity_id",
                table: "audit_visibility_repairs",
                column: "target_entity_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_kore_id",
                table: "audit_visibility_repairs",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_uetr",
                table: "audit_visibility_repairs",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_vault_id",
                table: "audit_visibility_repairs",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_bank_code",
                table: "audit_visibility_repairs",
                column: "bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_created_at",
                table: "audit_visibility_repairs",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_idempotency_key",
                table: "audit_visibility_repairs",
                column: "idempotency_key",
                unique: true,
                filter: "idempotency_key IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_target_entity_type_target_entity_id",
                table: "audit_visibility_repairs",
                columns: new[] { "target_entity_type", "target_entity_id" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_operation_type_created_at",
                table: "audit_visibility_repairs",
                columns: new[] { "operation_type", "created_at" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "audit_visibility_repairs");
        }
    }
}
