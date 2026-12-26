using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Block07.Module.Migrations
{
    /// <inheritdoc />
    public partial class Block07PostgresRefRename : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.RenameColumn(
                name: "SqlRef",
                schema: "block07",
                table: "extinguishments",
                newName: "PostgresRef");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.RenameColumn(
                name: "PostgresRef",
                schema: "block07",
                table: "extinguishments",
                newName: "SqlRef");
        }
    }
}
