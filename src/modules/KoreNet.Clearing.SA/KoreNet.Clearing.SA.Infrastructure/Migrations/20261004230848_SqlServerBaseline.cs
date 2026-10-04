using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Clearing.SA.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_clearing_reconciliation_log",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    recon_state = table.Column<int>(type: "int", nullable: false),
                    notes = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_clearing_reconciliation_log", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_mismatch_cases",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    mismatch_type = table.Column<int>(type: "int", nullable: false),
                    severity = table.Column<int>(type: "int", nullable: false),
                    evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    resolution_notes = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    is_resolved = table.Column<bool>(type: "bit", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_mismatch_cases", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_sa_clearing_reconciliation_log_tenant_id",
                table: "sa_clearing_reconciliation_log",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_clearing_reconciliation_log_tenant_id_transaction_id",
                table: "sa_clearing_reconciliation_log",
                columns: new[] { "tenant_id", "transaction_id" });

            migrationBuilder.CreateIndex(
                name: "ix_sa_mismatch_cases_tenant_id",
                table: "sa_mismatch_cases",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_mismatch_cases_tenant_id_transaction_id",
                table: "sa_mismatch_cases",
                columns: new[] { "tenant_id", "transaction_id" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sa_clearing_reconciliation_log");

            migrationBuilder.DropTable(
                name: "sa_mismatch_cases");
        }
    }
}
