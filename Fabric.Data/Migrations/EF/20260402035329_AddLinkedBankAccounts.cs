using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddLinkedBankAccounts : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "account_role",
                table: "nostro_accounts",
                type: "text",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "kore_id",
                table: "nostro_accounts",
                type: "text",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "linked_bank_accounts",
                columns: table => new
                {
                    id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    role = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    account_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    swift_code = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    account_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    jurisdiction = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    available_balance = table.Column<decimal>(type: "numeric", nullable: false),
                    pending_balance = table.Column<decimal>(type: "numeric", nullable: false),
                    is_reconciled = table.Column<bool>(type: "boolean", nullable: false),
                    linked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    linked_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_linked_bank_accounts", x => x.id);
                });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "linked_bank_accounts");

            migrationBuilder.DropColumn(
                name: "account_role",
                table: "nostro_accounts");

            migrationBuilder.DropColumn(
                name: "kore_id",
                table: "nostro_accounts");
        }
    }
}
