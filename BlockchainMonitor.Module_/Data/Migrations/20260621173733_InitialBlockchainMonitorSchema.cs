using System;
using System.Collections.Generic;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace BlockchainMonitor.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialBlockchainMonitorSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "blockchainmonitor");

            migrationBuilder.CreateTable(
                name: "alert_rules",
                schema: "blockchainmonitor",
                columns: table => new
                {
                    RuleId = table.Column<string>(type: "text", nullable: false),
                    ChainId = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Condition = table.Column<string>(type: "text", nullable: false),
                    Threshold = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: true),
                    Severity = table.Column<int>(type: "integer", nullable: false),
                    IsEnabled = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_alert_rules", x => x.RuleId);
                });

            migrationBuilder.CreateTable(
                name: "alerts",
                schema: "blockchainmonitor",
                columns: table => new
                {
                    AlertId = table.Column<string>(type: "text", nullable: false),
                    ChainId = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    Message = table.Column<string>(type: "text", nullable: false),
                    Severity = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsAcknowledged = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_alerts", x => x.AlertId);
                });

            migrationBuilder.CreateTable(
                name: "chains",
                schema: "blockchainmonitor",
                columns: table => new
                {
                    ChainId = table.Column<string>(type: "text", nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false),
                    Type = table.Column<int>(type: "integer", nullable: false),
                    RpcUrl = table.Column<string>(type: "text", nullable: false),
                    Enabled = table.Column<bool>(type: "boolean", nullable: false),
                    ConfirmationBlocks = table.Column<int>(type: "integer", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_chains", x => x.ChainId);
                });

            migrationBuilder.CreateTable(
                name: "watched_addresses",
                schema: "blockchainmonitor",
                columns: table => new
                {
                    Key = table.Column<string>(type: "text", nullable: false),
                    ChainId = table.Column<string>(type: "text", nullable: false),
                    Address = table.Column<string>(type: "text", nullable: false),
                    NotifyOnReceive = table.Column<bool>(type: "boolean", nullable: false),
                    NotifyOnSend = table.Column<bool>(type: "boolean", nullable: false),
                    MinAmount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: true),
                    TokenAddresses = table.Column<List<string>>(type: "text[]", nullable: false),
                    WatchedSince = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_watched_addresses", x => x.Key);
                });

            migrationBuilder.CreateIndex(
                name: "IX_alert_rules_ChainId",
                schema: "blockchainmonitor",
                table: "alert_rules",
                column: "ChainId");

            migrationBuilder.CreateIndex(
                name: "IX_alerts_ChainId",
                schema: "blockchainmonitor",
                table: "alerts",
                column: "ChainId");

            migrationBuilder.CreateIndex(
                name: "IX_alerts_CreatedAt",
                schema: "blockchainmonitor",
                table: "alerts",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_alerts_IsAcknowledged",
                schema: "blockchainmonitor",
                table: "alerts",
                column: "IsAcknowledged");

            migrationBuilder.CreateIndex(
                name: "IX_chains_Enabled",
                schema: "blockchainmonitor",
                table: "chains",
                column: "Enabled");

            migrationBuilder.CreateIndex(
                name: "IX_watched_addresses_Address",
                schema: "blockchainmonitor",
                table: "watched_addresses",
                column: "Address");

            migrationBuilder.CreateIndex(
                name: "IX_watched_addresses_ChainId",
                schema: "blockchainmonitor",
                table: "watched_addresses",
                column: "ChainId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "alert_rules",
                schema: "blockchainmonitor");

            migrationBuilder.DropTable(
                name: "alerts",
                schema: "blockchainmonitor");

            migrationBuilder.DropTable(
                name: "chains",
                schema: "blockchainmonitor");

            migrationBuilder.DropTable(
                name: "watched_addresses",
                schema: "blockchainmonitor");
        }
    }
}
