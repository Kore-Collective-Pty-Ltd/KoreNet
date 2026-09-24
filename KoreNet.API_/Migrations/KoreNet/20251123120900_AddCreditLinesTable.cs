using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.API.Migrations.KoreNet
{
    /// <inheritdoc />
    public partial class AddCreditLinesTable : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "CreditLines",
                columns: table => new
                {
                    Id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    AccountPairingId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    VaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    LimitAmount = table.Column<decimal>(type: "numeric(20,2)", nullable: false),
                    AvailableAmount = table.Column<decimal>(type: "numeric(20,2)", nullable: false),
                    InterestRate = table.Column<decimal>(type: "numeric(5,4)", nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Spendable = table.Column<bool>(type: "boolean", nullable: false, defaultValue: true),
                    Transactable = table.Column<bool>(type: "boolean", nullable: false, defaultValue: true),
                    Tradable = table.Column<bool>(type: "boolean", nullable: false, defaultValue: true),
                    FacilityType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: "LineOfCredit"),
                    ExternalBankReference = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    OperationKoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    LickOperationId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ApprovedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CreditLines", x => x.Id);
                    table.ForeignKey(
                        name: "FK_CreditLines_BankAccountPairings",
                        column: x => x.AccountPairingId,
                        principalTable: "BankAccountPairings",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_CreditLines_Vaults",
                        column: x => x.VaultId,
                        principalTable: "Vaults",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_CreditLines_AccountPairingId",
                table: "CreditLines",
                column: "AccountPairingId");

            migrationBuilder.CreateIndex(
                name: "IX_CreditLines_VaultId",
                table: "CreditLines",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_CreditLines_Status",
                table: "CreditLines",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_CreditLines_Currency",
                table: "CreditLines",
                column: "Currency");

            migrationBuilder.CreateIndex(
                name: "IX_CreditLines_Spendable_Transactable",
                table: "CreditLines",
                columns: new[] { "Spendable", "Transactable" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "CreditLines");
        }
    }
}
