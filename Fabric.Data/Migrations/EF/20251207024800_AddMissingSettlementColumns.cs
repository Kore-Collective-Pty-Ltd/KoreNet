using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddMissingSettlementColumns : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Add vault_id column for vault-to-settlement reconciliation
            migrationBuilder.AddColumn<string>(
                name: "vault_id",
                table: "settlement_transactions",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            // Add reconciled_at column for tracking reconciliation status
            migrationBuilder.AddColumn<DateTime>(
                name: "reconciled_at",
                table: "settlement_transactions",
                type: "timestamp with time zone",
                nullable: true);

            // Add settlement_reference column
            migrationBuilder.AddColumn<string>(
                name: "settlement_reference",
                table: "settlement_transactions",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            // Add branch_code column
            migrationBuilder.AddColumn<string>(
                name: "branch_code",
                table: "settlement_transactions",
                type: "character varying(20)",
                maxLength: 20,
                nullable: true);

            // Add gl_account column
            migrationBuilder.AddColumn<string>(
                name: "gl_account",
                table: "settlement_transactions",
                type: "character varying(50)",
                maxLength: 50,
                nullable: true);

            // Add description column
            migrationBuilder.AddColumn<string>(
                name: "description",
                table: "settlement_transactions",
                type: "character varying(500)",
                maxLength: 500,
                nullable: true);

            // Add metadata column
            migrationBuilder.AddColumn<string>(
                name: "metadata",
                table: "settlement_transactions",
                type: "text",
                nullable: true);

            // Add posted_at column
            migrationBuilder.AddColumn<DateTime>(
                name: "posted_at",
                table: "settlement_transactions",
                type: "timestamp with time zone",
                nullable: true);

            // Add last_error column
            migrationBuilder.AddColumn<string>(
                name: "last_error",
                table: "settlement_transactions",
                type: "character varying(1000)",
                maxLength: 1000,
                nullable: true);

            // Create index on vault_id for efficient reconciliation queries
            migrationBuilder.CreateIndex(
                name: "idx_settlement_transactions_vault_id",
                table: "settlement_transactions",
                column: "vault_id");

            // Create index on reconciled_at for tracking unreconciled transactions
            migrationBuilder.CreateIndex(
                name: "idx_settlement_transactions_reconciled_at",
                table: "settlement_transactions",
                column: "reconciled_at");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "idx_settlement_transactions_reconciled_at",
                table: "settlement_transactions");

            migrationBuilder.DropIndex(
                name: "idx_settlement_transactions_vault_id",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "last_error",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "posted_at",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "metadata",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "description",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "gl_account",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "branch_code",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "settlement_reference",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "reconciled_at",
                table: "settlement_transactions");

            migrationBuilder.DropColumn(
                name: "vault_id",
                table: "settlement_transactions");
        }
    }
}
