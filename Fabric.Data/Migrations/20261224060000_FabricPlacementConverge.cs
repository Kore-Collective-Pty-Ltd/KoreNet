using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <inheritdoc />
    public partial class FabricPlacementConverge : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {

            migrationBuilder.CreateTable(
                name: "disputes",
                schema: "cardmgmt",
                columns: table => new
                {
                    DisputeId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    CardId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Reason = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(38,18)", precision: 38, scale: 18, nullable: false),
                    Status = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    Resolution = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_disputes", x => x.DisputeId);
                });

            migrationBuilder.CreateTable(
                name: "LedgerEntries",
                schema: "jpm_ledger",
                columns: table => new
                {
                    EntryId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    AccountId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    DebitAmount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    CreditAmount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    EntryType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Description = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LedgerEntries", x => x.EntryId);
                });

            migrationBuilder.CreateTable(
                name: "signals",
                schema: "alie",
                columns: table => new
                {
                    SignalId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    AssetId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Type = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Source = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Timestamp = table.Column<DateTime>(type: "datetime2", nullable: false),
                    DeduplicationKey = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Document = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_signals", x => x.SignalId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_disputes_CardId",
                schema: "cardmgmt",
                table: "disputes",
                column: "CardId");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_CreatedAt",
                schema: "cardmgmt",
                table: "disputes",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_Status",
                schema: "cardmgmt",
                table: "disputes",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_TransactionId",
                schema: "cardmgmt",
                table: "disputes",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_AccountId",
                schema: "jpm_ledger",
                table: "LedgerEntries",
                column: "AccountId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_AccountId_Currency",
                schema: "jpm_ledger",
                table: "LedgerEntries",
                columns: new[] { "AccountId", "Currency" });

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_TransactionId",
                schema: "jpm_ledger",
                table: "LedgerEntries",
                column: "TransactionId");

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
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {

            migrationBuilder.DropTable(
                name: "disputes",
                schema: "cardmgmt");

            migrationBuilder.DropTable(
                name: "LedgerEntries",
                schema: "jpm_ledger");

            migrationBuilder.DropTable(
                name: "signals",
                schema: "alie");
        }
    }
}
