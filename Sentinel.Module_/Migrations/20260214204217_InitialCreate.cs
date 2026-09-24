using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Sentinel.Module.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "sentinel_internal");

            migrationBuilder.EnsureSchema(
                name: "sentinel");

            migrationBuilder.CreateTable(
                name: "pattern_tracker",
                schema: "sentinel_internal",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    rail_type = table.Column<int>(type: "integer", nullable: false),
                    counterparty = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    amount_band = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    pattern_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    occurrence_count = table.Column<long>(type: "bigint", nullable: false),
                    occurrences_24h = table.Column<int>(type: "integer", nullable: false),
                    occurrences_7d = table.Column<int>(type: "integer", nullable: false),
                    occurrences_30d = table.Column<int>(type: "integer", nullable: false),
                    avg_delay_seconds = table.Column<double>(type: "double precision", nullable: true),
                    max_delay_seconds = table.Column<long>(type: "bigint", nullable: true),
                    min_delay_seconds = table.Column<long>(type: "bigint", nullable: true),
                    stddev_delay_seconds = table.Column<double>(type: "double precision", nullable: true),
                    delay_frequency = table.Column<double>(type: "double precision", nullable: true),
                    first_occurrence_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    last_occurrence_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    is_flagged = table.Column<bool>(type: "boolean", nullable: false),
                    flag_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    flagged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    flag_threshold = table.Column<double>(type: "double precision", nullable: true),
                    sample_transaction_ids_json = table.Column<string>(type: "jsonb", nullable: true),
                    trend_direction = table.Column<int>(type: "integer", nullable: false),
                    trend_percentage_7d = table.Column<double>(type: "double precision", nullable: true),
                    statistics_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_pattern_tracker", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_transaction",
                schema: "sentinel",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    rail_type = table.Column<int>(type: "integer", nullable: false),
                    direction = table.Column<int>(type: "integer", nullable: false),
                    external_primary_reference = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    bank_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    provider_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    current_state = table.Column<int>(type: "integer", nullable: false),
                    state_version = table.Column<int>(type: "integer", nullable: false),
                    source_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    target_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sender_institution = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    sender_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    receiver_institution = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    receiver_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    originator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    originator_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    counterparty = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    remittance_info = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    escalation_tier = table.Column<int>(type: "integer", nullable: false),
                    is_frozen = table.Column<bool>(type: "boolean", nullable: false),
                    freeze_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    frozen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_transaction", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "divergence_record",
                schema: "sentinel_internal",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    intended_state = table.Column<int>(type: "integer", nullable: false),
                    observed_state = table.Column<int>(type: "integer", nullable: false),
                    detected_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    duration_seconds = table.Column<long>(type: "bigint", nullable: true),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    rail_type = table.Column<int>(type: "integer", nullable: false),
                    counterparty = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    amount_band = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    root_cause = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_divergence_record", x => x.id);
                    table.ForeignKey(
                        name: "FK_divergence_record_sentinel_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "sentinel",
                        principalTable: "sentinel_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "external_observation",
                schema: "sentinel",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    evidence_type = table.Column<int>(type: "integer", nullable: false),
                    source = table.Column<int>(type: "integer", nullable: false),
                    observed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    payload_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    raw_payload = table.Column<byte[]>(type: "bytea", nullable: true),
                    content_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payload_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    external_reference = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    is_parsed = table.Column<bool>(type: "boolean", nullable: false),
                    parsed_data_json = table.Column<string>(type: "jsonb", nullable: true),
                    parse_error = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    qualifies_for_transition = table.Column<bool>(type: "boolean", nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    source_ip = table.Column<string>(type: "character varying(45)", maxLength: 45, nullable: true),
                    user_agent = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    is_system_generated = table.Column<bool>(type: "boolean", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_external_observation", x => x.id);
                    table.ForeignKey(
                        name: "FK_external_observation_sentinel_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "sentinel",
                        principalTable: "sentinel_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "incident_pack",
                schema: "sentinel",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    pack_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    escalation_tier = table.Column<int>(type: "integer", nullable: false),
                    generated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    pack_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    json_content = table.Column<string>(type: "jsonb", nullable: false),
                    pdf_content = table.Column<byte[]>(type: "bytea", nullable: true),
                    pdf_size_bytes = table.Column<long>(type: "bigint", nullable: true),
                    pdf_blob_path = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    transaction_summary = table.Column<string>(type: "character varying(4000)", maxLength: 4000, nullable: false),
                    state_timeline_json = table.Column<string>(type: "jsonb", nullable: false),
                    evidence_table_json = table.Column<string>(type: "jsonb", nullable: false),
                    missing_evidence_json = table.Column<string>(type: "jsonb", nullable: false),
                    factual_ask = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    target_entity = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    target_contact_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    is_sent = table.Column<bool>(type: "boolean", nullable: false),
                    sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sent_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_incident_pack", x => x.id);
                    table.ForeignKey(
                        name: "FK_incident_pack_sentinel_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "sentinel",
                        principalTable: "sentinel_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "expected_evidence",
                schema: "sentinel",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    evidence_type = table.Column<int>(type: "integer", nullable: false),
                    status = table.Column<int>(type: "integer", nullable: false),
                    due_by_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_minutes = table.Column<int>(type: "integer", nullable: false),
                    rail_type = table.Column<int>(type: "integer", nullable: false),
                    sla_profile = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    observed_evidence_id = table.Column<Guid>(type: "uuid", nullable: true),
                    observed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    status_updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    timeout_breach_recorded = table.Column<bool>(type: "boolean", nullable: false),
                    timeout_breach_evidence_id = table.Column<Guid>(type: "uuid", nullable: true),
                    timeout_breach_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_expected_evidence", x => x.id);
                    table.ForeignKey(
                        name: "FK_expected_evidence_external_observation_observed_evidence_id",
                        column: x => x.observed_evidence_id,
                        principalSchema: "sentinel",
                        principalTable: "external_observation",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_expected_evidence_external_observation_timeout_breach_evide~",
                        column: x => x.timeout_breach_evidence_id,
                        principalSchema: "sentinel",
                        principalTable: "external_observation",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_expected_evidence_sentinel_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "sentinel",
                        principalTable: "sentinel_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "transaction_state_transition",
                schema: "sentinel",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    from_state = table.Column<int>(type: "integer", nullable: false),
                    to_state = table.Column<int>(type: "integer", nullable: false),
                    state_version = table.Column<int>(type: "integer", nullable: false),
                    evidence_id = table.Column<Guid>(type: "uuid", nullable: true),
                    timeout_evidence_id = table.Column<Guid>(type: "uuid", nullable: true),
                    trigger = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    actor = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    transitioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    record_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    previous_record_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_transaction_state_transition", x => x.id);
                    table.ForeignKey(
                        name: "FK_transaction_state_transition_external_observation_evidence_~",
                        column: x => x.evidence_id,
                        principalSchema: "sentinel",
                        principalTable: "external_observation",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_transaction_state_transition_external_observation_timeout_e~",
                        column: x => x.timeout_evidence_id,
                        principalSchema: "sentinel",
                        principalTable: "external_observation",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_transaction_state_transition_sentinel_transaction_transacti~",
                        column: x => x.transaction_id,
                        principalSchema: "sentinel",
                        principalTable: "sentinel_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "escalation_task",
                schema: "sentinel",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    task_type = table.Column<int>(type: "integer", nullable: false),
                    status = table.Column<int>(type: "integer", nullable: false),
                    severity = table.Column<int>(type: "integer", nullable: false),
                    escalation_tier = table.Column<int>(type: "integer", nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    due_by_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    assigned_to = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    target_entity = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    target_contact_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    trigger_evidence_id = table.Column<Guid>(type: "uuid", nullable: true),
                    trigger_expected_evidence_id = table.Column<Guid>(type: "uuid", nullable: true),
                    incident_pack_id = table.Column<Guid>(type: "uuid", nullable: true),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completion_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    failure_reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    max_retries = table.Column<int>(type: "integer", nullable: false),
                    requires_approval = table.Column<bool>(type: "boolean", nullable: false),
                    approved_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_escalation_task", x => x.id);
                    table.ForeignKey(
                        name: "FK_escalation_task_expected_evidence_trigger_expected_evidence~",
                        column: x => x.trigger_expected_evidence_id,
                        principalSchema: "sentinel",
                        principalTable: "expected_evidence",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_escalation_task_external_observation_trigger_evidence_id",
                        column: x => x.trigger_evidence_id,
                        principalSchema: "sentinel",
                        principalTable: "external_observation",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_escalation_task_incident_pack_incident_pack_id",
                        column: x => x.incident_pack_id,
                        principalSchema: "sentinel",
                        principalTable: "incident_pack",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_escalation_task_sentinel_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "sentinel",
                        principalTable: "sentinel_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_event",
                schema: "sentinel",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<Guid>(type: "uuid", nullable: true),
                    event_type = table.Column<int>(type: "integer", nullable: false),
                    severity = table.Column<int>(type: "integer", nullable: false),
                    occurred_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    actor = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    evidence_id = table.Column<Guid>(type: "uuid", nullable: true),
                    state_transition_id = table.Column<Guid>(type: "uuid", nullable: true),
                    escalation_task_id = table.Column<Guid>(type: "uuid", nullable: true),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    previous_state = table.Column<int>(type: "integer", nullable: true),
                    new_state = table.Column<int>(type: "integer", nullable: true),
                    escalation_tier = table.Column<int>(type: "integer", nullable: true),
                    event_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    event_data_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_event", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_event_external_observation_evidence_id",
                        column: x => x.evidence_id,
                        principalSchema: "sentinel",
                        principalTable: "external_observation",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_sentinel_event_sentinel_transaction_transaction_id",
                        column: x => x.transaction_id,
                        principalSchema: "sentinel",
                        principalTable: "sentinel_transaction",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_sentinel_event_transaction_state_transition_state_transitio~",
                        column: x => x.state_transition_id,
                        principalSchema: "sentinel",
                        principalTable: "transaction_state_transition",
                        principalColumn: "id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_divergence_record_detected_at",
                schema: "sentinel_internal",
                table: "divergence_record",
                column: "detected_at");

            migrationBuilder.CreateIndex(
                name: "IX_divergence_record_intended_state",
                schema: "sentinel_internal",
                table: "divergence_record",
                column: "intended_state");

            migrationBuilder.CreateIndex(
                name: "IX_divergence_record_observed_state",
                schema: "sentinel_internal",
                table: "divergence_record",
                column: "observed_state");

            migrationBuilder.CreateIndex(
                name: "IX_divergence_record_rail_type",
                schema: "sentinel_internal",
                table: "divergence_record",
                column: "rail_type");

            migrationBuilder.CreateIndex(
                name: "IX_divergence_record_transaction_id",
                schema: "sentinel_internal",
                table: "divergence_record",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_created_at",
                schema: "sentinel",
                table: "escalation_task",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_due_by_utc",
                schema: "sentinel",
                table: "escalation_task",
                column: "due_by_utc");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_incident_pack_id",
                schema: "sentinel",
                table: "escalation_task",
                column: "incident_pack_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_severity",
                schema: "sentinel",
                table: "escalation_task",
                column: "severity");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_status",
                schema: "sentinel",
                table: "escalation_task",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_task_type",
                schema: "sentinel",
                table: "escalation_task",
                column: "task_type");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_transaction_id",
                schema: "sentinel",
                table: "escalation_task",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_trigger_evidence_id",
                schema: "sentinel",
                table: "escalation_task",
                column: "trigger_evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_escalation_task_trigger_expected_evidence_id",
                schema: "sentinel",
                table: "escalation_task",
                column: "trigger_expected_evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_expected_evidence_due_by_utc",
                schema: "sentinel",
                table: "expected_evidence",
                column: "due_by_utc");

            migrationBuilder.CreateIndex(
                name: "IX_expected_evidence_evidence_type",
                schema: "sentinel",
                table: "expected_evidence",
                column: "evidence_type");

            migrationBuilder.CreateIndex(
                name: "IX_expected_evidence_observed_evidence_id",
                schema: "sentinel",
                table: "expected_evidence",
                column: "observed_evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_expected_evidence_status",
                schema: "sentinel",
                table: "expected_evidence",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_expected_evidence_timeout_breach_evidence_id",
                schema: "sentinel",
                table: "expected_evidence",
                column: "timeout_breach_evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_expected_evidence_transaction_id",
                schema: "sentinel",
                table: "expected_evidence",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_expected_evidence_txn_type",
                schema: "sentinel",
                table: "expected_evidence",
                columns: new[] { "transaction_id", "evidence_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_external_observation_dedup",
                schema: "sentinel",
                table: "external_observation",
                columns: new[] { "transaction_id", "evidence_type", "payload_hash" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_external_observation_evidence_type",
                schema: "sentinel",
                table: "external_observation",
                column: "evidence_type");

            migrationBuilder.CreateIndex(
                name: "IX_external_observation_observed_at",
                schema: "sentinel",
                table: "external_observation",
                column: "observed_at");

            migrationBuilder.CreateIndex(
                name: "IX_external_observation_payload_hash",
                schema: "sentinel",
                table: "external_observation",
                column: "payload_hash");

            migrationBuilder.CreateIndex(
                name: "IX_external_observation_source",
                schema: "sentinel",
                table: "external_observation",
                column: "source");

            migrationBuilder.CreateIndex(
                name: "IX_external_observation_transaction_id",
                schema: "sentinel",
                table: "external_observation",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_incident_pack_generated_at",
                schema: "sentinel",
                table: "incident_pack",
                column: "generated_at");

            migrationBuilder.CreateIndex(
                name: "IX_incident_pack_pack_hash",
                schema: "sentinel",
                table: "incident_pack",
                column: "pack_hash");

            migrationBuilder.CreateIndex(
                name: "IX_incident_pack_pack_type",
                schema: "sentinel",
                table: "incident_pack",
                column: "pack_type");

            migrationBuilder.CreateIndex(
                name: "IX_incident_pack_transaction_id",
                schema: "sentinel",
                table: "incident_pack",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_pattern_tracker_amount_band",
                schema: "sentinel_internal",
                table: "pattern_tracker",
                column: "amount_band");

            migrationBuilder.CreateIndex(
                name: "IX_pattern_tracker_composite",
                schema: "sentinel_internal",
                table: "pattern_tracker",
                columns: new[] { "rail_type", "counterparty", "amount_band", "pattern_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_pattern_tracker_counterparty",
                schema: "sentinel_internal",
                table: "pattern_tracker",
                column: "counterparty");

            migrationBuilder.CreateIndex(
                name: "IX_pattern_tracker_last_occurrence_at",
                schema: "sentinel_internal",
                table: "pattern_tracker",
                column: "last_occurrence_at");

            migrationBuilder.CreateIndex(
                name: "IX_pattern_tracker_pattern_type",
                schema: "sentinel_internal",
                table: "pattern_tracker",
                column: "pattern_type");

            migrationBuilder.CreateIndex(
                name: "IX_pattern_tracker_rail_type",
                schema: "sentinel_internal",
                table: "pattern_tracker",
                column: "rail_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_event_correlation_id",
                schema: "sentinel",
                table: "sentinel_event",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_event_event_type",
                schema: "sentinel",
                table: "sentinel_event",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_event_evidence_id",
                schema: "sentinel",
                table: "sentinel_event",
                column: "evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_event_occurred_at",
                schema: "sentinel",
                table: "sentinel_event",
                column: "occurred_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_event_severity",
                schema: "sentinel",
                table: "sentinel_event",
                column: "severity");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_event_state_transition_id",
                schema: "sentinel",
                table: "sentinel_event",
                column: "state_transition_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_event_transaction_id",
                schema: "sentinel",
                table: "sentinel_event",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_transaction_created_at",
                schema: "sentinel",
                table: "sentinel_transaction",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_transaction_current_state",
                schema: "sentinel",
                table: "sentinel_transaction",
                column: "current_state");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_transaction_direction",
                schema: "sentinel",
                table: "sentinel_transaction",
                column: "direction");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_transaction_external_primary_reference",
                schema: "sentinel",
                table: "sentinel_transaction",
                column: "external_primary_reference");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_transaction_kore_id",
                schema: "sentinel",
                table: "sentinel_transaction",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_transaction_rail_type",
                schema: "sentinel",
                table: "sentinel_transaction",
                column: "rail_type");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_state_transition_correlation_id",
                schema: "sentinel",
                table: "transaction_state_transition",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_state_transition_evidence_id",
                schema: "sentinel",
                table: "transaction_state_transition",
                column: "evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_state_transition_timeout_evidence_id",
                schema: "sentinel",
                table: "transaction_state_transition",
                column: "timeout_evidence_id");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_state_transition_to_state",
                schema: "sentinel",
                table: "transaction_state_transition",
                column: "to_state");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_state_transition_transaction_id",
                schema: "sentinel",
                table: "transaction_state_transition",
                column: "transaction_id");

            migrationBuilder.CreateIndex(
                name: "IX_transaction_state_transition_transitioned_at",
                schema: "sentinel",
                table: "transaction_state_transition",
                column: "transitioned_at");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "divergence_record",
                schema: "sentinel_internal");

            migrationBuilder.DropTable(
                name: "escalation_task",
                schema: "sentinel");

            migrationBuilder.DropTable(
                name: "pattern_tracker",
                schema: "sentinel_internal");

            migrationBuilder.DropTable(
                name: "sentinel_event",
                schema: "sentinel");

            migrationBuilder.DropTable(
                name: "expected_evidence",
                schema: "sentinel");

            migrationBuilder.DropTable(
                name: "incident_pack",
                schema: "sentinel");

            migrationBuilder.DropTable(
                name: "transaction_state_transition",
                schema: "sentinel");

            migrationBuilder.DropTable(
                name: "external_observation",
                schema: "sentinel");

            migrationBuilder.DropTable(
                name: "sentinel_transaction",
                schema: "sentinel");
        }
    }
}
