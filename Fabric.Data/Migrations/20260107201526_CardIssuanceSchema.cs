using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <inheritdoc />
    public partial class CardIssuanceSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "ops");

            migrationBuilder.EnsureSchema(
                name: "settlement");

            migrationBuilder.EnsureSchema(
                name: "card_issuance");

            migrationBuilder.EnsureSchema(
                name: "dashboard");

            migrationBuilder.AlterColumn<Guid>(
                name: "Id",
                table: "UccFilings",
                type: "uuid",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "text");

            migrationBuilder.AddColumn<string>(
                name: "HolderKoreId",
                table: "CardRecords",
                type: "text",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "approval_request",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    approval_request_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    case_id = table.Column<Guid>(type: "uuid", nullable: true),
                    freeze_id = table.Column<Guid>(type: "uuid", nullable: true),
                    approval_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    approval_reason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    requested_by_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    requested_by_user_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    requested_by_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    requested_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    current_step = table.Column<int>(type: "integer", nullable: false),
                    total_steps = table.Column<int>(type: "integer", nullable: false),
                    approval_chain_json = table.Column<string>(type: "jsonb", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expired = table.Column<bool>(type: "boolean", nullable: false),
                    expired_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    priority = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    context_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    context_json = table.Column<string>(type: "jsonb", nullable: true),
                    supporting_documents_json = table.Column<string>(type: "jsonb", nullable: true),
                    final_approver_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    final_approver_user_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    final_approver_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    final_approval_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    rejection_reason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    rejection_category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    can_resubmit = table.Column<bool>(type: "boolean", nullable: false),
                    resubmit_requirements_json = table.Column<string>(type: "jsonb", nullable: true),
                    conditions_json = table.Column<string>(type: "jsonb", nullable: true),
                    effective_from = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    effective_until = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    comments = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_approval_request", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "audit_events",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    entity_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    entity_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    action = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    details_json = table.Column<string>(type: "text", nullable: true),
                    timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "bank_profile",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    swift_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    country_code = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: true),
                    feed_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    feed_source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    feed_endpoint = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    feed_credentials_key_vault_ref = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    feed_polling_interval_minutes = table.Column<int>(type: "integer", nullable: false),
                    feed_timezone = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_provider_ack_minutes = table.Column<int>(type: "integer", nullable: false),
                    sla_bank_credit_minutes = table.Column<int>(type: "integer", nullable: false),
                    sla_statement_minutes = table.Column<int>(type: "integer", nullable: false),
                    sla_resolution_minutes = table.Column<int>(type: "integer", nullable: false),
                    correlation_order_json = table.Column<string>(type: "jsonb", nullable: true),
                    parsing_regex_json = table.Column<string>(type: "jsonb", nullable: true),
                    escalation_matrix_json = table.Column<string>(type: "jsonb", nullable: true),
                    circuit_breaker_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    circuit_breaker_failure_threshold = table.Column<int>(type: "integer", nullable: false),
                    circuit_breaker_recovery_timeout_seconds = table.Column<int>(type: "integer", nullable: false),
                    circuit_breaker_state = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    circuit_breaker_last_failure_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    circuit_breaker_failure_count = table.Column<int>(type: "integer", nullable: false),
                    max_transaction_amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    daily_limit = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    supported_currencies_json = table.Column<string>(type: "jsonb", nullable: true),
                    notification_channels_json = table.Column<string>(type: "jsonb", nullable: true),
                    contact_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    contact_phone = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    operations_hours_json = table.Column<string>(type: "jsonb", nullable: true),
                    holiday_calendar_json = table.Column<string>(type: "jsonb", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    deactivated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    deactivated_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_profile", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "card_stock_batches",
                schema: "card_issuance",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    scheme = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    product_tier = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    program_code = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    supplier = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    batch_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    quantity = table.Column<int>(type: "integer", nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    qc_passed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    locked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    depleted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    supplier_invoice_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    supplier_delivery_note = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    warehouse_location = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    bin_range = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    card_design_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    chip_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    contactless_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    dual_interface = table.Column<bool>(type: "boolean", nullable: false),
                    notes = table.Column<string>(type: "text", nullable: true),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_stock_batches", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "event_dedupe",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    dedupe_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    first_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    last_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    occurrence_count = table.Column<int>(type: "integer", nullable: false),
                    processed = table.Column<bool>(type: "boolean", nullable: false),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    processing_result = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    result_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    source_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    source_component = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_event_dedupe", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "event_inbox",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    event_version = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    timestamp_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    source_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    source_component = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    source_instance = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    state_hint = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    payload_json = table.Column<string>(type: "jsonb", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    idempotency_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    causation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    trace_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    span_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    processing_attempts = table.Column<int>(type: "integer", nullable: false),
                    last_attempt_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    next_retry_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    dead_lettered = table.Column<bool>(type: "boolean", nullable: false),
                    dead_lettered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    dead_letter_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_event_inbox", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "evidence_pack",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    evidence_pack_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    case_id = table.Column<Guid>(type: "uuid", nullable: true),
                    freeze_id = table.Column<Guid>(type: "uuid", nullable: true),
                    mismatch_id = table.Column<Guid>(type: "uuid", nullable: true),
                    pack_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    pack_description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    blob_container = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    blob_path = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    pack_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    pack_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    pack_format = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    document_count = table.Column<int>(type: "integer", nullable: false),
                    contents_manifest_json = table.Column<string>(type: "jsonb", nullable: true),
                    time_range_from = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    time_range_to = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_by_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    created_by_component = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    triggered_by_user = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    triggered_by_rule_id = table.Column<Guid>(type: "uuid", nullable: true),
                    retention_days = table.Column<int>(type: "integer", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    legal_hold = table.Column<bool>(type: "boolean", nullable: false),
                    legal_hold_applied_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    legal_hold_applied_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    legal_hold_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    required_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    authorized_users_json = table.Column<string>(type: "jsonb", nullable: true),
                    access_log_json = table.Column<string>(type: "jsonb", nullable: true),
                    blockchain_anchor_tx = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    blockchain_anchor_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_evidence_pack", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "limits_profiles",
                schema: "card_issuance",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    profile_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    profile_description = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    program_code = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    daily_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: false),
                    per_transaction_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: false),
                    weekly_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    monthly_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    annual_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    atm_allowed = table.Column<bool>(type: "boolean", nullable: false),
                    atm_daily_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    atm_per_transaction_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    atm_weekly_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    online_allowed = table.Column<bool>(type: "boolean", nullable: false),
                    online_daily_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    contactless_allowed = table.Column<bool>(type: "boolean", nullable: false),
                    contactless_per_transaction_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    contactless_daily_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    international_allowed = table.Column<bool>(type: "boolean", nullable: false),
                    international_daily_limit = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    mcc_allowlist_json = table.Column<string>(type: "jsonb", nullable: true),
                    mcc_blocklist_json = table.Column<string>(type: "jsonb", nullable: true),
                    merchant_allowlist_json = table.Column<string>(type: "jsonb", nullable: true),
                    merchant_blocklist_json = table.Column<string>(type: "jsonb", nullable: true),
                    geo_rules_json = table.Column<string>(type: "jsonb", nullable: true),
                    velocity_rules_json = table.Column<string>(type: "jsonb", nullable: true),
                    time_based_rules_json = table.Column<string>(type: "jsonb", nullable: true),
                    risk_rules_json = table.Column<string>(type: "jsonb", nullable: true),
                    is_default = table.Column<bool>(type: "boolean", nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    effective_from = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    effective_until = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_limits_profiles", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "notification_outbox",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    notification_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    case_id = table.Column<Guid>(type: "uuid", nullable: true),
                    approval_request_id = table.Column<Guid>(type: "uuid", nullable: true),
                    rule_execution_id = table.Column<Guid>(type: "uuid", nullable: true),
                    notification_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    channel = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    recipient = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    recipient_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    recipient_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subject = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    body = table.Column<string>(type: "text", nullable: false),
                    body_format = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    template_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    template_data_json = table.Column<string>(type: "jsonb", nullable: true),
                    priority = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    scheduled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    delivered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    read_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    failed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    failure_reason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    max_retries = table.Column<int>(type: "integer", nullable: false),
                    next_retry_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    external_message_id = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    external_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    external_response_json = table.Column<string>(type: "jsonb", nullable: true),
                    attachments_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_notification_outbox", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "payment",
                schema: "settlement",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    rail = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(20,2)", precision: 20, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    visibility_state = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    is_frozen = table.Column<bool>(type: "boolean", nullable: false),
                    frozen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    freeze_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    instruction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    end_to_end_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    fedwire_ref = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sender_institution = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    receiver_institution = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    sender_account_ref = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    receiver_account_ref = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    source_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    target_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "payment_status_view",
                schema: "settlement",
                columns: table => new
                {
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    visibility_state = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    is_frozen = table.Column<bool>(type: "boolean", nullable: false),
                    rail = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(20,2)", precision: 20, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    sender_institution = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    receiver_institution = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    last_evidence_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_evidence_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    active_trigger_count = table.Column<int>(type: "integer", nullable: false),
                    open_escalation_count = table.Column<int>(type: "integer", nullable: false),
                    settlement_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    latest_ack_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    customer_visible = table.Column<bool>(type: "boolean", nullable: false),
                    funds_available = table.Column<bool>(type: "boolean", nullable: false),
                    hold_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    refreshed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment_status_view", x => x.payment_id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_rule",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    rule_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    rule_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    rule_description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    rule_category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    rule_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    trigger_event_types_json = table.Column<string>(type: "jsonb", nullable: false),
                    condition_expression = table.Column<string>(type: "text", nullable: false),
                    condition_parameters_json = table.Column<string>(type: "jsonb", nullable: true),
                    action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    action_parameters_json = table.Column<string>(type: "jsonb", nullable: true),
                    target_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    priority = table.Column<int>(type: "integer", nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    bank_codes_json = table.Column<string>(type: "jsonb", nullable: true),
                    provider_ids_json = table.Column<string>(type: "jsonb", nullable: true),
                    min_amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    max_amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    currencies_json = table.Column<string>(type: "jsonb", nullable: true),
                    cooldown_seconds = table.Column<int>(type: "integer", nullable: true),
                    max_executions_per_hour = table.Column<int>(type: "integer", nullable: true),
                    dedupe_window_seconds = table.Column<int>(type: "integer", nullable: true),
                    requires_approval = table.Column<bool>(type: "boolean", nullable: false),
                    approval_roles_json = table.Column<string>(type: "jsonb", nullable: true),
                    notification_channels_json = table.Column<string>(type: "jsonb", nullable: true),
                    notification_template = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    is_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    enabled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    disabled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    disabled_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    effective_from = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    effective_until = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    execution_count = table.Column<long>(type: "bigint", nullable: false),
                    last_executed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_execution_result = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_rule", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "transaction_case",
                schema: "dashboard",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    bank = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    channel = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ledger_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ack_status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    ack_types_seen = table.Column<string[]>(type: "text[]", nullable: true),
                    tier = table.Column<int>(type: "integer", nullable: false),
                    tier_entered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_deadline_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    materiality = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    risk_flags = table.Column<string[]>(type: "text[]", nullable: true),
                    next_action = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    owner = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    last_contact_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_response_classification = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    evidence_pack_uris = table.Column<string[]>(type: "text[]", nullable: true),
                    audit_hash_manifest_uri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_transaction_case", x => x.id);
                    table.UniqueConstraint("AK_transaction_case_kore_id", x => x.kore_id);
                });

            migrationBuilder.CreateTable(
                name: "txn_state",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    state_entered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    state_exited_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    provider_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    provider_reference = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    bank_reference = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    trn = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    source_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    sla_deadline_provider_ack = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_deadline_bank_credit = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_deadline_statement = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_deadline_resolution = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breach_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_breached_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    freeze_id = table.Column<Guid>(type: "uuid", nullable: true),
                    kill_switch_id = table.Column<Guid>(type: "uuid", nullable: true),
                    case_id = table.Column<Guid>(type: "uuid", nullable: true),
                    mismatch_id = table.Column<Guid>(type: "uuid", nullable: true),
                    evidence_pack_id = table.Column<Guid>(type: "uuid", nullable: true),
                    last_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    last_event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    last_event_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    transition_count = table.Column<int>(type: "integer", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_txn_state", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "approval_step",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    approval_request_id = table.Column<Guid>(type: "uuid", nullable: false),
                    step_number = table.Column<int>(type: "integer", nullable: false),
                    required_role = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    required_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    approver_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approver_user_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    approver_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    decision = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    comments = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    delegation_from_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    delegation_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    skipped = table.Column<bool>(type: "boolean", nullable: false),
                    skip_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    reminder_sent = table.Column<bool>(type: "boolean", nullable: false),
                    reminder_sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reminder_count = table.Column<int>(type: "integer", nullable: false),
                    escalated = table.Column<bool>(type: "boolean", nullable: false),
                    escalated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalated_to_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_approval_step", x => x.id);
                    table.ForeignKey(
                        name: "FK_approval_step_approval_request_approval_request_id",
                        column: x => x.approval_request_id,
                        principalSchema: "ops",
                        principalTable: "approval_request",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "bank_feed_cursor",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    bank_profile_id = table.Column<Guid>(type: "uuid", nullable: false),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    account_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    feed_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    last_statement_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_statement_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    last_transaction_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_transaction_reference = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    last_closing_balance = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    last_closing_balance_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    cursor_position = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    cursor_metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    last_poll_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    last_poll_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    last_poll_error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    last_successful_poll_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    consecutive_failures = table.Column<int>(type: "integer", nullable: false),
                    total_statements_processed = table.Column<long>(type: "bigint", nullable: false),
                    total_transactions_processed = table.Column<long>(type: "bigint", nullable: false),
                    next_poll_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    is_paused = table.Column<bool>(type: "boolean", nullable: false),
                    paused_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    paused_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_feed_cursor", x => x.id);
                    table.ForeignKey(
                        name: "FK_bank_feed_cursor_bank_profile_bank_profile_id",
                        column: x => x.bank_profile_id,
                        principalSchema: "ops",
                        principalTable: "bank_profile",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "bank_ack",
                schema: "settlement",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    bank_role = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    ack_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    ack_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ack_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    raw_payload_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    message_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    reason_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    reason_description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_ack", x => x.id);
                    table.ForeignKey(
                        name: "FK_bank_ack_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "settlement",
                        principalTable: "payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "payment_state_transition",
                schema: "settlement",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    from_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    to_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    trigger = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    actor = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    evidence_refs = table.Column<string>(type: "jsonb", nullable: true),
                    reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    actor_ip = table.Column<string>(type: "character varying(45)", maxLength: 45, nullable: true),
                    actor_user_agent = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    lick_signature_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment_state_transition", x => x.id);
                    table.ForeignKey(
                        name: "FK_payment_state_transition_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "settlement",
                        principalTable: "payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "post_settlement_trigger",
                schema: "settlement",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: true),
                    trigger_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    armed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    fired_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    payload = table.Column<string>(type: "jsonb", nullable: true),
                    lick_verified = table.Column<bool>(type: "boolean", nullable: false),
                    lick_signature_id = table.Column<Guid>(type: "uuid", nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_settlement_trigger", x => x.id);
                    table.ForeignKey(
                        name: "FK_post_settlement_trigger_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "settlement",
                        principalTable: "payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "posting_visibility",
                schema: "settlement",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    is_customer_visible = table.Column<bool>(type: "boolean", nullable: false),
                    available_balance_indicated = table.Column<bool>(type: "boolean", nullable: false),
                    last_checked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    hold_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    hold_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    hold_release_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ops_ticket = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    statement_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    statement_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_posting_visibility", x => x.id);
                    table.ForeignKey(
                        name: "FK_posting_visibility_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "settlement",
                        principalTable: "payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "settlement_confirmation",
                schema: "settlement",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    clearing_system = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    clearing_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    raw_payload_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    source = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    settlement_amount = table.Column<decimal>(type: "numeric(20,2)", precision: 20, scale: 2, nullable: true),
                    settlement_currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    exchange_rate = table.Column<decimal>(type: "numeric(18,8)", precision: 18, scale: 8, nullable: true),
                    fees = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_confirmation", x => x.id);
                    table.ForeignKey(
                        name: "FK_settlement_confirmation_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "settlement",
                        principalTable: "payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "escalation_event",
                schema: "dashboard",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    tier = table.Column<int>(type: "integer", nullable: false),
                    action = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    outcome = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    artifact_uri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_escalation_event", x => x.id);
                    table.ForeignKey(
                        name: "FK_escalation_event_transaction_case_kore_id",
                        column: x => x.kore_id,
                        principalSchema: "dashboard",
                        principalTable: "transaction_case",
                        principalColumn: "kore_id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "escalation_record",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    escalation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    txn_state_id = table.Column<Guid>(type: "uuid", nullable: true),
                    case_id = table.Column<Guid>(type: "uuid", nullable: true),
                    escalation_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    escalation_reason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    escalation_category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_level = table.Column<int>(type: "integer", nullable: false),
                    new_level = table.Column<int>(type: "integer", nullable: false),
                    escalated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    escalated_by_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalated_by_component = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalated_by_user = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalated_by_rule_id = table.Column<Guid>(type: "uuid", nullable: true),
                    escalated_by_rule_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    trigger_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    trigger_event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    previous_assignee_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    previous_assignee_team = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    new_assignee_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    new_assignee_team = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    previous_priority = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    new_priority = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    previous_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    new_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breach_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_breach_duration_ms = table.Column<long>(type: "bigint", nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    provider_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    notifications_sent_json = table.Column<string>(type: "jsonb", nullable: true),
                    actions_taken_json = table.Column<string>(type: "jsonb", nullable: true),
                    resolved = table.Column<bool>(type: "boolean", nullable: false),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolution_summary = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    escalation_duration_ms = table.Column<long>(type: "bigint", nullable: true),
                    context_snapshot_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_escalation_record", x => x.id);
                    table.ForeignKey(
                        name: "FK_escalation_record_txn_state_txn_state_id",
                        column: x => x.txn_state_id,
                        principalSchema: "ops",
                        principalTable: "txn_state",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_rule_execution",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    rule_id = table.Column<Guid>(type: "uuid", nullable: false),
                    rule_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    rule_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    txn_state_id = table.Column<Guid>(type: "uuid", nullable: true),
                    trigger_event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    trigger_event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    evaluated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    condition_met = table.Column<bool>(type: "boolean", nullable: false),
                    condition_evaluation_json = table.Column<string>(type: "jsonb", nullable: true),
                    action_executed = table.Column<bool>(type: "boolean", nullable: false),
                    action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    action_result = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    action_output_json = table.Column<string>(type: "jsonb", nullable: true),
                    action_error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    action_executed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    action_duration_ms = table.Column<long>(type: "bigint", nullable: true),
                    suppressed = table.Column<bool>(type: "boolean", nullable: false),
                    suppression_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    cooldown_active = table.Column<bool>(type: "boolean", nullable: false),
                    cooldown_expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    dedupe_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    dedupe_hit = table.Column<bool>(type: "boolean", nullable: false),
                    created_case_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_freeze_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_approval_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_evidence_pack_id = table.Column<Guid>(type: "uuid", nullable: true),
                    notifications_sent_json = table.Column<string>(type: "jsonb", nullable: true),
                    logic_app_run_id = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    execution_context_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_rule_execution", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_rule_execution_sentinel_rule_rule_id",
                        column: x => x.rule_id,
                        principalSchema: "ops",
                        principalTable: "sentinel_rule",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_sentinel_rule_execution_txn_state_txn_state_id",
                        column: x => x.txn_state_id,
                        principalSchema: "ops",
                        principalTable: "txn_state",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "txn_state_history",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    txn_state_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    from_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    to_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    trigger_event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    trigger_event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    transition_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    transition_duration_ms = table.Column<long>(type: "bigint", nullable: true),
                    is_valid_transition = table.Column<bool>(type: "boolean", nullable: false),
                    rejection_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    sla_status_at_transition = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    escalation_level_at_transition = table.Column<int>(type: "integer", nullable: false),
                    triggered_by_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    triggered_by_component = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    triggered_by_user = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    rule_id = table.Column<Guid>(type: "uuid", nullable: true),
                    rule_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    snapshot_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_txn_state_history", x => x.id);
                    table.ForeignKey(
                        name: "FK_txn_state_history_txn_state_txn_state_id",
                        column: x => x.txn_state_id,
                        principalSchema: "ops",
                        principalTable: "txn_state",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "approval_audit_hash",
                schema: "ops",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    approval_request_id = table.Column<Guid>(type: "uuid", nullable: false),
                    approval_step_id = table.Column<Guid>(type: "uuid", nullable: true),
                    sequence_number = table.Column<int>(type: "integer", nullable: false),
                    action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    action_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    actor_user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    actor_user_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    actor_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    data_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    previous_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    chain_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    data_snapshot_json = table.Column<string>(type: "jsonb", nullable: true),
                    signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    signature_algorithm = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    certificate_thumbprint = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    blockchain_anchor_tx = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    blockchain_anchor_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verified = table.Column<bool>(type: "boolean", nullable: false),
                    verified_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verification_result = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_approval_audit_hash", x => x.id);
                    table.ForeignKey(
                        name: "FK_approval_audit_hash_approval_request_approval_request_id",
                        column: x => x.approval_request_id,
                        principalSchema: "ops",
                        principalTable: "approval_request",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_approval_audit_hash_approval_step_approval_step_id",
                        column: x => x.approval_step_id,
                        principalSchema: "ops",
                        principalTable: "approval_step",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "post_settlement_escalation",
                schema: "settlement",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    level = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    channel = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    recipient = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    message_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    subject = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false),
                    trigger_id = table.Column<Guid>(type: "uuid", nullable: true),
                    external_ticket_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    acked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    acked_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    closed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    closed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_settlement_escalation", x => x.id);
                    table.ForeignKey(
                        name: "FK_post_settlement_escalation_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "settlement",
                        principalTable: "payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_post_settlement_escalation_post_settlement_trigger_trigger_~",
                        column: x => x.trigger_id,
                        principalSchema: "settlement",
                        principalTable: "post_settlement_trigger",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "card_issuance_audit_events",
                schema: "card_issuance",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    subject_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    subject_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    causation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    payload_json = table.Column<string>(type: "jsonb", nullable: false),
                    previous_state_json = table.Column<string>(type: "jsonb", nullable: true),
                    new_state_json = table.Column<string>(type: "jsonb", nullable: true),
                    actor_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    actor_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    actor_ip_address = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    actor_user_agent = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    lick_signature_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    lick_variant = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_trace_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    krpt_route = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    idempotency_key = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    program_code = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    issued_card_id = table.Column<long>(type: "bigint", nullable: true),
                    risk_score = table.Column<int>(type: "integer", nullable: true),
                    risk_factors_json = table.Column<string>(type: "jsonb", nullable: true),
                    compliance_flags_json = table.Column<string>(type: "jsonb", nullable: true),
                    blockchain_anchor_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    blockchain_anchor_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    blockchain_network = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_issuance_audit_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "card_stock_items",
                schema: "card_issuance",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    batch_id = table.Column<long>(type: "bigint", nullable: false),
                    physical_serial_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    chip_uid = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    reserved_for_tenant_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reserved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    personalized_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    shipped_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    destroyed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    issued_card_id = table.Column<long>(type: "bigint", nullable: true),
                    personalization_job_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    shipping_tracking_ref = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    shipping_carrier = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    shipping_address_encrypted = table.Column<string>(type: "text", nullable: true),
                    destruction_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    destruction_certificate_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    qc_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    qc_notes = table.Column<string>(type: "text", nullable: true),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_stock_items", x => x.id);
                    table.ForeignKey(
                        name: "FK_card_stock_items_card_stock_batches_batch_id",
                        column: x => x.batch_id,
                        principalSchema: "card_issuance",
                        principalTable: "card_stock_batches",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "issued_cards",
                schema: "card_issuance",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    external_card_id = table.Column<Guid>(type: "uuid", nullable: false),
                    program_code = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    processor_card_ref = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    masked_pan = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    expiry_mmyy = table.Column<string>(type: "character varying(4)", maxLength: 4, nullable: false),
                    scheme = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    product_tier = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    card_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    lifecycle_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    activation_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    cvv_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    pin_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    mirror_group_id = table.Column<Guid>(type: "uuid", nullable: true),
                    cardholder_name_encrypted = table.Column<string>(type: "text", nullable: true),
                    cardholder_kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    billing_address_encrypted = table.Column<string>(type: "text", nullable: true),
                    shipping_address_encrypted = table.Column<string>(type: "text", nullable: true),
                    card_stock_item_id = table.Column<long>(type: "bigint", nullable: true),
                    limits_profile_id = table.Column<long>(type: "bigint", nullable: true),
                    replacement_for_card_id = table.Column<long>(type: "bigint", nullable: true),
                    replacement_reason = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    last_transaction_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_authorization_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    fraud_block_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    fraud_block_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    closure_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    closure_requested_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    suspended_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    closed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_issued_cards", x => x.id);
                    table.ForeignKey(
                        name: "FK_issued_cards_card_stock_items_card_stock_item_id",
                        column: x => x.card_stock_item_id,
                        principalSchema: "card_issuance",
                        principalTable: "card_stock_items",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_issued_cards_issued_cards_replacement_for_card_id",
                        column: x => x.replacement_for_card_id,
                        principalSchema: "card_issuance",
                        principalTable: "issued_cards",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_issued_cards_limits_profiles_limits_profile_id",
                        column: x => x.limits_profile_id,
                        principalSchema: "card_issuance",
                        principalTable: "limits_profiles",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "vault_instrument_bindings",
                schema: "card_issuance",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    instrument_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    issued_card_id = table.Column<long>(type: "bigint", nullable: false),
                    binding_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    spending_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    limits_profile_id = table.Column<long>(type: "bigint", nullable: true),
                    liquidity_direction = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    lick_signature_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    lick_variant = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    authorized_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    authorization_notes = table.Column<string>(type: "text", nullable: true),
                    dampening_window_ends_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    freeze_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    freeze_initiated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    frozen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    unbound_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    unbind_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    sentinel_alert_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    risk_score = table.Column<int>(type: "integer", nullable: true),
                    last_risk_assessment_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    auto_topup_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    auto_topup_threshold = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    auto_topup_amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    auto_topup_currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_instrument_bindings", x => x.id);
                    table.ForeignKey(
                        name: "FK_vault_instrument_bindings_issued_cards_issued_card_id",
                        column: x => x.issued_card_id,
                        principalSchema: "card_issuance",
                        principalTable: "issued_cards",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_vault_instrument_bindings_limits_profiles_limits_profile_id",
                        column: x => x.limits_profile_id,
                        principalSchema: "card_issuance",
                        principalTable: "limits_profiles",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "virtual_card_mirrors",
                schema: "card_issuance",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    mirror_group_id = table.Column<Guid>(type: "uuid", nullable: false),
                    issued_card_id = table.Column<long>(type: "bigint", nullable: false),
                    virtual_token_ref = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    device_account_number = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    wallet_provisioning_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    mirror_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    token_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    wallet_provider = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    wallet_account_id = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    device_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    device_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    device_id = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    device_id_encrypted = table.Column<string>(type: "text", nullable: true),
                    token_requestor_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    token_reference_id = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    token_expiry_mmyy = table.Column<string>(type: "character varying(4)", maxLength: 4, nullable: true),
                    last_four_dpan = table.Column<string>(type: "character varying(4)", maxLength: 4, nullable: true),
                    provisioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    suspended_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    deactivated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    suspension_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    deactivation_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_virtual_card_mirrors", x => x.id);
                    table.ForeignKey(
                        name: "FK_virtual_card_mirrors_issued_cards_issued_card_id",
                        column: x => x.issued_card_id,
                        principalSchema: "card_issuance",
                        principalTable: "issued_cards",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_approval_audit_hash_action_timestamp",
                schema: "ops",
                table: "approval_audit_hash",
                column: "action_timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_approval_audit_hash_approval_request_id",
                schema: "ops",
                table: "approval_audit_hash",
                column: "approval_request_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_audit_hash_approval_request_id_sequence_number",
                schema: "ops",
                table: "approval_audit_hash",
                columns: new[] { "approval_request_id", "sequence_number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_approval_audit_hash_approval_step_id",
                schema: "ops",
                table: "approval_audit_hash",
                column: "approval_step_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_audit_hash_blockchain_anchor_tx",
                schema: "ops",
                table: "approval_audit_hash",
                column: "blockchain_anchor_tx");

            migrationBuilder.CreateIndex(
                name: "IX_approval_audit_hash_chain_hash",
                schema: "ops",
                table: "approval_audit_hash",
                column: "chain_hash");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_approval_request_id",
                schema: "ops",
                table: "approval_request",
                column: "approval_request_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_approval_type",
                schema: "ops",
                table: "approval_request",
                column: "approval_type");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_approval_type_status",
                schema: "ops",
                table: "approval_request",
                columns: new[] { "approval_type", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_case_id",
                schema: "ops",
                table: "approval_request",
                column: "case_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_correlation_id",
                schema: "ops",
                table: "approval_request",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_expires_at",
                schema: "ops",
                table: "approval_request",
                column: "expires_at");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_freeze_id",
                schema: "ops",
                table: "approval_request",
                column: "freeze_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_kore_id",
                schema: "ops",
                table: "approval_request",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_priority",
                schema: "ops",
                table: "approval_request",
                column: "priority");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_requested_at",
                schema: "ops",
                table: "approval_request",
                column: "requested_at");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_requested_by_user_id",
                schema: "ops",
                table: "approval_request",
                column: "requested_by_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_status",
                schema: "ops",
                table: "approval_request",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_status_expires_at",
                schema: "ops",
                table: "approval_request",
                columns: new[] { "status", "expires_at" });

            migrationBuilder.CreateIndex(
                name: "IX_approval_request_transaction_id",
                schema: "ops",
                table: "approval_request",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_step_approval_request_id",
                schema: "ops",
                table: "approval_step",
                column: "approval_request_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_step_approval_request_id_step_number",
                schema: "ops",
                table: "approval_step",
                columns: new[] { "approval_request_id", "step_number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_approval_step_approver_user_id",
                schema: "ops",
                table: "approval_step",
                column: "approver_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_approval_step_processed_at",
                schema: "ops",
                table: "approval_step",
                column: "processed_at");

            migrationBuilder.CreateIndex(
                name: "IX_approval_step_required_role",
                schema: "ops",
                table: "approval_step",
                column: "required_role");

            migrationBuilder.CreateIndex(
                name: "IX_approval_step_required_role_status",
                schema: "ops",
                table: "approval_step",
                columns: new[] { "required_role", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_approval_step_status",
                schema: "ops",
                table: "approval_step",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_bank_ack_ack_at",
                schema: "settlement",
                table: "bank_ack",
                column: "ack_at");

            migrationBuilder.CreateIndex(
                name: "IX_bank_ack_ack_ref",
                schema: "settlement",
                table: "bank_ack",
                column: "ack_ref");

            migrationBuilder.CreateIndex(
                name: "IX_bank_ack_ack_status",
                schema: "settlement",
                table: "bank_ack",
                column: "ack_status");

            migrationBuilder.CreateIndex(
                name: "IX_bank_ack_payment_id_ack_status",
                schema: "settlement",
                table: "bank_ack",
                columns: new[] { "payment_id", "ack_status" });

            migrationBuilder.CreateIndex(
                name: "IX_bank_ack_payment_id_bank_role",
                schema: "settlement",
                table: "bank_ack",
                columns: new[] { "payment_id", "bank_role" });

            migrationBuilder.CreateIndex(
                name: "IX_bank_feed_cursor_account_number",
                schema: "ops",
                table: "bank_feed_cursor",
                column: "account_number");

            migrationBuilder.CreateIndex(
                name: "IX_bank_feed_cursor_bank_code",
                schema: "ops",
                table: "bank_feed_cursor",
                column: "bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_bank_feed_cursor_bank_code_account_number",
                schema: "ops",
                table: "bank_feed_cursor",
                columns: new[] { "bank_code", "account_number" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_bank_feed_cursor_bank_profile_id",
                schema: "ops",
                table: "bank_feed_cursor",
                column: "bank_profile_id");

            migrationBuilder.CreateIndex(
                name: "IX_bank_feed_cursor_bank_profile_id_account_number",
                schema: "ops",
                table: "bank_feed_cursor",
                columns: new[] { "bank_profile_id", "account_number" });

            migrationBuilder.CreateIndex(
                name: "IX_bank_feed_cursor_is_paused",
                schema: "ops",
                table: "bank_feed_cursor",
                column: "is_paused");

            migrationBuilder.CreateIndex(
                name: "IX_bank_feed_cursor_last_poll_at",
                schema: "ops",
                table: "bank_feed_cursor",
                column: "last_poll_at");

            migrationBuilder.CreateIndex(
                name: "IX_bank_profile_bank_code",
                schema: "ops",
                table: "bank_profile",
                column: "bank_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_bank_profile_bank_code_is_active",
                schema: "ops",
                table: "bank_profile",
                columns: new[] { "bank_code", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_bank_profile_feed_type",
                schema: "ops",
                table: "bank_profile",
                column: "feed_type");

            migrationBuilder.CreateIndex(
                name: "IX_bank_profile_is_active",
                schema: "ops",
                table: "bank_profile",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_bank_profile_swift_bic",
                schema: "ops",
                table: "bank_profile",
                column: "swift_bic");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_actor_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "actor_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_correlation_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_created_at",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_event_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "event_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_event_type",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_event_type_created_at",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                columns: new[] { "event_type", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_idempotency_key",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "idempotency_key");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_issued_card_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "issued_card_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_issued_card_id_event_type",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                columns: new[] { "issued_card_id", "event_type" });

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_program_code",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "program_code");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_program_code_event_type",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                columns: new[] { "program_code", "event_type" });

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_subject_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "subject_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_subject_type",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "subject_type");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_subject_type_subject_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                columns: new[] { "subject_type", "subject_id" });

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_subject_type_subject_id_created_~",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                columns: new[] { "subject_type", "subject_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_vault_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_issuance_audit_events_vault_id_event_type",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                columns: new[] { "vault_id", "event_type" });

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_batch_ref",
                schema: "card_issuance",
                table: "card_stock_batches",
                column: "batch_ref",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_created_at",
                schema: "card_issuance",
                table: "card_stock_batches",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_product_tier",
                schema: "card_issuance",
                table: "card_stock_batches",
                column: "product_tier");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_program_code",
                schema: "card_issuance",
                table: "card_stock_batches",
                column: "program_code");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_program_code_status",
                schema: "card_issuance",
                table: "card_stock_batches",
                columns: new[] { "program_code", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_scheme",
                schema: "card_issuance",
                table: "card_stock_batches",
                column: "scheme");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_scheme_product_tier_status",
                schema: "card_issuance",
                table: "card_stock_batches",
                columns: new[] { "scheme", "product_tier", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_status",
                schema: "card_issuance",
                table: "card_stock_batches",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_batches_supplier",
                schema: "card_issuance",
                table: "card_stock_batches",
                column: "supplier");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_batch_id",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "batch_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_batch_id_status",
                schema: "card_issuance",
                table: "card_stock_items",
                columns: new[] { "batch_id", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_chip_uid",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "chip_uid");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_created_at",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_issued_card_id",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "issued_card_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_physical_serial_ref",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "physical_serial_ref");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_reserved_for_tenant_id",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "reserved_for_tenant_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_status",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_card_stock_items_status_reserved_for_tenant_id",
                schema: "card_issuance",
                table: "card_stock_items",
                columns: new[] { "status", "reserved_for_tenant_id" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_action",
                schema: "dashboard",
                table: "escalation_event",
                column: "action");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_action_outcome",
                schema: "dashboard",
                table: "escalation_event",
                columns: new[] { "action", "outcome" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_created_at",
                schema: "dashboard",
                table: "escalation_event",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_event_id",
                schema: "dashboard",
                table: "escalation_event",
                column: "event_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_kore_id",
                schema: "dashboard",
                table: "escalation_event",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_kore_id_timestamp",
                schema: "dashboard",
                table: "escalation_event",
                columns: new[] { "kore_id", "timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_outcome",
                schema: "dashboard",
                table: "escalation_event",
                column: "outcome");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_tier",
                schema: "dashboard",
                table: "escalation_event",
                column: "tier");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_tier_timestamp",
                schema: "dashboard",
                table: "escalation_event",
                columns: new[] { "tier", "timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_event_timestamp",
                schema: "dashboard",
                table: "escalation_event",
                column: "timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_bank_code",
                schema: "ops",
                table: "escalation_record",
                column: "bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_case_id",
                schema: "ops",
                table: "escalation_record",
                column: "case_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_correlation_id",
                schema: "ops",
                table: "escalation_record",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_escalated_at",
                schema: "ops",
                table: "escalation_record",
                column: "escalated_at");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_escalation_category",
                schema: "ops",
                table: "escalation_record",
                column: "escalation_category");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_escalation_id",
                schema: "ops",
                table: "escalation_record",
                column: "escalation_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_escalation_type",
                schema: "ops",
                table: "escalation_record",
                column: "escalation_type");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_escalation_type_escalated_at",
                schema: "ops",
                table: "escalation_record",
                columns: new[] { "escalation_type", "escalated_at" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_kore_id",
                schema: "ops",
                table: "escalation_record",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_new_level",
                schema: "ops",
                table: "escalation_record",
                column: "new_level");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_new_level_resolved",
                schema: "ops",
                table: "escalation_record",
                columns: new[] { "new_level", "resolved" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_provider_id",
                schema: "ops",
                table: "escalation_record",
                column: "provider_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_resolved",
                schema: "ops",
                table: "escalation_record",
                column: "resolved");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_resolved_escalated_at",
                schema: "ops",
                table: "escalation_record",
                columns: new[] { "resolved", "escalated_at" });

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_sla_breached",
                schema: "ops",
                table: "escalation_record",
                column: "sla_breached");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_record_txn_state_id",
                schema: "ops",
                table: "escalation_record",
                column: "txn_state_id");

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_dedupe_hash",
                schema: "ops",
                table: "event_dedupe",
                column: "dedupe_hash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_event_id",
                schema: "ops",
                table: "event_dedupe",
                column: "event_id");

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_event_type_kore_id_correlation_id",
                schema: "ops",
                table: "event_dedupe",
                columns: new[] { "event_type", "kore_id", "correlation_id" });

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_expires_at",
                schema: "ops",
                table: "event_dedupe",
                column: "expires_at");

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_first_seen_at",
                schema: "ops",
                table: "event_dedupe",
                column: "first_seen_at");

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_idempotency_key",
                schema: "ops",
                table: "event_dedupe",
                column: "idempotency_key");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_correlation_id",
                schema: "ops",
                table: "event_inbox",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_dead_lettered",
                schema: "ops",
                table: "event_inbox",
                column: "dead_lettered");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_event_id",
                schema: "ops",
                table: "event_inbox",
                column: "event_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_event_type",
                schema: "ops",
                table: "event_inbox",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_event_type_kore_id",
                schema: "ops",
                table: "event_inbox",
                columns: new[] { "event_type", "kore_id" });

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_idempotency_key",
                schema: "ops",
                table: "event_inbox",
                column: "idempotency_key");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_kore_id",
                schema: "ops",
                table: "event_inbox",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_kore_id_received_at",
                schema: "ops",
                table: "event_inbox",
                columns: new[] { "kore_id", "received_at" });

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_next_retry_at",
                schema: "ops",
                table: "event_inbox",
                column: "next_retry_at");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_processed_at",
                schema: "ops",
                table: "event_inbox",
                column: "processed_at");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_received_at",
                schema: "ops",
                table: "event_inbox",
                column: "received_at");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_status",
                schema: "ops",
                table: "event_inbox",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_event_inbox_status_next_retry_at",
                schema: "ops",
                table: "event_inbox",
                columns: new[] { "status", "next_retry_at" });

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_blockchain_anchor_tx",
                schema: "ops",
                table: "evidence_pack",
                column: "blockchain_anchor_tx");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_case_id",
                schema: "ops",
                table: "evidence_pack",
                column: "case_id");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_correlation_id",
                schema: "ops",
                table: "evidence_pack",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_created_at",
                schema: "ops",
                table: "evidence_pack",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_evidence_pack_id",
                schema: "ops",
                table: "evidence_pack",
                column: "evidence_pack_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_expires_at",
                schema: "ops",
                table: "evidence_pack",
                column: "expires_at");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_freeze_id",
                schema: "ops",
                table: "evidence_pack",
                column: "freeze_id");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_kore_id",
                schema: "ops",
                table: "evidence_pack",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_legal_hold",
                schema: "ops",
                table: "evidence_pack",
                column: "legal_hold");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_mismatch_id",
                schema: "ops",
                table: "evidence_pack",
                column: "mismatch_id");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_pack_hash",
                schema: "ops",
                table: "evidence_pack",
                column: "pack_hash");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_pack_type",
                schema: "ops",
                table: "evidence_pack",
                column: "pack_type");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_pack_type_created_at",
                schema: "ops",
                table: "evidence_pack",
                columns: new[] { "pack_type", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_evidence_pack_transaction_id",
                schema: "ops",
                table: "evidence_pack",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_activated_at",
                schema: "card_issuance",
                table: "issued_cards",
                column: "activated_at");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_activation_status",
                schema: "card_issuance",
                table: "issued_cards",
                column: "activation_status");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_card_stock_item_id",
                schema: "card_issuance",
                table: "issued_cards",
                column: "card_stock_item_id");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_card_type",
                schema: "card_issuance",
                table: "issued_cards",
                column: "card_type");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_cardholder_kore_id",
                schema: "card_issuance",
                table: "issued_cards",
                column: "cardholder_kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_cardholder_kore_id_lifecycle_status",
                schema: "card_issuance",
                table: "issued_cards",
                columns: new[] { "cardholder_kore_id", "lifecycle_status" });

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_created_at",
                schema: "card_issuance",
                table: "issued_cards",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_external_card_id",
                schema: "card_issuance",
                table: "issued_cards",
                column: "external_card_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_lifecycle_status",
                schema: "card_issuance",
                table: "issued_cards",
                column: "lifecycle_status");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_lifecycle_status_activation_status",
                schema: "card_issuance",
                table: "issued_cards",
                columns: new[] { "lifecycle_status", "activation_status" });

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_limits_profile_id",
                schema: "card_issuance",
                table: "issued_cards",
                column: "limits_profile_id");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_masked_pan",
                schema: "card_issuance",
                table: "issued_cards",
                column: "masked_pan");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_mirror_group_id",
                schema: "card_issuance",
                table: "issued_cards",
                column: "mirror_group_id");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_processor_card_ref",
                schema: "card_issuance",
                table: "issued_cards",
                column: "processor_card_ref");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_product_tier",
                schema: "card_issuance",
                table: "issued_cards",
                column: "product_tier");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_program_code",
                schema: "card_issuance",
                table: "issued_cards",
                column: "program_code");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_program_code_lifecycle_status",
                schema: "card_issuance",
                table: "issued_cards",
                columns: new[] { "program_code", "lifecycle_status" });

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_replacement_for_card_id",
                schema: "card_issuance",
                table: "issued_cards",
                column: "replacement_for_card_id");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_scheme",
                schema: "card_issuance",
                table: "issued_cards",
                column: "scheme");

            migrationBuilder.CreateIndex(
                name: "IX_issued_cards_scheme_product_tier_lifecycle_status",
                schema: "card_issuance",
                table: "issued_cards",
                columns: new[] { "scheme", "product_tier", "lifecycle_status" });

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_created_at",
                schema: "card_issuance",
                table: "limits_profiles",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_currency",
                schema: "card_issuance",
                table: "limits_profiles",
                column: "currency");

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_is_active",
                schema: "card_issuance",
                table: "limits_profiles",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_is_default",
                schema: "card_issuance",
                table: "limits_profiles",
                column: "is_default");

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_profile_name",
                schema: "card_issuance",
                table: "limits_profiles",
                column: "profile_name");

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_program_code",
                schema: "card_issuance",
                table: "limits_profiles",
                column: "program_code");

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_program_code_is_active",
                schema: "card_issuance",
                table: "limits_profiles",
                columns: new[] { "program_code", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_limits_profiles_program_code_is_default",
                schema: "card_issuance",
                table: "limits_profiles",
                columns: new[] { "program_code", "is_default" });

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_approval_request_id",
                schema: "ops",
                table: "notification_outbox",
                column: "approval_request_id");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_case_id",
                schema: "ops",
                table: "notification_outbox",
                column: "case_id");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_channel",
                schema: "ops",
                table: "notification_outbox",
                column: "channel");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_channel_status",
                schema: "ops",
                table: "notification_outbox",
                columns: new[] { "channel", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_correlation_id",
                schema: "ops",
                table: "notification_outbox",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_kore_id",
                schema: "ops",
                table: "notification_outbox",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_next_retry_at",
                schema: "ops",
                table: "notification_outbox",
                column: "next_retry_at");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_notification_id",
                schema: "ops",
                table: "notification_outbox",
                column: "notification_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_notification_type",
                schema: "ops",
                table: "notification_outbox",
                column: "notification_type");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_priority",
                schema: "ops",
                table: "notification_outbox",
                column: "priority");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_scheduled_at",
                schema: "ops",
                table: "notification_outbox",
                column: "scheduled_at");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_sent_at",
                schema: "ops",
                table: "notification_outbox",
                column: "sent_at");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_status",
                schema: "ops",
                table: "notification_outbox",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_status_next_retry_at",
                schema: "ops",
                table: "notification_outbox",
                columns: new[] { "status", "next_retry_at" });

            migrationBuilder.CreateIndex(
                name: "IX_notification_outbox_status_scheduled_at",
                schema: "ops",
                table: "notification_outbox",
                columns: new[] { "status", "scheduled_at" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_correlation_id",
                schema: "settlement",
                table: "payment",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_created_at",
                schema: "settlement",
                table: "payment",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_current_state",
                schema: "settlement",
                table: "payment",
                column: "current_state");

            migrationBuilder.CreateIndex(
                name: "IX_payment_current_state_is_frozen",
                schema: "settlement",
                table: "payment",
                columns: new[] { "current_state", "is_frozen" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_fedwire_ref",
                schema: "settlement",
                table: "payment",
                column: "fedwire_ref");

            migrationBuilder.CreateIndex(
                name: "IX_payment_is_frozen",
                schema: "settlement",
                table: "payment",
                column: "is_frozen");

            migrationBuilder.CreateIndex(
                name: "IX_payment_kore_id",
                schema: "settlement",
                table: "payment",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_payment_rail_current_state",
                schema: "settlement",
                table: "payment",
                columns: new[] { "rail", "current_state" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_uetr",
                schema: "settlement",
                table: "payment",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_payment_state_transition_at",
                schema: "settlement",
                table: "payment_state_transition",
                column: "at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_state_transition_correlation_id",
                schema: "settlement",
                table: "payment_state_transition",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_state_transition_from_state_to_state",
                schema: "settlement",
                table: "payment_state_transition",
                columns: new[] { "from_state", "to_state" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_state_transition_payment_id",
                schema: "settlement",
                table: "payment_state_transition",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_state_transition_payment_id_at",
                schema: "settlement",
                table: "payment_state_transition",
                columns: new[] { "payment_id", "at" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_state_transition_to_state",
                schema: "settlement",
                table: "payment_state_transition",
                column: "to_state");

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_current_state",
                schema: "settlement",
                table: "payment_status_view",
                column: "current_state");

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_current_state_is_frozen",
                schema: "settlement",
                table: "payment_status_view",
                columns: new[] { "current_state", "is_frozen" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_escalation_level",
                schema: "settlement",
                table: "payment_status_view",
                column: "escalation_level");

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_is_frozen",
                schema: "settlement",
                table: "payment_status_view",
                column: "is_frozen");

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_kore_id",
                schema: "settlement",
                table: "payment_status_view",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_last_evidence_at",
                schema: "settlement",
                table: "payment_status_view",
                column: "last_evidence_at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_sla_breached_sla_deadline",
                schema: "settlement",
                table: "payment_status_view",
                columns: new[] { "sla_breached", "sla_deadline" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_sla_deadline",
                schema: "settlement",
                table: "payment_status_view",
                column: "sla_deadline");

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_visibility_state",
                schema: "settlement",
                table: "payment_status_view",
                column: "visibility_state");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_escalation_created_at",
                schema: "settlement",
                table: "post_settlement_escalation",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_escalation_level",
                schema: "settlement",
                table: "post_settlement_escalation",
                column: "level");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_escalation_level_status",
                schema: "settlement",
                table: "post_settlement_escalation",
                columns: new[] { "level", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_escalation_payment_id",
                schema: "settlement",
                table: "post_settlement_escalation",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_escalation_payment_id_status",
                schema: "settlement",
                table: "post_settlement_escalation",
                columns: new[] { "payment_id", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_escalation_status",
                schema: "settlement",
                table: "post_settlement_escalation",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_escalation_trigger_id",
                schema: "settlement",
                table: "post_settlement_escalation",
                column: "trigger_id");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_armed_at",
                schema: "settlement",
                table: "post_settlement_trigger",
                column: "armed_at");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_fired_at",
                schema: "settlement",
                table: "post_settlement_trigger",
                column: "fired_at");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_payment_id",
                schema: "settlement",
                table: "post_settlement_trigger",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_payment_id_status",
                schema: "settlement",
                table: "post_settlement_trigger",
                columns: new[] { "payment_id", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_sla_deadline",
                schema: "settlement",
                table: "post_settlement_trigger",
                column: "sla_deadline");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_status",
                schema: "settlement",
                table: "post_settlement_trigger",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_status_trigger_type",
                schema: "settlement",
                table: "post_settlement_trigger",
                columns: new[] { "status", "trigger_type" });

            migrationBuilder.CreateIndex(
                name: "IX_post_settlement_trigger_trigger_type",
                schema: "settlement",
                table: "post_settlement_trigger",
                column: "trigger_type");

            migrationBuilder.CreateIndex(
                name: "IX_posting_visibility_is_customer_visible",
                schema: "settlement",
                table: "posting_visibility",
                column: "is_customer_visible");

            migrationBuilder.CreateIndex(
                name: "IX_posting_visibility_last_checked_at",
                schema: "settlement",
                table: "posting_visibility",
                column: "last_checked_at");

            migrationBuilder.CreateIndex(
                name: "IX_posting_visibility_payment_id",
                schema: "settlement",
                table: "posting_visibility",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_posting_visibility_payment_id_is_customer_visible",
                schema: "settlement",
                table: "posting_visibility",
                columns: new[] { "payment_id", "is_customer_visible" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_effective_from",
                schema: "ops",
                table: "sentinel_rule",
                column: "effective_from");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_effective_until",
                schema: "ops",
                table: "sentinel_rule",
                column: "effective_until");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_is_enabled",
                schema: "ops",
                table: "sentinel_rule",
                column: "is_enabled");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_is_enabled_priority",
                schema: "ops",
                table: "sentinel_rule",
                columns: new[] { "is_enabled", "priority" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_priority",
                schema: "ops",
                table: "sentinel_rule",
                column: "priority");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_rule_category",
                schema: "ops",
                table: "sentinel_rule",
                column: "rule_category");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_rule_category_is_enabled",
                schema: "ops",
                table: "sentinel_rule",
                columns: new[] { "rule_category", "is_enabled" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_rule_code",
                schema: "ops",
                table: "sentinel_rule",
                column: "rule_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_rule_type",
                schema: "ops",
                table: "sentinel_rule",
                column: "rule_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_action_executed",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "action_executed");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_condition_met",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "condition_met");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_correlation_id",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_created_case_id",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "created_case_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_created_freeze_id",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "created_freeze_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_evaluated_at",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "evaluated_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_kore_id",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_kore_id_evaluated_at",
                schema: "ops",
                table: "sentinel_rule_execution",
                columns: new[] { "kore_id", "evaluated_at" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_rule_code",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "rule_code");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_rule_id",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "rule_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_rule_id_evaluated_at",
                schema: "ops",
                table: "sentinel_rule_execution",
                columns: new[] { "rule_id", "evaluated_at" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_trigger_event_id",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "trigger_event_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_rule_execution_txn_state_id",
                schema: "ops",
                table: "sentinel_rule_execution",
                column: "txn_state_id");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_confirmation_clearing_ref",
                schema: "settlement",
                table: "settlement_confirmation",
                column: "clearing_ref");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_confirmation_confirmed_at",
                schema: "settlement",
                table: "settlement_confirmation",
                column: "confirmed_at");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_confirmation_payment_id",
                schema: "settlement",
                table: "settlement_confirmation",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_confirmation_payment_id_status",
                schema: "settlement",
                table: "settlement_confirmation",
                columns: new[] { "payment_id", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_confirmation_status",
                schema: "settlement",
                table: "settlement_confirmation",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_ack_status",
                schema: "dashboard",
                table: "transaction_case",
                column: "ack_status");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_bank",
                schema: "dashboard",
                table: "transaction_case",
                column: "bank");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_bank_tier",
                schema: "dashboard",
                table: "transaction_case",
                columns: new[] { "bank", "tier" });

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_channel",
                schema: "dashboard",
                table: "transaction_case",
                column: "channel");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_correlation_id",
                schema: "dashboard",
                table: "transaction_case",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_created_at",
                schema: "dashboard",
                table: "transaction_case",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_currency",
                schema: "dashboard",
                table: "transaction_case",
                column: "currency");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_kore_id",
                schema: "dashboard",
                table: "transaction_case",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_last_contact_at",
                schema: "dashboard",
                table: "transaction_case",
                column: "last_contact_at");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_last_response_classification",
                schema: "dashboard",
                table: "transaction_case",
                column: "last_response_classification");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_materiality",
                schema: "dashboard",
                table: "transaction_case",
                column: "materiality");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_materiality_ack_status",
                schema: "dashboard",
                table: "transaction_case",
                columns: new[] { "materiality", "ack_status" });

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_owner",
                schema: "dashboard",
                table: "transaction_case",
                column: "owner");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_posted_at",
                schema: "dashboard",
                table: "transaction_case",
                column: "posted_at");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_sla_deadline_at",
                schema: "dashboard",
                table: "transaction_case",
                column: "sla_deadline_at");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_sla_deadline_at_tier",
                schema: "dashboard",
                table: "transaction_case",
                columns: new[] { "sla_deadline_at", "tier" });

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_tier",
                schema: "dashboard",
                table: "transaction_case",
                column: "tier");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_tier_ack_status",
                schema: "dashboard",
                table: "transaction_case",
                columns: new[] { "tier", "ack_status" });

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_tier_entered_at",
                schema: "dashboard",
                table: "transaction_case",
                column: "tier_entered_at");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_tier_materiality",
                schema: "dashboard",
                table: "transaction_case",
                columns: new[] { "tier", "materiality" });

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_uetr",
                schema: "dashboard",
                table: "transaction_case",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_case_value_date",
                schema: "dashboard",
                table: "transaction_case",
                column: "value_date");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_bank_code",
                schema: "ops",
                table: "txn_state",
                column: "bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_bank_code_current_state",
                schema: "ops",
                table: "txn_state",
                columns: new[] { "bank_code", "current_state" });

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_beneficiary_id",
                schema: "ops",
                table: "txn_state",
                column: "beneficiary_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_case_id",
                schema: "ops",
                table: "txn_state",
                column: "case_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_correlation_id",
                schema: "ops",
                table: "txn_state",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_created_at",
                schema: "ops",
                table: "txn_state",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_current_state",
                schema: "ops",
                table: "txn_state",
                column: "current_state");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_current_state_sla_breached",
                schema: "ops",
                table: "txn_state",
                columns: new[] { "current_state", "sla_breached" });

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_freeze_id",
                schema: "ops",
                table: "txn_state",
                column: "freeze_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_kore_id",
                schema: "ops",
                table: "txn_state",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_provider_id",
                schema: "ops",
                table: "txn_state",
                column: "provider_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_provider_id_current_state",
                schema: "ops",
                table: "txn_state",
                columns: new[] { "provider_id", "current_state" });

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_sla_breached",
                schema: "ops",
                table: "txn_state",
                column: "sla_breached");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_source_vault_id",
                schema: "ops",
                table: "txn_state",
                column: "source_vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_transaction_id",
                schema: "ops",
                table: "txn_state",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_uetr",
                schema: "ops",
                table: "txn_state",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_correlation_id",
                schema: "ops",
                table: "txn_state_history",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_from_state",
                schema: "ops",
                table: "txn_state_history",
                column: "from_state");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_is_valid_transition",
                schema: "ops",
                table: "txn_state_history",
                column: "is_valid_transition");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_kore_id",
                schema: "ops",
                table: "txn_state_history",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_kore_id_transition_at",
                schema: "ops",
                table: "txn_state_history",
                columns: new[] { "kore_id", "transition_at" });

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_rule_id",
                schema: "ops",
                table: "txn_state_history",
                column: "rule_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_to_state",
                schema: "ops",
                table: "txn_state_history",
                column: "to_state");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_transition_at",
                schema: "ops",
                table: "txn_state_history",
                column: "transition_at");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_trigger_event_type",
                schema: "ops",
                table: "txn_state_history",
                column: "trigger_event_type");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_txn_state_id",
                schema: "ops",
                table: "txn_state_history",
                column: "txn_state_id");

            migrationBuilder.CreateIndex(
                name: "IX_txn_state_history_txn_state_id_transition_at",
                schema: "ops",
                table: "txn_state_history",
                columns: new[] { "txn_state_id", "transition_at" });

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_activated_at",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "activated_at");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_binding_state",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "binding_state");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_binding_state_spending_state",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                columns: new[] { "binding_state", "spending_state" });

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_created_at",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_instrument_type",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "instrument_type");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_issued_card_id",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "issued_card_id");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_issued_card_id_binding_state",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                columns: new[] { "issued_card_id", "binding_state" });

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_kore_id",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_limits_profile_id",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "limits_profile_id");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_spending_state",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "spending_state");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_vault_id",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_vault_id_binding_state",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                columns: new[] { "vault_id", "binding_state" });

            migrationBuilder.CreateIndex(
                name: "IX_vault_instrument_bindings_vault_id_issued_card_id",
                schema: "card_issuance",
                table: "vault_instrument_bindings",
                columns: new[] { "vault_id", "issued_card_id" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_created_at",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_issued_card_id",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "issued_card_id");

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_issued_card_id_token_status",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                columns: new[] { "issued_card_id", "token_status" });

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_mirror_group_id",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "mirror_group_id");

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_mirror_group_id_mirror_state",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                columns: new[] { "mirror_group_id", "mirror_state" });

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_mirror_state",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "mirror_state");

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_token_status",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "token_status");

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_virtual_token_ref",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "virtual_token_ref");

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_wallet_provider",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "wallet_provider");

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_wallet_provider_wallet_provisioning_st~",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                columns: new[] { "wallet_provider", "wallet_provisioning_state" });

            migrationBuilder.CreateIndex(
                name: "IX_virtual_card_mirrors_wallet_provisioning_state",
                schema: "card_issuance",
                table: "virtual_card_mirrors",
                column: "wallet_provisioning_state");

            migrationBuilder.AddForeignKey(
                name: "FK_card_issuance_audit_events_issued_cards_issued_card_id",
                schema: "card_issuance",
                table: "card_issuance_audit_events",
                column: "issued_card_id",
                principalSchema: "card_issuance",
                principalTable: "issued_cards",
                principalColumn: "id",
                onDelete: ReferentialAction.Restrict);

            migrationBuilder.AddForeignKey(
                name: "FK_card_stock_items_issued_cards_issued_card_id",
                schema: "card_issuance",
                table: "card_stock_items",
                column: "issued_card_id",
                principalSchema: "card_issuance",
                principalTable: "issued_cards",
                principalColumn: "id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_card_stock_items_issued_cards_issued_card_id",
                schema: "card_issuance",
                table: "card_stock_items");

            migrationBuilder.DropTable(
                name: "approval_audit_hash",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "audit_events");

            migrationBuilder.DropTable(
                name: "bank_ack",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "bank_feed_cursor",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "card_issuance_audit_events",
                schema: "card_issuance");

            migrationBuilder.DropTable(
                name: "escalation_event",
                schema: "dashboard");

            migrationBuilder.DropTable(
                name: "escalation_record",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "event_dedupe",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "event_inbox",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "evidence_pack",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "notification_outbox",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "payment_state_transition",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "payment_status_view",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "post_settlement_escalation",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "posting_visibility",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "sentinel_rule_execution",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "settlement_confirmation",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "txn_state_history",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "vault_instrument_bindings",
                schema: "card_issuance");

            migrationBuilder.DropTable(
                name: "virtual_card_mirrors",
                schema: "card_issuance");

            migrationBuilder.DropTable(
                name: "approval_step",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "bank_profile",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "transaction_case",
                schema: "dashboard");

            migrationBuilder.DropTable(
                name: "post_settlement_trigger",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "sentinel_rule",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "txn_state",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "approval_request",
                schema: "ops");

            migrationBuilder.DropTable(
                name: "payment",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "issued_cards",
                schema: "card_issuance");

            migrationBuilder.DropTable(
                name: "card_stock_items",
                schema: "card_issuance");

            migrationBuilder.DropTable(
                name: "limits_profiles",
                schema: "card_issuance");

            migrationBuilder.DropTable(
                name: "card_stock_batches",
                schema: "card_issuance");

            migrationBuilder.DropColumn(
                name: "HolderKoreId",
                table: "CardRecords");

            migrationBuilder.AlterColumn<string>(
                name: "Id",
                table: "UccFilings",
                type: "text",
                nullable: false,
                oldClrType: typeof(Guid),
                oldType: "uuid");
        }
    }
}
