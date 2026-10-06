using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace GSSC.Module.Migrations
{
    /// <inheritdoc />
    public partial class AddReportingPersistence : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "ReportSubscriptions",
                schema: "gssc",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    SubscriptionId = table.Column<string>(type: "text", nullable: false),
                    SubscriberId = table.Column<string>(type: "text", nullable: false),
                    ReportType = table.Column<string>(type: "text", nullable: false),
                    Frequency = table.Column<string>(type: "text", nullable: false),
                    DeliveryChannel = table.Column<string>(type: "text", nullable: false),
                    DeliveryTarget = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false)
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
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ReportId = table.Column<string>(type: "text", nullable: false),
                    ReportType = table.Column<string>(type: "text", nullable: false),
                    Period = table.Column<string>(type: "text", nullable: false),
                    PayloadJson = table.Column<string>(type: "text", nullable: false),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_StabilityReports", x => x.Id);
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
        }
    }
}
