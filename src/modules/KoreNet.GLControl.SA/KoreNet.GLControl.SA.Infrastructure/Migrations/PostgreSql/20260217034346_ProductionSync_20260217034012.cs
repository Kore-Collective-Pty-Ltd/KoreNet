using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.GLControl.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_gl_balance_runs",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    totals_json = table.Column<string>(type: "jsonb", nullable: false),
                    exceptions_json = table.Column<string>(type: "jsonb", nullable: false),
                    outcome = table.Column<int>(type: "integer", nullable: false),
                    exception_count = table.Column<int>(type: "integer", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_gl_balance_runs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_gl_suspense",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    suspense_state = table.Column<int>(type: "integer", nullable: false),
                    gl_refs = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: false),
                    evidence_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_gl_suspense", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_sa_gl_balance_runs_tenant_id",
                table: "sa_gl_balance_runs",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_gl_suspense_tenant_id",
                table: "sa_gl_suspense",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_gl_suspense_tenant_id_transaction_id",
                table: "sa_gl_suspense",
                columns: new[] { "tenant_id", "transaction_id" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sa_gl_balance_runs");

            migrationBuilder.DropTable(
                name: "sa_gl_suspense");
        }
    }
}
