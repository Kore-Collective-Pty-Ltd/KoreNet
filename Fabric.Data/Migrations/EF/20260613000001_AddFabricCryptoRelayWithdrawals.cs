using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddFabricCryptoRelayWithdrawals : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "fabric_crypto_relay_withdrawals",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    tx_hash = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    symbol = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    destination_address = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    network = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    confirmations = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_fabric_crypto_relay_withdrawals", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_fabric_crypto_relay_withdrawals_created_at",
                table: "fabric_crypto_relay_withdrawals",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_fabric_crypto_relay_withdrawals_idempotency_key",
                table: "fabric_crypto_relay_withdrawals",
                column: "idempotency_key",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_fabric_crypto_relay_withdrawals_tx_hash",
                table: "fabric_crypto_relay_withdrawals",
                column: "tx_hash");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "fabric_crypto_relay_withdrawals");
        }
    }
}
