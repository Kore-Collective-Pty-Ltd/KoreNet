using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Posting.Migrations
{
    /// <inheritdoc />
    public partial class InitialPostingSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "posting_core");

            migrationBuilder.CreateTable(
                name: "vault_balance_snapshots",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    LedgerBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    AvailableBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    PendingDebits = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    PendingCredits = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    HeldAmount = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    SnapshotAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastPostingId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BalanceHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_balance_snapshots", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "vault_postings",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    PostingId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    BalanceBefore = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    BalanceAfter = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Admissibility = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    PostedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    PostedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Narrative = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    CounterpartyVaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    ExternalReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    Hash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    PreviousPostingHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_postings", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_vault_balance_snapshots_VaultId_EpochId",
                schema: "posting_core",
                table: "vault_balance_snapshots",
                columns: new[] { "VaultId", "EpochId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_vault_postings_TransactionId",
                schema: "posting_core",
                table: "vault_postings",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_vault_postings_VaultId_EpochId_PostedAtUtc",
                schema: "posting_core",
                table: "vault_postings",
                columns: new[] { "VaultId", "EpochId", "PostedAtUtc" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "vault_balance_snapshots",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "vault_postings",
                schema: "posting_core");
        }
    }
}
