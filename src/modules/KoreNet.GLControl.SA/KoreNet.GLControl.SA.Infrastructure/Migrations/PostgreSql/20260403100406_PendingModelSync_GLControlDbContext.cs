using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.GLControl.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class PendingModelSync_GLControlDbContext : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AlterColumn<string>(
                name: "suspense_state",
                table: "sa_gl_suspense",
                type: "character varying(50)",
                maxLength: 50,
                nullable: false,
                oldClrType: typeof(int),
                oldType: "integer");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AlterColumn<int>(
                name: "suspense_state",
                table: "sa_gl_suspense",
                type: "integer",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "character varying(50)",
                oldMaxLength: 50);
        }
    }
}
