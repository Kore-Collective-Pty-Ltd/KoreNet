using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreReconcile.Data.Migrations
{
    /// <inheritdoc />
    public partial class PendingModelSync_ReconcileDbContext : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "escalation_slack_channel",
                schema: "reconcile",
                table: "reconcile_corridor_configuration");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "escalation_slack_channel",
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                type: "character varying(255)",
                maxLength: 255,
                nullable: true);

            migrationBuilder.UpdateData(
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                keyColumn: "id",
                keyValue: 1L,
                column: "escalation_slack_channel",
                value: null);

            migrationBuilder.UpdateData(
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                keyColumn: "id",
                keyValue: 2L,
                column: "escalation_slack_channel",
                value: null);

            migrationBuilder.UpdateData(
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                keyColumn: "id",
                keyValue: 3L,
                column: "escalation_slack_channel",
                value: null);

            migrationBuilder.UpdateData(
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                keyColumn: "id",
                keyValue: 4L,
                column: "escalation_slack_channel",
                value: null);

            migrationBuilder.UpdateData(
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                keyColumn: "id",
                keyValue: 5L,
                column: "escalation_slack_channel",
                value: null);

            migrationBuilder.UpdateData(
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                keyColumn: "id",
                keyValue: 6L,
                column: "escalation_slack_channel",
                value: null);
        }
    }
}
