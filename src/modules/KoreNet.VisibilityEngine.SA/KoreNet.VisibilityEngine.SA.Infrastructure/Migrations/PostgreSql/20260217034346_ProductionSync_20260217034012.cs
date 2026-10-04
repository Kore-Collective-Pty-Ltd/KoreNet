using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_visibility_transition_errors",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    error_code = table.Column<int>(type: "integer", nullable: false),
                    evidence_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_visibility_transition_errors", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_sa_visibility_transition_errors_tenant_id",
                table: "sa_visibility_transition_errors",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_visibility_transition_errors_tenant_id_transaction_id",
                table: "sa_visibility_transition_errors",
                columns: new[] { "tenant_id", "transaction_id" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sa_visibility_transition_errors");
        }
    }
}
