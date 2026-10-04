using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.PostGenesisVerification.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class PendingModelSync_VerificationDbContext : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropPrimaryKey(
                name: "pk_verification_section_results",
                schema: "verification_core",
                table: "verification_section_results");

            migrationBuilder.DropPrimaryKey(
                name: "pk_verification_runs",
                schema: "verification_core",
                table: "verification_runs");

            migrationBuilder.DropPrimaryKey(
                name: "pk_verification_reports",
                schema: "verification_reports",
                table: "verification_reports");

            migrationBuilder.DropPrimaryKey(
                name: "pk_verification_check_entries",
                schema: "verification_checks",
                table: "verification_check_entries");

            migrationBuilder.DropPrimaryKey(
                name: "pk_verification_audit_entries",
                schema: "verification_audit",
                table: "verification_audit_entries");

            migrationBuilder.AddPrimaryKey(
                name: "PK_verification_section_results",
                schema: "verification_core",
                table: "verification_section_results",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "PK_verification_runs",
                schema: "verification_core",
                table: "verification_runs",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "PK_verification_reports",
                schema: "verification_reports",
                table: "verification_reports",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "PK_verification_check_entries",
                schema: "verification_checks",
                table: "verification_check_entries",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "PK_verification_audit_entries",
                schema: "verification_audit",
                table: "verification_audit_entries",
                column: "id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropPrimaryKey(
                name: "PK_verification_section_results",
                schema: "verification_core",
                table: "verification_section_results");

            migrationBuilder.DropPrimaryKey(
                name: "PK_verification_runs",
                schema: "verification_core",
                table: "verification_runs");

            migrationBuilder.DropPrimaryKey(
                name: "PK_verification_reports",
                schema: "verification_reports",
                table: "verification_reports");

            migrationBuilder.DropPrimaryKey(
                name: "PK_verification_check_entries",
                schema: "verification_checks",
                table: "verification_check_entries");

            migrationBuilder.DropPrimaryKey(
                name: "PK_verification_audit_entries",
                schema: "verification_audit",
                table: "verification_audit_entries");

            migrationBuilder.AddPrimaryKey(
                name: "pk_verification_section_results",
                schema: "verification_core",
                table: "verification_section_results",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "pk_verification_runs",
                schema: "verification_core",
                table: "verification_runs",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "pk_verification_reports",
                schema: "verification_reports",
                table: "verification_reports",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "pk_verification_check_entries",
                schema: "verification_checks",
                table: "verification_check_entries",
                column: "id");

            migrationBuilder.AddPrimaryKey(
                name: "pk_verification_audit_entries",
                schema: "verification_audit",
                table: "verification_audit_entries",
                column: "id");
        }
    }
}
