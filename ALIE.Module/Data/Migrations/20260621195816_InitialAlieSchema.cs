using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ALIE.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialAlieSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "alie");

            migrationBuilder.CreateTable(
                name: "actions",
                schema: "alie",
                columns: table => new
                {
                    ActionId = table.Column<string>(type: "text", nullable: false),
                    DecisionId = table.Column<string>(type: "text", nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Document = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_actions", x => x.ActionId);
                });

            migrationBuilder.CreateTable(
                name: "decisions",
                schema: "alie",
                columns: table => new
                {
                    DecisionId = table.Column<string>(type: "text", nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Document = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_decisions", x => x.DecisionId);
                });

            migrationBuilder.CreateTable(
                name: "reports",
                schema: "alie",
                columns: table => new
                {
                    ReportId = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<string>(type: "text", nullable: false),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Document = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reports", x => x.ReportId);
                });

            migrationBuilder.CreateTable(
                name: "signals",
                schema: "alie",
                columns: table => new
                {
                    SignalId = table.Column<string>(type: "text", nullable: false),
                    AssetId = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<string>(type: "text", nullable: false),
                    Source = table.Column<string>(type: "text", nullable: false),
                    Timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    DeduplicationKey = table.Column<string>(type: "text", nullable: false),
                    Document = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_signals", x => x.SignalId);
                });

            migrationBuilder.CreateTable(
                name: "strategies",
                schema: "alie",
                columns: table => new
                {
                    StrategyId = table.Column<string>(type: "text", nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Document = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_strategies", x => x.StrategyId);
                });

            migrationBuilder.CreateTable(
                name: "subscriptions",
                schema: "alie",
                columns: table => new
                {
                    SubscriptionId = table.Column<string>(type: "text", nullable: false),
                    SubscriberId = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Document = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_subscriptions", x => x.SubscriptionId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_actions_AssetId",
                schema: "alie",
                table: "actions",
                column: "AssetId");

            migrationBuilder.CreateIndex(
                name: "IX_actions_DecisionId",
                schema: "alie",
                table: "actions",
                column: "DecisionId");

            migrationBuilder.CreateIndex(
                name: "IX_actions_ExecutedAt",
                schema: "alie",
                table: "actions",
                column: "ExecutedAt");

            migrationBuilder.CreateIndex(
                name: "IX_actions_Status",
                schema: "alie",
                table: "actions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_decisions_AssetId",
                schema: "alie",
                table: "decisions",
                column: "AssetId");

            migrationBuilder.CreateIndex(
                name: "IX_decisions_CreatedAt",
                schema: "alie",
                table: "decisions",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_decisions_Status",
                schema: "alie",
                table: "decisions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_reports_GeneratedAt",
                schema: "alie",
                table: "reports",
                column: "GeneratedAt");

            migrationBuilder.CreateIndex(
                name: "IX_reports_Type",
                schema: "alie",
                table: "reports",
                column: "Type");

            migrationBuilder.CreateIndex(
                name: "IX_signals_AssetId",
                schema: "alie",
                table: "signals",
                column: "AssetId");

            migrationBuilder.CreateIndex(
                name: "IX_signals_DeduplicationKey",
                schema: "alie",
                table: "signals",
                column: "DeduplicationKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_signals_Timestamp",
                schema: "alie",
                table: "signals",
                column: "Timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_signals_Type",
                schema: "alie",
                table: "signals",
                column: "Type");

            migrationBuilder.CreateIndex(
                name: "IX_strategies_IsActive",
                schema: "alie",
                table: "strategies",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_strategies_Name",
                schema: "alie",
                table: "strategies",
                column: "Name");

            migrationBuilder.CreateIndex(
                name: "IX_subscriptions_IsActive",
                schema: "alie",
                table: "subscriptions",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_subscriptions_SubscriberId",
                schema: "alie",
                table: "subscriptions",
                column: "SubscriberId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "actions",
                schema: "alie");

            migrationBuilder.DropTable(
                name: "decisions",
                schema: "alie");

            migrationBuilder.DropTable(
                name: "reports",
                schema: "alie");

            migrationBuilder.DropTable(
                name: "signals",
                schema: "alie");

            migrationBuilder.DropTable(
                name: "strategies",
                schema: "alie");

            migrationBuilder.DropTable(
                name: "subscriptions",
                schema: "alie");
        }
    }
}
