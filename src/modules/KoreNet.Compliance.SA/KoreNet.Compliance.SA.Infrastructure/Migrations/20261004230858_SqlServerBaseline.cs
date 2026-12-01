using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Compliance.SA.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_compliance_basis",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    flag_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    lawful_basis = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    owner = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    sla_minutes = table.Column<int>(type: "int", nullable: false),
                    evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_compliance_basis", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_compliance_flags",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    account_hash = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    flag_type = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    source = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    updated_by = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_compliance_flags", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_sa_compliance_basis_tenant_id",
                table: "sa_compliance_basis",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_compliance_basis_tenant_id_flag_id",
                table: "sa_compliance_basis",
                columns: new[] { "tenant_id", "flag_id" });

            migrationBuilder.CreateIndex(
                name: "ix_sa_compliance_flags_tenant_id",
                table: "sa_compliance_flags",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_compliance_flags_tenant_id_status",
                table: "sa_compliance_flags",
                columns: new[] { "tenant_id", "status" });

            migrationBuilder.CreateIndex(
                name: "ix_sa_compliance_flags_tenant_id_transaction_id",
                table: "sa_compliance_flags",
                columns: new[] { "tenant_id", "transaction_id" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sa_compliance_basis");

            migrationBuilder.DropTable(
                name: "sa_compliance_flags");
        }
    }
}
