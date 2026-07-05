using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AccountsOrchestrator.Module.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "bank_case_locks",
                columns: table => new
                {
                    bank_case_id = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    worker_id = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    acquired_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_case_locks", x => x.bank_case_id);
                });

            migrationBuilder.CreateTable(
                name: "bank_cases",
                columns: table => new
                {
                    id = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    connector_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    state = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    current_phase = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    error_message = table.Column<string>(type: "text", nullable: true),
                    hold_reason = table.Column<string>(type: "text", nullable: true),
                    human_ack_received = table.Column<bool>(type: "boolean", nullable: false),
                    human_ack_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    human_ack_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    idempotency_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    lick_signature = table.Column<string>(type: "text", nullable: true),
                    payload_json = table.Column<string>(type: "jsonb", nullable: false, defaultValue: "{}")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_cases", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_bank_case_locks_expires_at",
                table: "bank_case_locks",
                column: "expires_at");

            migrationBuilder.CreateIndex(
                name: "IX_bank_case_locks_worker_id",
                table: "bank_case_locks",
                column: "worker_id");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_bank_name",
                table: "bank_cases",
                column: "bank_name");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_bank_name_state",
                table: "bank_cases",
                columns: new[] { "bank_name", "state" });

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_bic",
                table: "bank_cases",
                column: "bic");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_created_at",
                table: "bank_cases",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_current_phase",
                table: "bank_cases",
                column: "current_phase");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_human_ack_received",
                table: "bank_cases",
                column: "human_ack_received");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_idempotency_key",
                table: "bank_cases",
                column: "idempotency_key",
                unique: true,
                filter: "idempotency_key IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_state",
                table: "bank_cases",
                column: "state");

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_state_current_phase",
                table: "bank_cases",
                columns: new[] { "state", "current_phase" });

            migrationBuilder.CreateIndex(
                name: "IX_bank_cases_updated_at",
                table: "bank_cases",
                column: "updated_at");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "bank_case_locks");

            migrationBuilder.DropTable(
                name: "bank_cases");
        }
    }
}
