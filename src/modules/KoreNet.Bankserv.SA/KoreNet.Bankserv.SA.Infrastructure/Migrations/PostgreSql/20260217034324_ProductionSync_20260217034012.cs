using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Bankserv.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "bankserv_batches",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    file_id = table.Column<Guid>(type: "uuid", nullable: false),
                    cycle = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    submitted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    accepted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    totals_json = table.Column<string>(type: "jsonb", nullable: false),
                    item_count = table.Column<int>(type: "integer", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_bankserv_batches", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "bankserv_files",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    checksum = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    file_type = table.Column<int>(type: "integer", nullable: false),
                    processed_status = table.Column<int>(type: "integer", nullable: false),
                    file_name = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    file_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    evidence_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_bankserv_files", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "bankserv_items",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    batch_id = table.Column<Guid>(type: "uuid", nullable: false),
                    txn_match_key = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    external_reference = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(19,4)", nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    status = table.Column<int>(type: "integer", nullable: false),
                    payload_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_bankserv_items", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "bankserv_returns",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    item_id = table.Column<Guid>(type: "uuid", nullable: true),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: true),
                    reason_code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    reason_text = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    reason_category = table.Column<int>(type: "integer", nullable: false),
                    returned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    payload_json = table.Column<string>(type: "jsonb", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_bankserv_returns", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "bankserv_settlement_confirmations",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    settlement_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    payload_json = table.Column<string>(type: "jsonb", nullable: false),
                    settlement_reference = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_bankserv_settlement_confirmations", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_batches_tenant_id",
                table: "bankserv_batches",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_batches_tenant_id_file_id",
                table: "bankserv_batches",
                columns: new[] { "tenant_id", "file_id" });

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_files_tenant_id",
                table: "bankserv_files",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_files_tenant_id_checksum",
                table: "bankserv_files",
                columns: new[] { "tenant_id", "checksum" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_items_tenant_id",
                table: "bankserv_items",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_items_tenant_id_txn_match_key",
                table: "bankserv_items",
                columns: new[] { "tenant_id", "txn_match_key" });

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_returns_tenant_id",
                table: "bankserv_returns",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_returns_tenant_id_transaction_id",
                table: "bankserv_returns",
                columns: new[] { "tenant_id", "transaction_id" });

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_settlement_confirmations_tenant_id",
                table: "bankserv_settlement_confirmations",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_bankserv_settlement_confirmations_tenant_id_transaction_id",
                table: "bankserv_settlement_confirmations",
                columns: new[] { "tenant_id", "transaction_id" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "bankserv_batches");

            migrationBuilder.DropTable(
                name: "bankserv_files");

            migrationBuilder.DropTable(
                name: "bankserv_items");

            migrationBuilder.DropTable(
                name: "bankserv_returns");

            migrationBuilder.DropTable(
                name: "bankserv_settlement_confirmations");
        }
    }
}
