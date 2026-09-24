using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddIsClientFacingToBankAccountPairing : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "IsClientFacing",
                table: "BankAccountPairings",
                type: "boolean",
                nullable: false,
                defaultValue: false);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "IsClientFacing",
                table: "BankAccountPairings");
        }
    }
}
