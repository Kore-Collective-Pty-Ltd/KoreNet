using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddSentinelShadowModeTables : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Sentinel Shadow Mode States Table
            // Stores Shadow Mode state for Sentinel dry-run to live-fire transition
            // Phase A: Shadow Mode (24-72 hours) - all triggers execute but enforcement is suppressed
            migrationBuilder.CreateTable(
                name: "sentinel_shadow_mode_states",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", Npgsql.EntityFrameworkCore.PostgreSQL.Metadata.NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    config_json = table.Column<string>(type: "text", nullable: false),
                    updated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_shadow_mode_states", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_states_updated_at_utc",
                table: "sentinel_shadow_mode_states",
                column: "updated_at_utc");

            // Sentinel Shadow Mode Detections Table
            // Tracks Shadow Mode exit criteria detections:
            // - ACK-without-POST: Bank acknowledged but funds not posted
            // - Visibility mismatch: Funds visible in one system but not another
            // - Spendability block without legal hold: Funds blocked without formal freeze
            migrationBuilder.CreateTable(
                name: "sentinel_shadow_mode_detections",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", Npgsql.EntityFrameworkCore.PostgreSQL.Metadata.NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    detection_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    criterion_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    details_json = table.Column<string>(type: "text", nullable: true),
                    detected_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_shadow_mode_detections", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_detection_id",
                table: "sentinel_shadow_mode_detections",
                column: "detection_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_criterion_type",
                table: "sentinel_shadow_mode_detections",
                column: "criterion_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_incident_id",
                table: "sentinel_shadow_mode_detections",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_kore_id",
                table: "sentinel_shadow_mode_detections",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_detected_at_utc",
                table: "sentinel_shadow_mode_detections",
                column: "detected_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_criterion_type_detected_at_utc",
                table: "sentinel_shadow_mode_detections",
                columns: new[] { "criterion_type", "detected_at_utc" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "sentinel_shadow_mode_detections");
            migrationBuilder.DropTable(name: "sentinel_shadow_mode_states");
        }
    }
}
