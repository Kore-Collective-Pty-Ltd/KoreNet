using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_apo_visibility",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    uetr = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    rail = table.Column<int>(type: "int", nullable: false),
                    state = table.Column<int>(type: "int", nullable: false),
                    node_desk_id = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    node_desk_crossed = table.Column<bool>(type: "bit", nullable: false),
                    rail_reference = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    amount = table.Column<decimal>(type: "numeric(23,4)", nullable: false),
                    currency = table.Column<string>(type: "nvarchar(3)", maxLength: 3, nullable: false),
                    visible_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    dependable_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    available_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    spendable_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    blocked_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    failed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    last_evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_apo_visibility", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_pasa_node_desk_crossings",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    uetr = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    node_desk_id = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    crossed = table.Column<bool>(type: "bit", nullable: false),
                    checked_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    raw_response_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    pasa_reference = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_pasa_node_desk_crossings", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_visibility_transition_errors",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    error_code = table.Column<int>(type: "int", nullable: false),
                    evidence_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    created_by = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_visibility_transition_errors", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_sa_apo_visibility_tenant_id_state",
                table: "sa_apo_visibility",
                columns: new[] { "tenant_id", "state" });

            migrationBuilder.CreateIndex(
                name: "ix_sa_apo_visibility_tenant_id_transaction_id",
                table: "sa_apo_visibility",
                columns: new[] { "tenant_id", "transaction_id" });

            migrationBuilder.CreateIndex(
                name: "ix_sa_apo_visibility_uetr",
                table: "sa_apo_visibility",
                column: "uetr",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_sa_pasa_node_desk_crossings_tenant_id_uetr_checked_at",
                table: "sa_pasa_node_desk_crossings",
                columns: new[] { "tenant_id", "uetr", "checked_at" });

            migrationBuilder.CreateIndex(
                name: "ix_sa_pasa_node_desk_crossings_uetr",
                table: "sa_pasa_node_desk_crossings",
                column: "uetr");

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
                name: "sa_apo_visibility");

            migrationBuilder.DropTable(
                name: "sa_pasa_node_desk_crossings");

            migrationBuilder.DropTable(
                name: "sa_visibility_transition_errors");
        }
    }
}
