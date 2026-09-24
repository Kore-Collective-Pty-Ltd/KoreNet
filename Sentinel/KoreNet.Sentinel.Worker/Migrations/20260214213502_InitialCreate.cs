using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace KoreNet.Sentinel.Worker.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "escalation_event_log",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityAlwaysColumn),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    level = table.Column<int>(type: "integer", nullable: false),
                    channel = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    payload = table.Column<string>(type: "jsonb", nullable: true),
                    sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    result = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    reference_id = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    duration_ms = table.Column<int>(type: "integer", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_escalation_event_log", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "payment_visibility_state",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityAlwaysColumn),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    transfer_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    rail = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    bank = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    beneficiary_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,2)", nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateOnly>(type: "date", nullable: false),
                    settlement_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    visibility_status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    evidence_refs = table.Column<string>(type: "jsonb", nullable: true),
                    last_event_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    first_settled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    first_credit_confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    visibility_confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    next_escalation_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    confirmed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    confirmation_channel = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    confirmation_note = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment_visibility_state", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_log_channel",
                table: "escalation_event_log",
                column: "channel");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_log_kore_id",
                table: "escalation_event_log",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_log_kore_id_level",
                table: "escalation_event_log",
                columns: new[] { "kore_id", "level" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_log_sent_at",
                table: "escalation_event_log",
                column: "sent_at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_created_at",
                table: "payment_visibility_state",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_first_credit_confirmed_at",
                table: "payment_visibility_state",
                column: "first_credit_confirmed_at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_kore_id",
                table: "payment_visibility_state",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_next_escalation_at",
                table: "payment_visibility_state",
                column: "next_escalation_at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_rail_bank",
                table: "payment_visibility_state",
                columns: new[] { "rail", "bank" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_settlement_status",
                table: "payment_visibility_state",
                column: "settlement_status");

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_transfer_id",
                table: "payment_visibility_state",
                column: "transfer_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_visibility_state_visibility_status",
                table: "payment_visibility_state",
                column: "visibility_status");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "escalation_event_log");

            migrationBuilder.DropTable(
                name: "payment_visibility_state");
        }
    }
}
