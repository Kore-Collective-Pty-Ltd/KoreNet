using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.API.Migrations.KoreNet
{
    /// <inheritdoc />
    public partial class InitialKoreNetEscrow : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "EscrowSettlements",
                columns: table => new
                {
                    EscrowId = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    Purpose = table.Column<string>(type: "text", nullable: false),
                    BeneficiaryAccountName = table.Column<string>(type: "text", nullable: false),
                    BeneficiaryAccountNumber = table.Column<string>(type: "text", nullable: false),
                    BeneficiaryBankName = table.Column<string>(type: "text", nullable: false),
                    BeneficiaryRoutingNumber = table.Column<string>(type: "text", nullable: false),
                    EscrowContractHash = table.Column<string>(type: "text", nullable: false),
                    TreasuryHoldId = table.Column<string>(type: "text", nullable: false),
                    Uetr = table.Column<string>(type: "text", nullable: false),
                    BankInstructionReference = table.Column<string>(type: "text", nullable: false),
                    ClientPortalRef = table.Column<string>(type: "text", nullable: false),
                    FinalStatus = table.Column<string>(type: "text", nullable: false),
                    ErrorMessage = table.Column<string>(type: "text", nullable: false),
                    InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VaultDebitSucceeded = table.Column<bool>(type: "boolean", nullable: false),
                    SwiftDispatchSucceeded = table.Column<bool>(type: "boolean", nullable: false),
                    BankCreditConfirmed = table.Column<bool>(type: "boolean", nullable: false),
                    TreasurySignerName = table.Column<string>(type: "text", nullable: false),
                    TreasurySignature = table.Column<string>(type: "text", nullable: false),
                    TreasurySignedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LegalSignerName = table.Column<string>(type: "text", nullable: false),
                    LegalSignature = table.Column<string>(type: "text", nullable: false),
                    LegalSignedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ComprehensivePdfPath = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EscrowSettlements", x => x.EscrowId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_BankInstructionReference",
                table: "EscrowSettlements",
                column: "BankInstructionReference");

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_FinalStatus",
                table: "EscrowSettlements",
                column: "FinalStatus");

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_InitiatedAt",
                table: "EscrowSettlements",
                column: "InitiatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_Uetr",
                table: "EscrowSettlements",
                column: "Uetr");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "EscrowSettlements");
        }
    }
}
