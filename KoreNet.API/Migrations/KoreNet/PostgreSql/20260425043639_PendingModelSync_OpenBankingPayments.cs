using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace KoreNet.API.Migrations.KoreNet.PostgreSql
{
    /// <inheritdoc />
    public partial class PendingModelSync_OpenBankingPayments : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "OpenBankingPayments",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    PaymentId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Status = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SettlementStatus = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_OpenBankingPayments", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_CreatedAt",
                table: "OpenBankingPayments",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_PaymentId",
                table: "OpenBankingPayments",
                column: "PaymentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_SettlementStatus",
                table: "OpenBankingPayments",
                column: "SettlementStatus");

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_Status",
                table: "OpenBankingPayments",
                column: "Status");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "OpenBankingPayments");
        }
    }
}
