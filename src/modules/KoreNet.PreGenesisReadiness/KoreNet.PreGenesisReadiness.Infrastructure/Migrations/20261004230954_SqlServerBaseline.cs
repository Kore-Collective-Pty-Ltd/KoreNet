using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.PreGenesisReadiness.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "readiness_core");

            migrationBuilder.EnsureSchema(
                name: "readiness_audit");

            migrationBuilder.EnsureSchema(
                name: "readiness_exceptions");

            migrationBuilder.EnsureSchema(
                name: "readiness_reports");

            migrationBuilder.CreateTable(
                name: "domain_readiness_results",
                schema: "readiness_core",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    domain = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    classification = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    total_checks = table.Column<int>(type: "int", nullable: false),
                    passed_checks = table.Column<int>(type: "int", nullable: false),
                    warning_checks = table.Column<int>(type: "int", nullable: false),
                    failed_checks = table.Column<int>(type: "int", nullable: false),
                    blocker_count = table.Column<int>(type: "int", nullable: false),
                    domain_score = table.Column<decimal>(type: "numeric(8,4)", nullable: false),
                    detail_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    evaluated_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_domain_readiness_results", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "readiness_audit_entries",
                schema: "readiness_audit",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    domain = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    check_name = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    entity_reference = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    status_detail = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    is_genesis_blocker = table.Column<bool>(type: "bit", nullable: false),
                    evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    executed_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    correlation_id = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_readiness_audit_entries", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "readiness_check_results",
                schema: "readiness_core",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    domain = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    check_name = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    entity_reference = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    status_detail = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    is_genesis_blocker = table.Column<bool>(type: "bit", nullable: false),
                    evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    executed_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_readiness_check_results", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "readiness_exceptions",
                schema: "readiness_exceptions",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    domain = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    exception_type = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    message = table.Column<string>(type: "nvarchar(max)", maxLength: 4096, nullable: false),
                    attributed_to = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    attributed_module = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    attributed_workflow = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    attributed_integration = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    is_blocker = table.Column<bool>(type: "bit", nullable: false),
                    stack_trace = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    context_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_readiness_exceptions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "readiness_reports",
                schema: "readiness_reports",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    report_type = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    title = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    overall_classification = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    content_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    content_csv = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    generated_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_readiness_reports", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "readiness_runs",
                schema: "readiness_core",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_label = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    overall_classification = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    total_checks = table.Column<int>(type: "int", nullable: false),
                    passed_checks = table.Column<int>(type: "int", nullable: false),
                    warning_checks = table.Column<int>(type: "int", nullable: false),
                    failed_checks = table.Column<int>(type: "int", nullable: false),
                    blocker_count = table.Column<int>(type: "int", nullable: false),
                    readiness_score = table.Column<decimal>(type: "numeric(8,4)", nullable: false),
                    started_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    completed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    summary_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_readiness_runs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "remediation_records",
                schema: "readiness_exceptions",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    run_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    domain = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    entity_reference = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    issue_type = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    severity = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    blocker_flag = table.Column<bool>(type: "bit", nullable: false),
                    recommended_action = table.Column<string>(type: "nvarchar(max)", maxLength: 4096, nullable: false),
                    owner_module = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    dependent_components_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    dependency_chain_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    is_resolved = table.Column<bool>(type: "bit", nullable: false),
                    resolved_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    resolved_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    resolution_notes = table.Column<string>(type: "nvarchar(max)", maxLength: 4096, nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_remediation_records", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_domain_readiness_results_run_id",
                schema: "readiness_core",
                table: "domain_readiness_results",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_domain_readiness_results_run_id_domain",
                schema: "readiness_core",
                table: "domain_readiness_results",
                columns: new[] { "run_id", "domain" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_domain_readiness_results_tenant_id",
                schema: "readiness_core",
                table: "domain_readiness_results",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_audit_entries_correlation_id",
                schema: "readiness_audit",
                table: "readiness_audit_entries",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_audit_entries_run_id",
                schema: "readiness_audit",
                table: "readiness_audit_entries",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_audit_entries_tenant_id",
                schema: "readiness_audit",
                table: "readiness_audit_entries",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_check_results_run_id",
                schema: "readiness_core",
                table: "readiness_check_results",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_check_results_run_id_domain",
                schema: "readiness_core",
                table: "readiness_check_results",
                columns: new[] { "run_id", "domain" });

            migrationBuilder.CreateIndex(
                name: "ix_readiness_check_results_run_id_is_genesis_blocker",
                schema: "readiness_core",
                table: "readiness_check_results",
                columns: new[] { "run_id", "is_genesis_blocker" });

            migrationBuilder.CreateIndex(
                name: "ix_readiness_check_results_tenant_id",
                schema: "readiness_core",
                table: "readiness_check_results",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_exceptions_run_id",
                schema: "readiness_exceptions",
                table: "readiness_exceptions",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_exceptions_run_id_is_blocker",
                schema: "readiness_exceptions",
                table: "readiness_exceptions",
                columns: new[] { "run_id", "is_blocker" });

            migrationBuilder.CreateIndex(
                name: "ix_readiness_exceptions_tenant_id",
                schema: "readiness_exceptions",
                table: "readiness_exceptions",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_reports_run_id",
                schema: "readiness_reports",
                table: "readiness_reports",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_reports_run_id_report_type",
                schema: "readiness_reports",
                table: "readiness_reports",
                columns: new[] { "run_id", "report_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_readiness_reports_tenant_id",
                schema: "readiness_reports",
                table: "readiness_reports",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_runs_started_at",
                schema: "readiness_core",
                table: "readiness_runs",
                column: "started_at");

            migrationBuilder.CreateIndex(
                name: "ix_readiness_runs_tenant_id",
                schema: "readiness_core",
                table: "readiness_runs",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_remediation_records_is_resolved",
                schema: "readiness_exceptions",
                table: "remediation_records",
                column: "is_resolved");

            migrationBuilder.CreateIndex(
                name: "ix_remediation_records_run_id",
                schema: "readiness_exceptions",
                table: "remediation_records",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_remediation_records_run_id_blocker_flag",
                schema: "readiness_exceptions",
                table: "remediation_records",
                columns: new[] { "run_id", "blocker_flag" });

            migrationBuilder.CreateIndex(
                name: "ix_remediation_records_tenant_id",
                schema: "readiness_exceptions",
                table: "remediation_records",
                column: "tenant_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "domain_readiness_results",
                schema: "readiness_core");

            migrationBuilder.DropTable(
                name: "readiness_audit_entries",
                schema: "readiness_audit");

            migrationBuilder.DropTable(
                name: "readiness_check_results",
                schema: "readiness_core");

            migrationBuilder.DropTable(
                name: "readiness_exceptions",
                schema: "readiness_exceptions");

            migrationBuilder.DropTable(
                name: "readiness_reports",
                schema: "readiness_reports");

            migrationBuilder.DropTable(
                name: "readiness_runs",
                schema: "readiness_core");

            migrationBuilder.DropTable(
                name: "remediation_records",
                schema: "readiness_exceptions");
        }
    }
}
