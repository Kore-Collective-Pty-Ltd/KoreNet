using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddKRPTAndSentinelEntities : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // KRPT Triggers Table
            migrationBuilder.CreateTable(
                name: "krpt_triggers",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    trigger_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    environment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    condition_expression = table.Column<string>(type: "text", nullable: true),
                    action_payload = table.Column<string>(type: "text", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_archived = table.Column<bool>(type: "boolean", nullable: false),
                    archived_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    archived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    archive_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    last_fired_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    fire_count = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_triggers", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_trigger_id",
                table: "krpt_triggers",
                column: "trigger_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_name",
                table: "krpt_triggers",
                column: "name");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_trigger_type",
                table: "krpt_triggers",
                column: "trigger_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_vault_id",
                table: "krpt_triggers",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_environment_id",
                table: "krpt_triggers",
                column: "environment_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_incident_id",
                table: "krpt_triggers",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_sentinel_operator_id",
                table: "krpt_triggers",
                column: "sentinel_operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_is_active",
                table: "krpt_triggers",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_is_archived",
                table: "krpt_triggers",
                column: "is_archived");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_created_at",
                table: "krpt_triggers",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_is_active_is_archived",
                table: "krpt_triggers",
                columns: new[] { "is_active", "is_archived" });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_triggers_vault_id_is_active",
                table: "krpt_triggers",
                columns: new[] { "vault_id", "is_active" });

            // KRPT Events Table
            migrationBuilder.CreateTable(
                name: "krpt_events",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    event_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    event_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    environment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payload_json = table.Column<string>(type: "text", nullable: true),
                    result_json = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    is_archived = table.Column<bool>(type: "boolean", nullable: false),
                    archived_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    archived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    raised_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ingested_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    processed_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_events", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_event_id",
                table: "krpt_events",
                column: "event_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_trigger_id",
                table: "krpt_events",
                column: "trigger_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_event_type",
                table: "krpt_events",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_vault_id",
                table: "krpt_events",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_environment_id",
                table: "krpt_events",
                column: "environment_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_incident_id",
                table: "krpt_events",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_sentinel_operator_id",
                table: "krpt_events",
                column: "sentinel_operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_status",
                table: "krpt_events",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_is_archived",
                table: "krpt_events",
                column: "is_archived");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_raised_at_utc",
                table: "krpt_events",
                column: "raised_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_created_at",
                table: "krpt_events",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_events_trigger_id_status",
                table: "krpt_events",
                columns: new[] { "trigger_id", "status" });

            // KRPT Queue Table
            migrationBuilder.CreateTable(
                name: "krpt_queue",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    queue_item_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    event_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    action_payload = table.Column<string>(type: "text", nullable: true),
                    priority = table.Column<int>(type: "integer", nullable: false),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    environment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    result_json = table.Column<string>(type: "text", nullable: true),
                    error_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    max_retries = table.Column<int>(type: "integer", nullable: false),
                    is_archived = table.Column<bool>(type: "boolean", nullable: false),
                    archived_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    archived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    scheduled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    next_retry_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_queue", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_queue_item_id",
                table: "krpt_queue",
                column: "queue_item_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_trigger_id",
                table: "krpt_queue",
                column: "trigger_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_event_id",
                table: "krpt_queue",
                column: "event_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_action_type",
                table: "krpt_queue",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_vault_id",
                table: "krpt_queue",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_status",
                table: "krpt_queue",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_is_archived",
                table: "krpt_queue",
                column: "is_archived");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_scheduled_at",
                table: "krpt_queue",
                column: "scheduled_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_created_at",
                table: "krpt_queue",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_queue_status_priority_scheduled_at",
                table: "krpt_queue",
                columns: new[] { "status", "priority", "scheduled_at" });

            // KRPT Archive Table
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
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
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
                    cleanup_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    is_dry_run = table.Column<bool>(type: "boolean", nullable: false),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_krpt_archive", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_archive_id",
                table: "krpt_archive",
                column: "archive_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_original_id",
                table: "krpt_archive",
                column: "original_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_record_type",
                table: "krpt_archive",
                column: "record_type");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_trigger_id",
                table: "krpt_archive",
                column: "trigger_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_event_id",
                table: "krpt_archive",
                column: "event_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_vault_id",
                table: "krpt_archive",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_archive_category",
                table: "krpt_archive",
                column: "archive_category");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_archived_at",
                table: "krpt_archive",
                column: "archived_at");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_cleanup_job_id",
                table: "krpt_archive",
                column: "cleanup_job_id");

            migrationBuilder.CreateIndex(
                name: "IX_krpt_archive_record_type_archived_at",
                table: "krpt_archive",
                columns: new[] { "record_type", "archived_at" });

            // Sentinel Operators Table
            migrationBuilder.CreateTable(
                name: "sentinel_operators",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    display_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    operator_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_identity_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    azure_principal_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    app_registration_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    service_principal_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    api_key_hash = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    api_key_prefix = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    api_key_expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    access_token_hash = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    access_token_expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_authorized = table.Column<bool>(type: "boolean", nullable: false),
                    authorized_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    authorized_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    authorization_notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    is_canonical_allowed = table.Column<bool>(type: "boolean", nullable: false),
                    trust_level = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    permissions_json = table.Column<string>(type: "text", nullable: true),
                    last_activity_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_login_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    login_count = table.Column<int>(type: "integer", nullable: false),
                    disabled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    disabled_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    disable_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_operators", x => x.id);
                });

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
                name: "IX_sentinel_operators_email",
                table: "sentinel_operators",
                column: "email");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_role",
                table: "sentinel_operators",
                column: "role");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_kore_identity_id",
                table: "sentinel_operators",
                column: "kore_identity_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_active",
                table: "sentinel_operators",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_authorized",
                table: "sentinel_operators",
                column: "is_authorized");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_canonical_allowed",
                table: "sentinel_operators",
                column: "is_canonical_allowed");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_created_at",
                table: "sentinel_operators",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_operators_is_active_is_authorized",
                table: "sentinel_operators",
                columns: new[] { "is_active", "is_authorized" });

            // Audit Sentinel Operators Table
            migrationBuilder.CreateTable(
                name: "audit_sentinel_operators",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    audit_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    prune_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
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
                    reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    reason_category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    krpt_actions_reviewed = table.Column<int>(type: "integer", nullable: false),
                    krpt_anomalies_found = table.Column<int>(type: "integer", nullable: false),
                    krpt_review_notes = table.Column<string>(type: "text", nullable: true),
                    performed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    performed_by_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ceo_approval_required = table.Column<bool>(type: "boolean", nullable: false),
                    ceo_approved = table.Column<bool>(type: "boolean", nullable: false),
                    ceo_approved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ceo_approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    success = table.Column<bool>(type: "boolean", nullable: false),
                    error_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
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

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_audit_id",
                table: "audit_sentinel_operators",
                column: "audit_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_prune_job_id",
                table: "audit_sentinel_operators",
                column: "prune_job_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_operator_id",
                table: "audit_sentinel_operators",
                column: "operator_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_action_type",
                table: "audit_sentinel_operators",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_performed_by",
                table: "audit_sentinel_operators",
                column: "performed_by");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_created_at",
                table: "audit_sentinel_operators",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_operator_id_action_type",
                table: "audit_sentinel_operators",
                columns: new[] { "operator_id", "action_type" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_sentinel_operators_prune_job_id_created_at",
                table: "audit_sentinel_operators",
                columns: new[] { "prune_job_id", "created_at" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "audit_sentinel_operators");
            migrationBuilder.DropTable(name: "sentinel_operators");
            migrationBuilder.DropTable(name: "krpt_archive");
            migrationBuilder.DropTable(name: "krpt_queue");
            migrationBuilder.DropTable(name: "krpt_events");
            migrationBuilder.DropTable(name: "krpt_triggers");
        }
    }
}
