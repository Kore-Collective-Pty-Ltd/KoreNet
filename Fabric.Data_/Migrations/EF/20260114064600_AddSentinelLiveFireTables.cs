using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddSentinelLiveFireTables : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Sentinel Live-Fire States Table
            // Phase B: Live-Fire Enforcement - actual enforcement actions enabled after shadow mode exit criteria met
            // Operating Philosophy (vNext+++):
            // - Banks do not define truth
            // - Posting is reconciliation not permission
            // - Silence is evidence
            // - Delay is liability
            // - Liquidity must move
            migrationBuilder.CreateTable(
                name: "sentinel_live_fire_states",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", Npgsql.EntityFrameworkCore.PostgreSQL.Metadata.NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    state_json = table.Column<string>(type: "text", nullable: false),
                    updated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_fire_states", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_states_updated_at_utc",
                table: "sentinel_live_fire_states",
                column: "updated_at_utc");

            // Sentinel Live-Fire Actions Table
            // Tracks enforcement actions taken or suppressed
            // Records whether each action was actually executed (Live-Fire) or just logged (Shadow)
            migrationBuilder.CreateTable(
                name: "sentinel_live_fire_actions",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", Npgsql.EntityFrameworkCore.PostgreSQL.Metadata.NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    action_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    action_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    was_enforced = table.Column<bool>(type: "boolean", nullable: false),
                    mode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    details = table.Column<string>(type: "text", nullable: true),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_fire_actions", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_action_id",
                table: "sentinel_live_fire_actions",
                column: "action_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_incident_id",
                table: "sentinel_live_fire_actions",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_escalation_level",
                table: "sentinel_live_fire_actions",
                column: "escalation_level");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_action_type",
                table: "sentinel_live_fire_actions",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_was_enforced",
                table: "sentinel_live_fire_actions",
                column: "was_enforced");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_mode",
                table: "sentinel_live_fire_actions",
                column: "mode");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_created_at_utc",
                table: "sentinel_live_fire_actions",
                column: "created_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_incident_id_escalation_level",
                table: "sentinel_live_fire_actions",
                columns: new[] { "incident_id", "escalation_level" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_was_enforced_mode",
                table: "sentinel_live_fire_actions",
                columns: new[] { "was_enforced", "mode" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sentinel_live_fire_actions");

            migrationBuilder.DropTable(
                name: "sentinel_live_fire_states");
        }
    }
}
