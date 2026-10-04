using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Channel.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sa_balance_snapshots",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    account_hash = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    observed_balance = table.Column<decimal>(type: "numeric(19,4)", nullable: false),
                    observed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_balance_snapshots", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sa_channel_sync_log",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    channel = table.Column<int>(type: "integer", nullable: false),
                    sync_state = table.Column<int>(type: "integer", nullable: false),
                    evidence_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_sa_channel_sync_log", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_sa_balance_snapshots_tenant_id",
                table: "sa_balance_snapshots",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_balance_snapshots_tenant_id_account_hash",
                table: "sa_balance_snapshots",
                columns: new[] { "tenant_id", "account_hash" });

            migrationBuilder.CreateIndex(
                name: "ix_sa_channel_sync_log_tenant_id",
                table: "sa_channel_sync_log",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_sa_channel_sync_log_tenant_id_transaction_id",
                table: "sa_channel_sync_log",
                columns: new[] { "tenant_id", "transaction_id" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sa_balance_snapshots");

            migrationBuilder.DropTable(
                name: "sa_channel_sync_log");
        }
    }
}
