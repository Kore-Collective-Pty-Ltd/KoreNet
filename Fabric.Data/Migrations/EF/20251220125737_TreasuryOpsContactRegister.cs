using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class TreasuryOpsContactRegister : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "audit_ledger_reanchor",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    reanchor_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operation_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    source_table = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    source_record_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ledger_account_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    mt103_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    iso20022_msg_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    anomaly_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    anomaly_description = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    repair_action = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    repair_details = table.Column<string>(type: "text", nullable: true),
                    sql_executed = table.Column<string>(type: "text", nullable: true),
                    affected_rows = table.Column<int>(type: "integer", nullable: false),
                    previous_kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    new_kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    previous_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    new_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    previous_beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    new_beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    is_idempotent = table.Column<bool>(type: "boolean", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    was_already_repaired = table.Column<bool>(type: "boolean", nullable: false),
                    success = table.Column<bool>(type: "boolean", nullable: false),
                    error_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    kore_chain_anchor_hash = table.Column<string>(type: "character varying(66)", maxLength: 66, nullable: true),
                    ull_broadcast_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_ledger_reanchor", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "audit_sentinel_operators",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    audit_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    prune_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    operator_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    operator_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    operator_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_state_json = table.Column<string>(type: "text", nullable: true),
                    new_state_json = table.Column<string>(type: "text", nullable: true),
                    previous_is_active = table.Column<bool>(type: "boolean", nullable: true),
                    new_is_active = table.Column<bool>(type: "boolean", nullable: true),
                    previous_is_authorized = table.Column<bool>(type: "boolean", nullable: true),
                    new_is_authorized = table.Column<bool>(type: "boolean", nullable: true),
                    api_key_revoked = table.Column<bool>(type: "boolean", nullable: false),
                    access_token_revoked = table.Column<bool>(type: "boolean", nullable: false),
                    sentinel_role_disabled = table.Column<bool>(type: "boolean", nullable: false),
                    reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false),
                    reason_category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    krpt_actions_reviewed = table.Column<int>(type: "integer", nullable: false),
                    krpt_anomalies_found = table.Column<int>(type: "integer", nullable: false),
                    krpt_review_notes = table.Column<string>(type: "text", nullable: true),
                    performed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    performed_by_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ceo_approval_required = table.Column<bool>(type: "boolean", nullable: false),
                    ceo_approved = table.Column<bool>(type: "boolean", nullable: true),
                    ceo_approved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ceo_approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    success = table.Column<bool>(type: "boolean", nullable: false),
                    error_message = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    is_dry_run = table.Column<bool>(type: "boolean", nullable: false),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_sentinel_operators", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "beneficiaries",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    beneficiary_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    account_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    account_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    iban = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    swift_code = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    routing_number = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    branch_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    country_code = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: true),
                    address = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    city = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    postal_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    kyc_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    aml_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sanctions_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    is_verified = table.Column<bool>(type: "boolean", nullable: false),
                    verified_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verified_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_beneficiaries", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "kore_id_anchors",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ledger_account_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    mt103_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    iso20022_msg_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    pacs008_msg_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    anchor_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    anchor_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    source_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    source_transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    is_reanchored = table.Column<bool>(type: "boolean", nullable: false),
                    reanchor_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reanchored_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_kore_id_anchors", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "krpt_archive",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    archive_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    original_id = table.Column<Guid>(type: "uuid", nullable: false),
                    original_record_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    record_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    original_data_json = table.Column<string>(type: "text", nullable: false),
                    trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    event_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    queue_item_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    environment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    archive_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    archive_category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    stale_days = table.Column<int>(type: "integer", nullable: true),
                    original_created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    original_updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    archived_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    archived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    archived_by_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    cleanup_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    is_dry_run = table.Column<bool>(type: "boolean", nullable: false),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_archive", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "krpt_events",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    source_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    environment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payload_json = table.Column<string>(type: "text", nullable: true),
                    result_json = table.Column<string>(type: "text", nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    error_message = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    is_archived = table.Column<bool>(type: "boolean", nullable: false),
                    archived_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    archived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    archive_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    raised_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ingested_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    processed_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "krpt_queue",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    queue_item_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    event_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    action_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    priority = table.Column<int>(type: "integer", nullable: false),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    environment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payload_json = table.Column<string>(type: "text", nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    max_retries = table.Column<int>(type: "integer", nullable: false),
                    last_error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    is_archived = table.Column<bool>(type: "boolean", nullable: false),
                    archived_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    archived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    archive_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    scheduled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    next_retry_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_queue", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "krpt_triggers",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    trigger_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    description = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    source_system = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    environment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    condition_expression = table.Column<string>(type: "text", nullable: true),
                    action_payload = table.Column<string>(type: "text", nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_archived = table.Column<bool>(type: "boolean", nullable: false),
                    archived_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    archived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    archive_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    last_fired_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    fire_count = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_triggers", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_monitor_alerts",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    alert_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    condition = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    severity = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    correlation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    affected_systems_json = table.Column<string>(type: "text", nullable: true),
                    context_json = table.Column<string>(type: "text", nullable: true),
                    recovery_actions_json = table.Column<string>(type: "text", nullable: true),
                    raised_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    acknowledged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    acknowledged_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_monitor_alerts", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_monitor_artifacts",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    artifact_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    artifact_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    data_json = table.Column<string>(type: "text", nullable: false),
                    data_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    is_immutable = table.Column<bool>(type: "boolean", nullable: false),
                    signed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    signature = table.Column<byte[]>(type: "bytea", nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    collected_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_monitor_artifacts", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_monitor_authority_chain_links",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    chain_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    position = table.Column<int>(type: "integer", nullable: false),
                    authority = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    is_valid = table.Column<bool>(type: "boolean", nullable: false),
                    authorized_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_monitor_authority_chain_links", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_monitor_downstream_systems",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    system_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    system_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    last_ack_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    pending_messages = table.Column<int>(type: "integer", nullable: false),
                    failed_messages = table.Column<int>(type: "integer", nullable: false),
                    response_time_ms = table.Column<double>(type: "double precision", nullable: false),
                    endpoint_url = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    health_check_url = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_monitor_downstream_systems", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_monitor_recoveries",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    recovery_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    triggering_condition = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    triggering_alert_id = table.Column<Guid>(type: "uuid", nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    attempt_number = table.Column<int>(type: "integer", nullable: false),
                    max_attempts = table.Column<int>(type: "integer", nullable: false),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    operation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    actions_json = table.Column<string>(type: "text", nullable: true),
                    context_json = table.Column<string>(type: "text", nullable: true),
                    result_json = table.Column<string>(type: "text", nullable: true),
                    error_message = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    success = table.Column<bool>(type: "boolean", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    duration_ms = table.Column<long>(type: "bigint", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_monitor_recoveries", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_monitor_states",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    state_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    monitor_mode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    health_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    system_health_score = table.Column<double>(type: "double precision", nullable: false),
                    active_alerts_count = table.Column<int>(type: "integer", nullable: false),
                    total_events_processed = table.Column<long>(type: "bigint", nullable: false),
                    total_alerts_raised = table.Column<long>(type: "bigint", nullable: false),
                    total_recoveries_attempted = table.Column<long>(type: "bigint", nullable: false),
                    total_recoveries_succeeded = table.Column<long>(type: "bigint", nullable: false),
                    total_recoveries_failed = table.Column<long>(type: "bigint", nullable: false),
                    average_recovery_time_ms = table.Column<double>(type: "double precision", nullable: false),
                    current_queue_depth = table.Column<int>(type: "integer", nullable: false),
                    lick_verify_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    krpt_verify_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    auto_recover_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    monitoring_interval_ms = table.Column<int>(type: "integer", nullable: false),
                    authority_chain_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    authority_chain_last_updated = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    authority_chain_is_stale = table.Column<bool>(type: "boolean", nullable: false),
                    mirror_primary_node_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    mirror_replica_node_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    mirror_drift_ms = table.Column<long>(type: "bigint", nullable: false),
                    mirror_drift_detected = table.Column<bool>(type: "boolean", nullable: false),
                    downstream_pending_acks = table.Column<int>(type: "integer", nullable: false),
                    downstream_healthy_systems = table.Column<int>(type: "integer", nullable: false),
                    downstream_total_systems = table.Column<int>(type: "integer", nullable: false),
                    posting_queue_depth = table.Column<int>(type: "integer", nullable: false),
                    posting_queue_is_stalled = table.Column<bool>(type: "boolean", nullable: false),
                    posting_queue_stalled_since = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    current_recovery_id = table.Column<Guid>(type: "uuid", nullable: true),
                    current_recovery_condition = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    state_snapshot_json = table.Column<string>(type: "text", nullable: true),
                    metrics_json = table.Column<string>(type: "text", nullable: true),
                    configuration_json = table.Column<string>(type: "text", nullable: true),
                    timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_monitor_states", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_operators",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    display_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    operator_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_identity_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    azure_principal_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    app_registration_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    service_principal_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    api_key_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    api_key_prefix = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    api_key_expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    access_token_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    access_token_expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_authorized = table.Column<bool>(type: "boolean", nullable: false),
                    authorized_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    authorized_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    authorization_notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    is_canonical_allowed = table.Column<bool>(type: "boolean", nullable: false),
                    trust_level = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    permissions_json = table.Column<string>(type: "text", nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    last_activity_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_login_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    login_count = table.Column<int>(type: "integer", nullable: false),
                    disabled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    disabled_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    disable_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_operators", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "treasury_ops_contacts",
                columns: table => new
                {
                    contact_id = table.Column<string>(type: "text", nullable: false),
                    country = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    country_code = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    institution_name = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    institution_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    swift_code = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    department = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    contact_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    contact_title = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    contact_email = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    contact_phone = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    secondary_email = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    secondary_phone = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    contact_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    verification_level = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    ops_risk_flag = table.Column<bool>(type: "boolean", nullable: false),
                    ops_risk_reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    last_verified_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verified_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    verification_method = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    verification_reference = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    sentinel_notified = table.Column<bool>(type: "boolean", nullable: false),
                    sentinel_notification_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    notes = table.Column<string>(type: "text", nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    updated_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_ops_contacts", x => x.contact_id);
                });

            migrationBuilder.CreateTable(
                name: "treasury_ops_outreach_logs",
                columns: table => new
                {
                    outreach_id = table.Column<string>(type: "text", nullable: false),
                    contact_id = table.Column<string>(type: "text", nullable: true),
                    country = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    institution_name = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    request_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    priority_level = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    requestor_identity = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    requestor_email = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    recipient_email = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    recipient_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    email_subject = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    email_body = table.Column<string>(type: "text", nullable: true),
                    email_sent = table.Column<bool>(type: "boolean", nullable: false),
                    email_sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    email_message_id = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    email_delivery_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    response_received = table.Column<bool>(type: "boolean", nullable: false),
                    response_received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    response_content = table.Column<string>(type: "text", nullable: true),
                    response_from = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    escalated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    escalation_contact_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    response_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breach_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_trail = table.Column<string>(type: "text", nullable: true),
                    lick_signature = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    lick_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_ops_outreach_logs", x => x.outreach_id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_anomaly_type",
                table: "audit_ledger_reanchor",
                column: "anomaly_type");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_beneficiary_id",
                table: "audit_ledger_reanchor",
                column: "beneficiary_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_created_at",
                table: "audit_ledger_reanchor",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_idempotency_key",
                table: "audit_ledger_reanchor",
                column: "idempotency_key",
                unique: true,
                filter: "[idempotency_key] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_kore_id",
                table: "audit_ledger_reanchor",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_operation_type_created_at",
                table: "audit_ledger_reanchor",
                columns: new[] { "operation_type", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_reanchor_job_id",
                table: "audit_ledger_reanchor",
                column: "reanchor_job_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_source_record_id",
                table: "audit_ledger_reanchor",
                column: "source_record_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_source_table",
                table: "audit_ledger_reanchor",
                column: "source_table");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_source_table_source_record_id",
                table: "audit_ledger_reanchor",
                columns: new[] { "source_table", "source_record_id" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_success",
                table: "audit_ledger_reanchor",
                column: "success");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_uetr",
                table: "audit_ledger_reanchor",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_audit_ledger_reanchor_vault_id",
                table: "audit_ledger_reanchor",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_action_type",
                table: "audit_sentinel_operators",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_audit_id",
                table: "audit_sentinel_operators",
                column: "audit_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_created_at",
                table: "audit_sentinel_operators",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_is_dry_run",
                table: "audit_sentinel_operators",
                column: "is_dry_run");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_operator_id",
                table: "audit_sentinel_operators",
                column: "operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_operator_id_action_type",
                table: "audit_sentinel_operators",
                columns: new[] { "operator_id", "action_type" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_operator_name",
                table: "audit_sentinel_operators",
                column: "operator_name");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_performed_by",
                table: "audit_sentinel_operators",
                column: "performed_by");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_prune_job_id",
                table: "audit_sentinel_operators",
                column: "prune_job_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_prune_job_id_created_at",
                table: "audit_sentinel_operators",
                columns: new[] { "prune_job_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_success",
                table: "audit_sentinel_operators",
                column: "success");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_account_number",
                table: "beneficiaries",
                column: "account_number");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_aml_status",
                table: "beneficiaries",
                column: "aml_status");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_beneficiary_id",
                table: "beneficiaries",
                column: "beneficiary_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_beneficiary_name",
                table: "beneficiaries",
                column: "beneficiary_name");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_country_code",
                table: "beneficiaries",
                column: "country_code");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_created_at",
                table: "beneficiaries",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_iban",
                table: "beneficiaries",
                column: "iban");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_is_active",
                table: "beneficiaries",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_kore_id",
                table: "beneficiaries",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_kyc_status",
                table: "beneficiaries",
                column: "kyc_status");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_swift_code",
                table: "beneficiaries",
                column: "swift_code");

            migrationBuilder.CreateIndex(
                name: "IX_beneficiaries_vault_id",
                table: "beneficiaries",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_anchor_status",
                table: "kore_id_anchors",
                column: "anchor_status");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_beneficiary_id",
                table: "kore_id_anchors",
                column: "beneficiary_id");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_created_at",
                table: "kore_id_anchors",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_iso20022_msg_id",
                table: "kore_id_anchors",
                column: "iso20022_msg_id");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_kore_id",
                table: "kore_id_anchors",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_kore_id_vault_id",
                table: "kore_id_anchors",
                columns: new[] { "kore_id", "vault_id" });

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_ledger_account_id",
                table: "kore_id_anchors",
                column: "ledger_account_id");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_mt103_reference",
                table: "kore_id_anchors",
                column: "mt103_reference");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_payment_id",
                table: "kore_id_anchors",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_uetr",
                table: "kore_id_anchors",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_uetr_kore_id",
                table: "kore_id_anchors",
                columns: new[] { "uetr", "kore_id" });

            migrationBuilder.CreateIndex(
                name: "IX_kore_id_anchors_vault_id",
                table: "kore_id_anchors",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_archive_category",
                table: "krpt_archive",
                column: "archive_category");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_archive_id",
                table: "krpt_archive",
                column: "archive_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_archived_at",
                table: "krpt_archive",
                column: "archived_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_cleanup_job_id",
                table: "krpt_archive",
                column: "cleanup_job_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_environment_id",
                table: "krpt_archive",
                column: "environment_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_event_id",
                table: "krpt_archive",
                column: "event_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_original_id",
                table: "krpt_archive",
                column: "original_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_original_record_id",
                table: "krpt_archive",
                column: "original_record_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_queue_item_id",
                table: "krpt_archive",
                column: "queue_item_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_record_type",
                table: "krpt_archive",
                column: "record_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_record_type_archived_at",
                table: "krpt_archive",
                columns: new[] { "record_type", "archived_at" });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_sentinel_operator_id",
                table: "krpt_archive",
                column: "sentinel_operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_trigger_id",
                table: "krpt_archive",
                column: "trigger_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_vault_id",
                table: "krpt_archive",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_created_at",
                table: "krpt_events",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_environment_id",
                table: "krpt_events",
                column: "environment_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_event_id",
                table: "krpt_events",
                column: "event_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_event_type",
                table: "krpt_events",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_incident_id",
                table: "krpt_events",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_is_archived",
                table: "krpt_events",
                column: "is_archived");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_is_archived_raised_at_utc",
                table: "krpt_events",
                columns: new[] { "is_archived", "raised_at_utc" });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_raised_at_utc",
                table: "krpt_events",
                column: "raised_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_sentinel_operator_id",
                table: "krpt_events",
                column: "sentinel_operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_status",
                table: "krpt_events",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_trigger_id",
                table: "krpt_events",
                column: "trigger_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_trigger_id_status",
                table: "krpt_events",
                columns: new[] { "trigger_id", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_vault_id",
                table: "krpt_events",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_action_type",
                table: "krpt_queue",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_created_at",
                table: "krpt_queue",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_environment_id",
                table: "krpt_queue",
                column: "environment_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_event_id",
                table: "krpt_queue",
                column: "event_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_is_archived",
                table: "krpt_queue",
                column: "is_archived");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_is_archived_status",
                table: "krpt_queue",
                columns: new[] { "is_archived", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_priority",
                table: "krpt_queue",
                column: "priority");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_queue_item_id",
                table: "krpt_queue",
                column: "queue_item_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_scheduled_at",
                table: "krpt_queue",
                column: "scheduled_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_sentinel_operator_id",
                table: "krpt_queue",
                column: "sentinel_operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_status",
                table: "krpt_queue",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_status_priority_scheduled_at",
                table: "krpt_queue",
                columns: new[] { "status", "priority", "scheduled_at" });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_trigger_id",
                table: "krpt_queue",
                column: "trigger_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_vault_id",
                table: "krpt_queue",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_created_at",
                table: "krpt_triggers",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_environment_id",
                table: "krpt_triggers",
                column: "environment_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_incident_id",
                table: "krpt_triggers",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_is_active",
                table: "krpt_triggers",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_is_active_is_archived",
                table: "krpt_triggers",
                columns: new[] { "is_active", "is_archived" });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_is_archived",
                table: "krpt_triggers",
                column: "is_archived");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_name",
                table: "krpt_triggers",
                column: "name");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_sentinel_operator_id",
                table: "krpt_triggers",
                column: "sentinel_operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_trigger_id",
                table: "krpt_triggers",
                column: "trigger_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_trigger_type",
                table: "krpt_triggers",
                column: "trigger_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_vault_id",
                table: "krpt_triggers",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_vault_id_is_active",
                table: "krpt_triggers",
                columns: new[] { "vault_id", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_alerts_alert_id",
                table: "sentinel_live_monitor_alerts",
                column: "alert_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_alerts_condition",
                table: "sentinel_live_monitor_alerts",
                column: "condition");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_alerts_condition_is_active",
                table: "sentinel_live_monitor_alerts",
                columns: new[] { "condition", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_alerts_correlation_id",
                table: "sentinel_live_monitor_alerts",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_alerts_is_active",
                table: "sentinel_live_monitor_alerts",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_alerts_raised_at",
                table: "sentinel_live_monitor_alerts",
                column: "raised_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_alerts_vault_id",
                table: "sentinel_live_monitor_alerts",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_artifacts_artifact_id",
                table: "sentinel_live_monitor_artifacts",
                column: "artifact_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_artifacts_artifact_type",
                table: "sentinel_live_monitor_artifacts",
                column: "artifact_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_artifacts_artifact_type_collected_at",
                table: "sentinel_live_monitor_artifacts",
                columns: new[] { "artifact_type", "collected_at" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_artifacts_collected_at",
                table: "sentinel_live_monitor_artifacts",
                column: "collected_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_artifacts_correlation_id",
                table: "sentinel_live_monitor_artifacts",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_artifacts_vault_id",
                table: "sentinel_live_monitor_artifacts",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_authority_chain_links_authority",
                table: "sentinel_live_monitor_authority_chain_links",
                column: "authority");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_authority_chain_links_chain_id",
                table: "sentinel_live_monitor_authority_chain_links",
                column: "chain_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_authority_chain_links_chain_id_positi~",
                table: "sentinel_live_monitor_authority_chain_links",
                columns: new[] { "chain_id", "position" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_authority_chain_links_is_valid",
                table: "sentinel_live_monitor_authority_chain_links",
                column: "is_valid");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_downstream_systems_is_active",
                table: "sentinel_live_monitor_downstream_systems",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_downstream_systems_status",
                table: "sentinel_live_monitor_downstream_systems",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_downstream_systems_status_is_active",
                table: "sentinel_live_monitor_downstream_systems",
                columns: new[] { "status", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_downstream_systems_system_id",
                table: "sentinel_live_monitor_downstream_systems",
                column: "system_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_recoveries_recovery_id",
                table: "sentinel_live_monitor_recoveries",
                column: "recovery_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_recoveries_started_at",
                table: "sentinel_live_monitor_recoveries",
                column: "started_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_recoveries_status",
                table: "sentinel_live_monitor_recoveries",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_recoveries_triggering_alert_id",
                table: "sentinel_live_monitor_recoveries",
                column: "triggering_alert_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_recoveries_triggering_condition",
                table: "sentinel_live_monitor_recoveries",
                column: "triggering_condition");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_recoveries_triggering_condition_status",
                table: "sentinel_live_monitor_recoveries",
                columns: new[] { "triggering_condition", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_states_health_status",
                table: "sentinel_live_monitor_states",
                column: "health_status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_states_monitor_mode",
                table: "sentinel_live_monitor_states",
                column: "monitor_mode");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_states_state_id",
                table: "sentinel_live_monitor_states",
                column: "state_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_monitor_states_timestamp",
                table: "sentinel_live_monitor_states",
                column: "timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_app_registration_id",
                table: "sentinel_operators",
                column: "app_registration_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_azure_principal_id",
                table: "sentinel_operators",
                column: "azure_principal_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_created_at",
                table: "sentinel_operators",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_email",
                table: "sentinel_operators",
                column: "email");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_active",
                table: "sentinel_operators",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_active_is_authorized",
                table: "sentinel_operators",
                columns: new[] { "is_active", "is_authorized" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_authorized",
                table: "sentinel_operators",
                column: "is_authorized");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_canonical_allowed",
                table: "sentinel_operators",
                column: "is_canonical_allowed");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_kore_identity_id",
                table: "sentinel_operators",
                column: "kore_identity_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_operator_id",
                table: "sentinel_operators",
                column: "operator_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_operator_name",
                table: "sentinel_operators",
                column: "operator_name");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_operator_type",
                table: "sentinel_operators",
                column: "operator_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_role",
                table: "sentinel_operators",
                column: "role");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_role_is_active",
                table: "sentinel_operators",
                columns: new[] { "role", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_service_principal_id",
                table: "sentinel_operators",
                column: "service_principal_id");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_contact_type",
                table: "treasury_ops_contacts",
                column: "contact_type");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_country",
                table: "treasury_ops_contacts",
                column: "country");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_country_institution_name",
                table: "treasury_ops_contacts",
                columns: new[] { "country", "institution_name" });

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_country_status",
                table: "treasury_ops_contacts",
                columns: new[] { "country", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_institution_name",
                table: "treasury_ops_contacts",
                column: "institution_name");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_ops_risk_flag",
                table: "treasury_ops_contacts",
                column: "ops_risk_flag");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_status",
                table: "treasury_ops_contacts",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_contacts_swift_code",
                table: "treasury_ops_contacts",
                column: "swift_code");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_contact_id",
                table: "treasury_ops_outreach_logs",
                column: "contact_id");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_contact_id_created_at",
                table: "treasury_ops_outreach_logs",
                columns: new[] { "contact_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_country",
                table: "treasury_ops_outreach_logs",
                column: "country");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_country_status",
                table: "treasury_ops_outreach_logs",
                columns: new[] { "country", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_institution_name",
                table: "treasury_ops_outreach_logs",
                column: "institution_name");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_priority_level",
                table: "treasury_ops_outreach_logs",
                column: "priority_level");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_request_type",
                table: "treasury_ops_outreach_logs",
                column: "request_type");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_request_type_status",
                table: "treasury_ops_outreach_logs",
                columns: new[] { "request_type", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_response_deadline",
                table: "treasury_ops_outreach_logs",
                column: "response_deadline");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_sla_breached",
                table: "treasury_ops_outreach_logs",
                column: "sla_breached");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_ops_outreach_logs_status",
                table: "treasury_ops_outreach_logs",
                column: "status");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "audit_ledger_reanchor");

            migrationBuilder.DropTable(
                name: "audit_sentinel_operators");

            migrationBuilder.DropTable(
                name: "beneficiaries");

            migrationBuilder.DropTable(
                name: "kore_id_anchors");

            migrationBuilder.DropTable(
                name: "krpt_archive");

            migrationBuilder.DropTable(
                name: "krpt_events");

            migrationBuilder.DropTable(
                name: "krpt_queue");

            migrationBuilder.DropTable(
                name: "krpt_triggers");

            migrationBuilder.DropTable(
                name: "sentinel_live_monitor_alerts");

            migrationBuilder.DropTable(
                name: "sentinel_live_monitor_artifacts");

            migrationBuilder.DropTable(
                name: "sentinel_live_monitor_authority_chain_links");

            migrationBuilder.DropTable(
                name: "sentinel_live_monitor_downstream_systems");

            migrationBuilder.DropTable(
                name: "sentinel_live_monitor_recoveries");

            migrationBuilder.DropTable(
                name: "sentinel_live_monitor_states");

            migrationBuilder.DropTable(
                name: "sentinel_operators");

            migrationBuilder.DropTable(
                name: "treasury_ops_contacts");

            migrationBuilder.DropTable(
                name: "treasury_ops_outreach_logs");
        }
    }
}
