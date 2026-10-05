using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class AddUnifiedAccountFieldsToNostro : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "kore_id",
                table: "nostro_accounts",
                type: "text",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "account_role",
                table: "nostro_accounts",
                type: "text",
                nullable: true,
                defaultValue: "Nostro");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "kore_id",
                table: "nostro_accounts");

            migrationBuilder.DropColumn(
                name: "account_role",
                table: "nostro_accounts");
        }
    }
}
