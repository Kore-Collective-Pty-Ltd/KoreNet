using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Treasury.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_liquidity_state",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    bank = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    rail = table.Column<int>(type: "integer", nullable: false),
                    available = table.Column<decimal>(type: "numeric(19,4)", nullable: false),
                    reserved = table.Column<decimal>(type: "numeric(19,4)", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false),
                    updated_by = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_liquidity_state", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_prefunding_events",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    status = table.Column<int>(type: "integer", nullable: false),
                    evidence_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_prefunding_events", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_sa_liquidity_state_tenant_id",
                table: "sa_liquidity_state",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_liquidity_state_tenant_id_bank_rail",
                table: "sa_liquidity_state",
                columns: new[] { "tenant_id", "bank", "rail" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_sa_prefunding_events_tenant_id",
                table: "sa_prefunding_events",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_prefunding_events_tenant_id_transaction_id",
                table: "sa_prefunding_events",
                columns: new[] { "tenant_id", "transaction_id" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sa_liquidity_state");

            migrationBuilder.DropTable(
                name: "sa_prefunding_events");
        }
    }
}
