using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.PostGenesisVerification.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "verification_audit");

            migrationBuilder.EnsureSchema(
                name: "verification_checks");

            migrationBuilder.EnsureSchema(
                name: "verification_reports");

            migrationBuilder.EnsureSchema(
                name: "verification_core");

            migrationBuilder.CreateTable(
                name: "verification_audit_entries",
                schema: "verification_audit",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    section = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    action = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    entity_type = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    entity_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    entity_reference = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    is_successful = table.Column<bool>(type: "bit", nullable: false),
                    detail_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_verification_audit_entries", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "verification_check_entries",
                schema: "verification_checks",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    section = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    check_name = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    check_description = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: false),
                    result = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    severity = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    expected_value = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: true),
                    actual_value = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: true),
                    finding_message = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    detail_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_verification_check_entries", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "verification_reports",
                schema: "verification_reports",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    report_type = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    title = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    verification_state = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    generated_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    content_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    content_csv = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_verification_reports", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "verification_runs",
                schema: "verification_core",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_label = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    status = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    total_sections = table.Column<int>(type: "int", nullable: false),
                    passed_sections = table.Column<int>(type: "int", nullable: false),
                    failed_sections = table.Column<int>(type: "int", nullable: false),
                    warning_sections = table.Column<int>(type: "int", nullable: false),
                    started_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    completed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    final_state = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    summary_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_verification_runs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "verification_section_results",
                schema: "verification_core",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    section = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    status = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    checks_passed = table.Column<int>(type: "int", nullable: false),
                    checks_failed = table.Column<int>(type: "int", nullable: false),
                    checks_warning = table.Column<int>(type: "int", nullable: false),
                    total_checks = table.Column<int>(type: "int", nullable: false),
                    started_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    completed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    detail_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    findings_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_verification_section_results", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_verification_audit_entries_correlation_id",
                schema: "verification_audit",
                table: "verification_audit_entries",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "ix_verification_audit_entries_run_id",
                schema: "verification_audit",
                table: "verification_audit_entries",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_verification_check_entries_result",
                schema: "verification_checks",
                table: "verification_check_entries",
                column: "result");

            migrationBuilder.CreateIndex(
                name: "ix_verification_check_entries_run_id",
                schema: "verification_checks",
                table: "verification_check_entries",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_verification_check_entries_run_section",
                schema: "verification_checks",
                table: "verification_check_entries",
                columns: new[] { "run_id", "section" });

            migrationBuilder.CreateIndex(
                name: "ix_verification_reports_run_id",
                schema: "verification_reports",
                table: "verification_reports",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_verification_reports_run_type",
                schema: "verification_reports",
                table: "verification_reports",
                columns: new[] { "run_id", "report_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_verification_runs_started_at",
                schema: "verification_core",
                table: "verification_runs",
                column: "started_at");

            migrationBuilder.CreateIndex(
                name: "ix_verification_runs_status",
                schema: "verification_core",
                table: "verification_runs",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "ix_verification_runs_tenant_id",
                schema: "verification_core",
                table: "verification_runs",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_verification_section_results_run_id",
                schema: "verification_core",
                table: "verification_section_results",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_verification_section_results_run_section",
                schema: "verification_core",
                table: "verification_section_results",
                columns: new[] { "run_id", "section" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "verification_audit_entries",
                schema: "verification_audit");

            migrationBuilder.DropTable(
                name: "verification_check_entries",
                schema: "verification_checks");

            migrationBuilder.DropTable(
                name: "verification_reports",
                schema: "verification_reports");

            migrationBuilder.DropTable(
                name: "verification_runs",
                schema: "verification_core");

            migrationBuilder.DropTable(
                name: "verification_section_results",
                schema: "verification_core");
        }
    }
}
