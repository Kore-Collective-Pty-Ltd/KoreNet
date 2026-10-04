using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Compliance.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_compliance_basis",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    flag_id = table.Column<Guid>(type: "uuid", nullable: false),
                    lawful_basis = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    owner = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    sla_minutes = table.Column<int>(type: "integer", nullable: false),
                    evidence_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_compliance_basis", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_compliance_flags",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    account_hash = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    flag_type = table.Column<int>(type: "integer", nullable: false),
                    source = table.Column<int>(type: "integer", nullable: false),
                    status = table.Column<int>(type: "integer", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "text", nullable: true)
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
