using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreVault.CreditReconciliation.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "blockchain_transactions",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    tx_hash = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    currency = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    from_address = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    to_address = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    amount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    confirmations = table.Column<int>(type: "int", nullable: false),
                    is_credited = table.Column<bool>(type: "bit", nullable: false),
                    detected_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    credited_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    vault_id = table.Column<string>(type: "nvarchar(450)", nullable: true),
                    user_id = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    status = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    error_message = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    block_number = table.Column<long>(type: "bigint", nullable: false),
                    block_timestamp = table.Column<DateTime>(type: "datetime2", nullable: false),
                    contract_address = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    retry_count = table.Column<int>(type: "int", nullable: false),
                    last_retry_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_blockchain_transactions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "credit_audit",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    action = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    status = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    details = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    timestamp = table.Column<DateTime>(type: "datetime2", nullable: false),
                    user_id = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    vault_id = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    amount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: true),
                    currency = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    error_message = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    processing_time_ms = table.Column<int>(type: "int", nullable: false),
                    notification_channel = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    notification_sent = table.Column<bool>(type: "bit", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_credit_audit", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "reconciliation_reports",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    report_date = table.Column<DateTime>(type: "datetime2", nullable: false),
                    report_type = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    total_transactions_scanned = table.Column<int>(type: "int", nullable: false),
                    uncredited_transactions_found = table.Column<int>(type: "int", nullable: false),
                    successful_credits = table.Column<int>(type: "int", nullable: false),
                    failed_credits = table.Column<int>(type: "int", nullable: false),
                    total_amount_processed = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    report_data = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    sent_to_email = table.Column<bool>(type: "bit", nullable: false),
                    sent_to_dashboard = table.Column<bool>(type: "bit", nullable: false),
                    sent_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    status = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconciliation_reports", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "vault_balances",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    vault_id = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    currency = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    balance = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    pending_credits = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    pending_debits = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    last_updated = table.Column<DateTime>(type: "datetime2", nullable: false),
                    is_locked = table.Column<bool>(type: "bit", nullable: false),
                    lock_reason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    version = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_balances", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_blockchain_transactions_currency_is_credited",
                table: "blockchain_transactions",
                columns: new[] { "currency", "is_credited" });

            migrationBuilder.CreateIndex(
                name: "IX_blockchain_transactions_status",
                table: "blockchain_transactions",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_blockchain_transactions_to_address",
                table: "blockchain_transactions",
                column: "to_address");

            migrationBuilder.CreateIndex(
                name: "IX_blockchain_transactions_tx_hash",
                table: "blockchain_transactions",
                column: "tx_hash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_blockchain_transactions_vault_id",
                table: "blockchain_transactions",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_credit_audit_status_action",
                table: "credit_audit",
                columns: new[] { "status", "action" });

            migrationBuilder.CreateIndex(
                name: "IX_credit_audit_timestamp",
                table: "credit_audit",
                column: "timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_credit_audit_transaction_id",
                table: "credit_audit",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_reports_report_date",
                table: "reconciliation_reports",
                column: "report_date");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_reports_report_type",
                table: "reconciliation_reports",
                column: "report_type");

            migrationBuilder.CreateIndex(
                name: "IX_vault_balances_vault_id_currency",
                table: "vault_balances",
                columns: new[] { "vault_id", "currency" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "blockchain_transactions");

            migrationBuilder.DropTable(
                name: "credit_audit");

            migrationBuilder.DropTable(
                name: "reconciliation_reports");

            migrationBuilder.DropTable(
                name: "vault_balances");
        }
    }
}
