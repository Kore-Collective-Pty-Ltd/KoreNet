using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Watchdog.Module.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "health_check_history",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    service_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    response_time = table.Column<long>(type: "bigint", nullable: false),
                    message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false),
                    checked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_health_check_history", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "service_metrics",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    service_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    service_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    total_checks = table.Column<long>(type: "bigint", nullable: false),
                    successful_checks = table.Column<long>(type: "bigint", nullable: false),
                    failed_checks = table.Column<long>(type: "bigint", nullable: false),
                    average_response_time = table.Column<double>(type: "double precision", nullable: false),
                    last_response_time = table.Column<long>(type: "bigint", nullable: false),
                    last_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    priority = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    endpoint = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    last_checked = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_service_metrics", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "system_health_snapshots",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    overall_health = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    total_services = table.Column<int>(type: "integer", nullable: false),
                    healthy_services = table.Column<int>(type: "integer", nullable: false),
                    degraded_services = table.Column<int>(type: "integer", nullable: false),
                    unhealthy_services = table.Column<int>(type: "integer", nullable: false),
                    snapshot_data = table.Column<string>(type: "jsonb", nullable: false, defaultValue: "{}"),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_system_health_snapshots", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_health_check_history_checked_at",
                table: "health_check_history",
                column: "checked_at");

            migrationBuilder.CreateIndex(
                name: "ix_health_check_history_service_checked",
                table: "health_check_history",
                columns: new[] { "service_id", "checked_at" });

            migrationBuilder.CreateIndex(
                name: "ix_health_check_history_service_id",
                table: "health_check_history",
                column: "service_id");

            migrationBuilder.CreateIndex(
                name: "ix_health_check_history_status",
                table: "health_check_history",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "ix_service_metrics_last_checked",
                table: "service_metrics",
                column: "last_checked");

            migrationBuilder.CreateIndex(
                name: "ix_service_metrics_last_status",
                table: "service_metrics",
                column: "last_status");

            migrationBuilder.CreateIndex(
                name: "ix_service_metrics_priority",
                table: "service_metrics",
                column: "priority");

            migrationBuilder.CreateIndex(
                name: "ix_service_metrics_service_id",
                table: "service_metrics",
                column: "service_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_system_health_snapshots_created_at",
                table: "system_health_snapshots",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "ix_system_health_snapshots_overall_health",
                table: "system_health_snapshots",
                column: "overall_health");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "health_check_history");

            migrationBuilder.DropTable(
                name: "service_metrics");

            migrationBuilder.DropTable(
                name: "system_health_snapshots");
        }
    }
}
