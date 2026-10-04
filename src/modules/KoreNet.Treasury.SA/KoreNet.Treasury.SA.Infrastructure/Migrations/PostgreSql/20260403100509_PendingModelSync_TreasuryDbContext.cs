using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Treasury.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class PendingModelSync_TreasuryDbContext : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AlterColumn<string>(
                name: "status",
                table: "sa_prefunding_events",
                type: "character varying(50)",
                maxLength: 50,
                nullable: false,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AlterColumn<string>(
                name: "rail",
                table: "sa_liquidity_state",
                type: "character varying(50)",
                maxLength: 50,
                nullable: false,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AddColumn<decimal>(
                name: "infinity_funds",
                table: "sa_liquidity_state",
                type: "numeric",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "infinity_source_account",
                table: "sa_liquidity_state",
                type: "text",
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "treasury_account_id",
                table: "sa_liquidity_state",
                type: "text",
                nullable: false,
                defaultValue: "");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "infinity_funds",
                table: "sa_liquidity_state");

            migrationBuilder.DropColumn(
                name: "infinity_source_account",
                table: "sa_liquidity_state");

            migrationBuilder.DropColumn(
                name: "treasury_account_id",
                table: "sa_liquidity_state");

            migrationBuilder.AlterColumn<int>(
                name: "status",
                table: "sa_prefunding_events",
                type: "integer",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "character varying(50)",
                oldMaxLength: 50);

            migrationBuilder.AlterColumn<int>(
                name: "rail",
                table: "sa_liquidity_state",
                type: "integer",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "character varying(50)",
                oldMaxLength: 50);
        }
    }
}
