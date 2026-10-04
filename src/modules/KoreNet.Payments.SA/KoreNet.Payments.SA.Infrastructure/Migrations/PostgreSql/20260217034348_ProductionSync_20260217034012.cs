using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Payments.SA.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "payments_sa");

            migrationBuilder.CreateTable(
                name: "clearing_confirmations",
                schema: "payments_sa",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    clearing_rail = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    confirmation_reference = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    bankserv_action_code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    swift_ack_nak = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    confirmation_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    payload_json = table.Column<string>(type: "jsonb", nullable: false),
                    response_code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    response_message = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    is_successful = table.Column<bool>(type: "boolean", nullable: false),
                    settlement_cycle_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_clearing_confirmations", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "compliance_events",
                schema: "payments_sa",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_type = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    outcome = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    rule_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    rule_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    details = table.Column<string>(type: "character varying(4096)", maxLength: 4096, nullable: true),
                    risk_score = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    screening_provider = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    screening_reference = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    jurisdiction_code = table.Column<string>(type: "character varying(8)", maxLength: 8, nullable: true),
                    regulator_code = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    reviewed_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    override_reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    requires_escalation = table.Column<bool>(type: "boolean", nullable: false, defaultValue: false),
                    escalation_tier = table.Column<int>(type: "integer", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_compliance_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "idempotency_keys",
                schema: "payments_sa",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    message_id = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    business_key = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    consumer_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_idempotency_keys", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "outbox_messages",
                schema: "payments_sa",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_type = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    topic = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    payload = table.Column<string>(type: "jsonb", nullable: false),
                    correlation_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    kore_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    idempotency_key = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    dispatched_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    failed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false, defaultValue: "pending"),
                    retry_count = table.Column<int>(type: "integer", nullable: false, defaultValue: 0),
                    error_message = table.Column<string>(type: "character varying(2048)", maxLength: 2048, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_outbox_messages", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "transactions",
                schema: "payments_sa",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    uetr = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    uip = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    external_reference = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    transaction_type = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    visibility_state = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    hold_state = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(19,4)", nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    settlement_amount = table.Column<decimal>(type: "numeric(19,4)", nullable: true),
                    settlement_currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    debtor_account_number = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    debtor_branch_code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    debtor_bank_name = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    debtor_account_holder = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    creditor_account_number = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    creditor_branch_code = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    creditor_bank_name = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    creditor_account_holder = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    creditor_swift_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    clearing_rail = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    remittance_information = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    instruction_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    end_to_end_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    settlement_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    clearing_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    settlement_reference = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    bankserv_transaction_code = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    escalation_tier = table.Column<int>(type: "integer", nullable: false, defaultValue: 0),
                    escalation_reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_transactions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "visibility_state_log",
                schema: "payments_sa",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    previous_state = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    new_state = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    correlation_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    trigger_source = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_visibility_state_log", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_clearing_confirmations_reference",
                schema: "payments_sa",
                table: "clearing_confirmations",
                column: "confirmation_reference");

            migrationBuilder.CreateIndex(
                name: "ix_clearing_confirmations_tenant_id",
                schema: "payments_sa",
                table: "clearing_confirmations",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_clearing_confirmations_transaction_id",
                schema: "payments_sa",
                table: "clearing_confirmations",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "ix_compliance_events_tenant_id",
                schema: "payments_sa",
                table: "compliance_events",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_compliance_events_transaction_id",
                schema: "payments_sa",
                table: "compliance_events",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "ix_compliance_events_txn_type",
                schema: "payments_sa",
                table: "compliance_events",
                columns: new[] { "transaction_id", "event_type" });

            migrationBuilder.CreateIndex(
                name: "ix_idempotency_keys_expires_at",
                schema: "payments_sa",
                table: "idempotency_keys",
                column: "expires_at");

            migrationBuilder.CreateIndex(
                name: "ix_idempotency_keys_message_consumer",
                schema: "payments_sa",
                table: "idempotency_keys",
                columns: new[] { "message_id", "consumer_name" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_outbox_messages_idempotency_key",
                schema: "payments_sa",
                table: "outbox_messages",
                column: "idempotency_key",
                unique: true,
                filter: "idempotency_key IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "ix_outbox_messages_status",
                schema: "payments_sa",
                table: "outbox_messages",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "ix_outbox_messages_status_created",
                schema: "payments_sa",
                table: "outbox_messages",
                columns: new[] { "status", "created_at" });

            migrationBuilder.CreateIndex(
                name: "ix_outbox_messages_tenant_id",
                schema: "payments_sa",
                table: "outbox_messages",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_beneficiary_account",
                schema: "payments_sa",
                table: "transactions",
                column: "creditor_account_number");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_beneficiary_name",
                schema: "payments_sa",
                table: "transactions",
                column: "creditor_account_holder");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_external_reference",
                schema: "payments_sa",
                table: "transactions",
                column: "external_reference");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_kore_id",
                schema: "payments_sa",
                table: "transactions",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_transactions_status",
                schema: "payments_sa",
                table: "transactions",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_tenant_beneficiary",
                schema: "payments_sa",
                table: "transactions",
                columns: new[] { "tenant_id", "creditor_account_holder" });

            migrationBuilder.CreateIndex(
                name: "ix_transactions_tenant_created",
                schema: "payments_sa",
                table: "transactions",
                columns: new[] { "tenant_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "ix_transactions_tenant_id",
                schema: "payments_sa",
                table: "transactions",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_tenant_status",
                schema: "payments_sa",
                table: "transactions",
                columns: new[] { "tenant_id", "status" });

            migrationBuilder.CreateIndex(
                name: "ix_transactions_tenant_visibility",
                schema: "payments_sa",
                table: "transactions",
                columns: new[] { "tenant_id", "visibility_state" });

            migrationBuilder.CreateIndex(
                name: "ix_transactions_uetr",
                schema: "payments_sa",
                table: "transactions",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_uip",
                schema: "payments_sa",
                table: "transactions",
                column: "uip");

            migrationBuilder.CreateIndex(
                name: "ix_transactions_visibility_state",
                schema: "payments_sa",
                table: "transactions",
                column: "visibility_state");

            migrationBuilder.CreateIndex(
                name: "ix_visibility_state_log_tenant_id",
                schema: "payments_sa",
                table: "visibility_state_log",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_visibility_state_log_transaction_id",
                schema: "payments_sa",
                table: "visibility_state_log",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "ix_visibility_state_log_txn_created",
                schema: "payments_sa",
                table: "visibility_state_log",
                columns: new[] { "transaction_id", "created_at" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "clearing_confirmations",
                schema: "payments_sa");

            migrationBuilder.DropTable(
                name: "compliance_events",
                schema: "payments_sa");

            migrationBuilder.DropTable(
                name: "idempotency_keys",
                schema: "payments_sa");

            migrationBuilder.DropTable(
                name: "outbox_messages",
                schema: "payments_sa");

            migrationBuilder.DropTable(
                name: "transactions",
                schema: "payments_sa");

            migrationBuilder.DropTable(
                name: "visibility_state_log",
                schema: "payments_sa");
        }
    }
}
