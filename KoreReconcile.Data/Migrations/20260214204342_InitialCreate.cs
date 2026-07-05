using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

#pragma warning disable CA1814 // Prefer jagged arrays over multidimensional

namespace KoreReconcile.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "reconcile");

            migrationBuilder.CreateTable(
                name: "reconcile_corridor_configuration",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    corridor_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    corridor_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    sender_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    sender_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    correspondent_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    correspondent_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    beneficiary_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    country_code = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: true),
                    region = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_ack_to_debit_minutes = table.Column<int>(type: "integer", nullable: false, defaultValue: 120),
                    sla_debit_to_inbound_minutes = table.Column<int>(type: "integer", nullable: false, defaultValue: 360),
                    sla_inbound_to_credit_minutes = table.Column<int>(type: "integer", nullable: false, defaultValue: 120),
                    sla_total_max_minutes = table.Column<int>(type: "integer", nullable: false, defaultValue: 1440),
                    sla_high_severity_escalation_minutes = table.Column<int>(type: "integer", nullable: false, defaultValue: 1440),
                    use_business_hours = table.Column<bool>(type: "boolean", nullable: false),
                    business_hours_start = table.Column<TimeOnly>(type: "time without time zone", nullable: true),
                    business_hours_end = table.Column<TimeOnly>(type: "time without time zone", nullable: true),
                    business_hours_timezone = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    exclude_weekends = table.Column<bool>(type: "boolean", nullable: false),
                    holiday_dates = table.Column<DateTime[]>(type: "timestamp with time zone[]", nullable: true),
                    poll_interval_seconds = table.Column<int>(type: "integer", nullable: false, defaultValue: 300),
                    max_poll_attempts = table.Column<int>(type: "integer", nullable: false, defaultValue: 100),
                    retry_delay_seconds = table.Column<int>(type: "integer", nullable: false, defaultValue: 60),
                    max_retry_attempts = table.Column<int>(type: "integer", nullable: false, defaultValue: 3),
                    circuit_breaker_threshold = table.Column<int>(type: "integer", nullable: false, defaultValue: 5),
                    circuit_breaker_timeout_seconds = table.Column<int>(type: "integer", nullable: false, defaultValue: 300),
                    message_ack_connector = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    nostro_connector = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    gpi_connector = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    inbound_visibility_connector = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalation_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    escalation_webhook_url = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    escalation_teams_channel = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    escalation_slack_channel = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    auto_escalate = table.Column<bool>(type: "boolean", nullable: false),
                    auto_close_on_settlement = table.Column<bool>(type: "boolean", nullable: false),
                    require_manual_ack = table.Column<bool>(type: "boolean", nullable: false),
                    duplicate_detection_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    duplicate_guard_expiry_hours = table.Column<int>(type: "integer", nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false, defaultValue: true),
                    priority = table.Column<int>(type: "integer", nullable: false, defaultValue: 100),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_corridor_configuration", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "reconcile_transaction",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sender_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    sender_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    correspondent_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    correspondent_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    beneficiary_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    beneficiary_account_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    originator_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    transaction_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: "NEW"),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    state_entered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    state_exited_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    corridor_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    is_replacement = table.Column<bool>(type: "boolean", nullable: false),
                    replacement_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    prior_uetr_reference = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    observed_uetr_variants = table.Column<string[]>(type: "text[]", nullable: true),
                    sla_ack_to_debit_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_debit_to_inbound_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_inbound_to_credit_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_total_max_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    originated_by_us = table.Column<bool>(type: "boolean", nullable: false),
                    external_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payment_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breach_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_breached_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    transition_count = table.Column<int>(type: "integer", nullable: false),
                    last_poll_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    next_poll_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    poll_count = table.Column<int>(type: "integer", nullable: false),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_transaction", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "reconcile_duplicate_guard",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    idempotency_key = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    beneficiary_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    sender_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    beneficiary_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    transaction_id = table.Column<long>(type: "bigint", nullable: false),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false, defaultValue: "ACTIVE"),
                    duplicate_count = table.Column<int>(type: "integer", nullable: false),
                    last_duplicate_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_duplicate_uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    duplicate_uetrs = table.Column<string[]>(type: "text[]", nullable: true),
                    is_replacement = table.Column<bool>(type: "boolean", nullable: false),
                    replacement_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    prior_uetr_reference = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    prior_transaction_id = table.Column<long>(type: "bigint", nullable: true),
                    lock_acquired_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    lock_released_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    lock_holder = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_duplicate_guard", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconcile_duplicate_guard_reconcile_transaction_prior_trans~",
                        column: x => x.prior_transaction_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_reconcile_duplicate_guard_reconcile_transaction_transaction~",
                        column: x => x.transaction_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reconcile_leg",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    transaction_id = table.Column<long>(type: "bigint", nullable: false),
                    leg_type = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false, defaultValue: "PENDING"),
                    previous_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    status_entered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    external_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    nostro_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    mt900_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    gpi_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    gpi_uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    gpi_last_update = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    observed_uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    uetr_mismatch = table.Column<bool>(type: "boolean", nullable: false),
                    uetr_truncated = table.Column<bool>(type: "boolean", nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    debit_confirmed = table.Column<bool>(type: "boolean", nullable: false),
                    debit_confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    credit_confirmed = table.Column<bool>(type: "boolean", nullable: false),
                    credit_confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    inbound_visible = table.Column<bool>(type: "boolean", nullable: false),
                    inbound_visible_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    hold_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    hold_started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    hold_released_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_poll_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    poll_count = table.Column<int>(type: "integer", nullable: false),
                    error_count = table.Column<int>(type: "integer", nullable: false),
                    last_error = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    last_error_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_leg", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconcile_leg_reconcile_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reconcile_poll_run",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    transaction_id = table.Column<long>(type: "bigint", nullable: false),
                    leg_id = table.Column<long>(type: "bigint", nullable: true),
                    poll_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    connector_name = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    connector_endpoint = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    finished_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    duration_ms = table.Column<int>(type: "integer", nullable: true),
                    outcome = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false, defaultValue: "PENDING"),
                    outcome_detail = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    http_status_code = table.Column<int>(type: "integer", nullable: true),
                    response_size_bytes = table.Column<int>(type: "integer", nullable: true),
                    evidence_count = table.Column<int>(type: "integer", nullable: false),
                    state_changed = table.Column<bool>(type: "boolean", nullable: false),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    new_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    event_triggered = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    error_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    retry_scheduled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    request_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_poll_run", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconcile_poll_run_reconcile_leg_leg_id",
                        column: x => x.leg_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_leg",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_reconcile_poll_run_reconcile_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reconcile_evidence",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    transaction_id = table.Column<long>(type: "bigint", nullable: false),
                    leg_id = table.Column<long>(type: "bigint", nullable: true),
                    evidence_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    source_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    source_bank = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    source_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    external_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payload_redacted_json = table.Column<string>(type: "text", nullable: true),
                    payload_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    payload_encrypted = table.Column<bool>(type: "boolean", nullable: false),
                    parsed_uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    parsed_amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    parsed_currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    parsed_value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    parsed_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    parsed_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    parsed_fields_json = table.Column<string>(type: "text", nullable: true),
                    triggered_event = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    triggered_state_change = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    validation_result = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    validation_errors = table.Column<string[]>(type: "text[]", nullable: true),
                    observed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    connector_name = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    poll_run_id = table.Column<long>(type: "bigint", nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_evidence", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconcile_evidence_reconcile_leg_leg_id",
                        column: x => x.leg_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_leg",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_reconcile_evidence_reconcile_poll_run_poll_run_id",
                        column: x => x.poll_run_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_poll_run",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_reconcile_evidence_reconcile_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reconcile_incident",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    incident_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    transaction_id = table.Column<long>(type: "bigint", nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "MEDIUM"),
                    category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false, defaultValue: "OPEN"),
                    previous_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    status_changed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_target = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    escalation_target_bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    escalation_target_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    escalation_target_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    title = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    description = table.Column<string>(type: "character varying(4000)", maxLength: 4000, nullable: true),
                    instruction_payload_json = table.Column<string>(type: "text", nullable: true),
                    instruction_payload_version = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    instruction_payload_generated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    triggered_by_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    triggered_by_event = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    triggered_by_evidence_id = table.Column<long>(type: "bigint", nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breached_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_count = table.Column<int>(type: "integer", nullable: false),
                    last_escalation_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    next_escalation_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_sent = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_channel = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    escalation_delivery_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    escalation_delivery_error = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    acknowledged = table.Column<bool>(type: "boolean", nullable: false),
                    acknowledged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    acknowledged_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    acknowledgment_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(4000)", maxLength: 4000, nullable: true),
                    resolution_action = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolution_evidence_id = table.Column<long>(type: "bigint", nullable: true),
                    automation_paused = table.Column<bool>(type: "boolean", nullable: false),
                    automation_paused_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    automation_resumed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    duplicate_of_incident_id = table.Column<long>(type: "bigint", nullable: true),
                    related_incident_ids = table.Column<long[]>(type: "bigint[]", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP"),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    closed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    closed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_incident", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconcile_incident_reconcile_evidence_resolution_evidence_id",
                        column: x => x.resolution_evidence_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_evidence",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_reconcile_incident_reconcile_evidence_triggered_by_evidence~",
                        column: x => x.triggered_by_evidence_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_evidence",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                    table.ForeignKey(
                        name: "FK_reconcile_incident_reconcile_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reconcile_incident_history",
                schema: "reconcile",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    new_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    previous_severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    new_severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    action_detail = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    notes = table.Column<string>(type: "character varying(4000)", maxLength: 4000, nullable: true),
                    performed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    performed_by_role = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "CURRENT_TIMESTAMP")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconcile_incident_history", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconcile_incident_history_reconcile_incident_incident_id",
                        column: x => x.incident_id,
                        principalSchema: "reconcile",
                        principalTable: "reconcile_incident",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.InsertData(
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                columns: new[] { "id", "auto_close_on_settlement", "auto_escalate", "beneficiary_bank_code", "beneficiary_bank_name", "business_hours_end", "business_hours_start", "business_hours_timezone", "circuit_breaker_threshold", "circuit_breaker_timeout_seconds", "correspondent_bank_code", "correspondent_bank_name", "corridor_code", "corridor_name", "country_code", "created_at", "created_by", "currency", "description", "duplicate_detection_enabled", "duplicate_guard_expiry_hours", "escalation_email", "escalation_slack_channel", "escalation_teams_channel", "escalation_webhook_url", "exclude_weekends", "gpi_connector", "holiday_dates", "inbound_visibility_connector", "is_active", "max_poll_attempts", "max_retry_attempts", "message_ack_connector", "metadata_json", "nostro_connector", "poll_interval_seconds", "priority", "region", "require_manual_ack", "retry_delay_seconds", "sender_bank_code", "sender_bank_name", "sla_ack_to_debit_minutes", "sla_debit_to_inbound_minutes", "sla_high_severity_escalation_minutes", "sla_inbound_to_credit_minutes", "sla_total_max_minutes", "updated_at", "updated_by", "use_business_hours" },
                values: new object[,]
                {
                    { 1L, true, true, null, null, null, null, null, 5, 300, null, null, "DEFAULT", "Default Corridor", null, new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), "SYSTEM", null, "Default configuration for all corridors", true, 168, null, null, null, null, false, null, null, null, true, 100, 3, null, null, null, 300, 1000, null, false, 60, null, null, 120, 360, 1440, 120, 1440, null, null, false },
                    { 2L, true, true, null, null, new TimeOnly(18, 0, 0), new TimeOnly(8, 0, 0), "Europe/Amsterdam", 3, 180, null, null, "ABN-AMRO-EUR", "ABN AMRO EUR Corridor", "NL", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), "SYSTEM", "EUR", "ABN AMRO Bank EUR corridor configuration", true, 168, null, null, null, null, true, null, null, null, true, 150, 5, null, null, null, 180, 100, "EUROPE", false, 30, "ABNANL2A", "ABN AMRO Bank N.V.", 90, 240, 720, 90, 720, null, null, true },
                    { 3L, true, true, null, null, new TimeOnly(18, 0, 0), new TimeOnly(8, 0, 0), "Europe/Amsterdam", 3, 180, null, null, "RABOBANK-EUR", "Rabobank EUR Corridor", "NL", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), "SYSTEM", "EUR", "Rabobank EUR corridor configuration", true, 168, null, null, null, null, true, null, null, null, true, 150, 5, null, null, null, 180, 100, "EUROPE", false, 30, "RABONL2U", "Coöperatieve Rabobank U.A.", 90, 240, 720, 90, 720, null, null, true },
                    { 4L, true, true, null, null, new TimeOnly(17, 0, 0), new TimeOnly(8, 0, 0), "Europe/Malta", 5, 300, null, null, "MALTA-EUR", "Malta EUR Corridor", "MT", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), "SYSTEM", "EUR", "Malta EUR corridor configuration", true, 168, null, null, null, null, true, null, null, null, true, 100, 3, null, null, null, 300, 100, "EUROPE", false, 60, null, null, 120, 360, 1440, 120, 1440, null, null, true },
                    { 5L, true, true, null, null, new TimeOnly(17, 0, 0), new TimeOnly(8, 0, 0), "Africa/Johannesburg", 5, 300, null, null, "SOUTH-AFRICA-ZAR", "South Africa ZAR Corridor", "ZA", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), "SYSTEM", "ZAR", "South Africa ZAR corridor configuration", true, 168, null, null, null, null, true, null, null, null, true, 100, 3, null, null, null, 300, 100, "AFRICA", false, 60, null, null, 180, 480, 1440, 180, 1440, null, null, true },
                    { 6L, true, true, null, null, new TimeOnly(17, 0, 0), new TimeOnly(8, 0, 0), "Asia/Dubai", 5, 300, null, null, "UAE-AED", "UAE AED Corridor", "AE", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), "SYSTEM", "AED", "UAE AED corridor configuration", true, 168, null, null, null, null, false, null, null, null, true, 100, 3, null, null, null, 300, 100, "MIDDLE_EAST", false, 60, null, null, 120, 360, 1440, 120, 1440, null, null, true }
                });

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_corridor_configuration_beneficiary_bank_code",
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                column: "beneficiary_bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_corridor_configuration_corridor_code",
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                column: "corridor_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_corridor_configuration_is_active",
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_corridor_configuration_sender_bank_code",
                schema: "reconcile",
                table: "reconcile_corridor_configuration",
                column: "sender_bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_duplicate_guard_created_at",
                schema: "reconcile",
                table: "reconcile_duplicate_guard",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_duplicate_guard_expires_at",
                schema: "reconcile",
                table: "reconcile_duplicate_guard",
                column: "expires_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_duplicate_guard_idempotency_key",
                schema: "reconcile",
                table: "reconcile_duplicate_guard",
                column: "idempotency_key",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_duplicate_guard_prior_transaction_id",
                schema: "reconcile",
                table: "reconcile_duplicate_guard",
                column: "prior_transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_duplicate_guard_status",
                schema: "reconcile",
                table: "reconcile_duplicate_guard",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_duplicate_guard_transaction_id",
                schema: "reconcile",
                table: "reconcile_duplicate_guard",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_duplicate_guard_uetr",
                schema: "reconcile",
                table: "reconcile_duplicate_guard",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_evidence_evidence_type",
                schema: "reconcile",
                table: "reconcile_evidence",
                column: "evidence_type");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_evidence_leg_id",
                schema: "reconcile",
                table: "reconcile_evidence",
                column: "leg_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_evidence_observed_at",
                schema: "reconcile",
                table: "reconcile_evidence",
                column: "observed_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_evidence_poll_run_id",
                schema: "reconcile",
                table: "reconcile_evidence",
                column: "poll_run_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_evidence_source_bank",
                schema: "reconcile",
                table: "reconcile_evidence",
                column: "source_bank");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_evidence_transaction_id",
                schema: "reconcile",
                table: "reconcile_evidence",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_evidence_transaction_id_evidence_type",
                schema: "reconcile",
                table: "reconcile_evidence",
                columns: new[] { "transaction_id", "evidence_type" });

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_category",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "category");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_created_at",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_escalation_target",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "escalation_target");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_resolution_evidence_id",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "resolution_evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_severity",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "severity");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_status",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_status_created_at",
                schema: "reconcile",
                table: "reconcile_incident",
                columns: new[] { "status", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_status_severity",
                schema: "reconcile",
                table: "reconcile_incident",
                columns: new[] { "status", "severity" });

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_transaction_id",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_triggered_by_evidence_id",
                schema: "reconcile",
                table: "reconcile_incident",
                column: "triggered_by_evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_history_action_type",
                schema: "reconcile",
                table: "reconcile_incident_history",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_history_created_at",
                schema: "reconcile",
                table: "reconcile_incident_history",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_incident_history_incident_id",
                schema: "reconcile",
                table: "reconcile_incident_history",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_leg_bank_code",
                schema: "reconcile",
                table: "reconcile_leg",
                column: "bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_leg_external_ref",
                schema: "reconcile",
                table: "reconcile_leg",
                column: "external_ref");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_leg_leg_type",
                schema: "reconcile",
                table: "reconcile_leg",
                column: "leg_type");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_leg_status",
                schema: "reconcile",
                table: "reconcile_leg",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_leg_transaction_id",
                schema: "reconcile",
                table: "reconcile_leg",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_leg_transaction_id_leg_type",
                schema: "reconcile",
                table: "reconcile_leg",
                columns: new[] { "transaction_id", "leg_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_poll_run_connector_name",
                schema: "reconcile",
                table: "reconcile_poll_run",
                column: "connector_name");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_poll_run_leg_id",
                schema: "reconcile",
                table: "reconcile_poll_run",
                column: "leg_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_poll_run_outcome",
                schema: "reconcile",
                table: "reconcile_poll_run",
                column: "outcome");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_poll_run_started_at",
                schema: "reconcile",
                table: "reconcile_poll_run",
                column: "started_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_poll_run_transaction_id",
                schema: "reconcile",
                table: "reconcile_poll_run",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_poll_run_transaction_id_started_at",
                schema: "reconcile",
                table: "reconcile_poll_run",
                columns: new[] { "transaction_id", "started_at" });

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_beneficiary_bank_code",
                schema: "reconcile",
                table: "reconcile_transaction",
                column: "beneficiary_bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_created_at",
                schema: "reconcile",
                table: "reconcile_transaction",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_idempotency_key",
                schema: "reconcile",
                table: "reconcile_transaction",
                column: "idempotency_key",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_sender_bank_code",
                schema: "reconcile",
                table: "reconcile_transaction",
                column: "sender_bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_state",
                schema: "reconcile",
                table: "reconcile_transaction",
                column: "state");

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_state_created_at",
                schema: "reconcile",
                table: "reconcile_transaction",
                columns: new[] { "state", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_uetr",
                schema: "reconcile",
                table: "reconcile_transaction",
                column: "uetr",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_reconcile_transaction_value_date",
                schema: "reconcile",
                table: "reconcile_transaction",
                column: "value_date");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "reconcile_corridor_configuration",
                schema: "reconcile");

            migrationBuilder.DropTable(
                name: "reconcile_duplicate_guard",
                schema: "reconcile");

            migrationBuilder.DropTable(
                name: "reconcile_incident_history",
                schema: "reconcile");

            migrationBuilder.DropTable(
                name: "reconcile_incident",
                schema: "reconcile");

            migrationBuilder.DropTable(
                name: "reconcile_evidence",
                schema: "reconcile");

            migrationBuilder.DropTable(
                name: "reconcile_poll_run",
                schema: "reconcile");

            migrationBuilder.DropTable(
                name: "reconcile_leg",
                schema: "reconcile");

            migrationBuilder.DropTable(
                name: "reconcile_transaction",
                schema: "reconcile");
        }
    }
}
