using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.GLControl.SA.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_gl_balance_runs",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    totals_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    exceptions_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    outcome = table.Column<int>(type: "int", nullable: false),
                    exception_count = table.Column<int>(type: "int", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_gl_balance_runs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_gl_suspense",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    suspense_state = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    gl_refs = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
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
