using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class AddRailSyncSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Rail Sync + Matching + Reconciliation Control Plane (Version 7.7.7)
            // Per Rail Sync specification: Rail-agnostic, deterministic, survivable reconciliation
            // Design Constraints:
            // - Eventual Consistency with Exactly-Once Effects
            // - Deterministic Replay from Append-Only Event Log
            // - Rail-Agnostic Canonical Model
            // - Survivability Invariants

            // Create railsync schema
            migrationBuilder.EnsureSchema(name: "railsync");

            // ============================================================================
            // Table 1: canonical_payment - Source of truth for all payments
            // ============================================================================
            migrationBuilder.CreateTable(
                name: "canonical_payment",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    direction = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    corridor = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    expected_gross_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: false),
                    expected_net_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    payer_identifier = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    payer_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    payer_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payer_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    payee_identifier = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    payee_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    payee_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    payee_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    sending_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    receiving_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    value_date_expected = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    value_date_actual = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    classification = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    booking_instruction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    risk_flags = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    finality_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    economic_finality = table.Column<bool>(type: "boolean", nullable: false),
                    rail_sync_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    source_rail = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    fee_type = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    total_fees = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    nostro_account_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    gl_account_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_account_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    nostro_posted = table.Column<bool>(type: "boolean", nullable: false),
                    gl_posted = table.Column<bool>(type: "boolean", nullable: false),
                    subledger_posted = table.Column<bool>(type: "boolean", nullable: false),
                    last_reconciled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reconciliation_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_canonical_payment", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_kore_id",
                schema: "railsync",
                table: "canonical_payment",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_uetr",
                schema: "railsync",
                table: "canonical_payment",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_direction",
                schema: "railsync",
                table: "canonical_payment",
                column: "direction");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_corridor",
                schema: "railsync",
                table: "canonical_payment",
                column: "corridor");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_finality_state",
                schema: "railsync",
                table: "canonical_payment",
                column: "finality_state");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_classification",
                schema: "railsync",
                table: "canonical_payment",
                column: "classification");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_value_date_expected",
                schema: "railsync",
                table: "canonical_payment",
                column: "value_date_expected");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_created_at",
                schema: "railsync",
                table: "canonical_payment",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_economic_finality",
                schema: "railsync",
                table: "canonical_payment",
                column: "economic_finality");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_rail_sync_state",
                schema: "railsync",
                table: "canonical_payment",
                column: "rail_sync_state");

            // ============================================================================
            // Table 2: external_event - Append-only event log for all external events
            // ============================================================================
            migrationBuilder.CreateTable(
                name: "external_event",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    event_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    event_time_raw = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    raw_payload = table.Column<string>(type: "jsonb", nullable: false),
                    normalized_payload = table.Column<string>(type: "jsonb", nullable: true),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sender_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    receiver_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    sender_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    receiver_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    transaction_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    statement_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    statement_line_index = table.Column<int>(type: "integer", nullable: true),
                    processed = table.Column<bool>(type: "boolean", nullable: false),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    processing_error = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_external_event", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_external_event_idempotency_key",
                schema: "railsync",
                table: "external_event",
                column: "idempotency_key",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_external_event_source",
                schema: "railsync",
                table: "external_event",
                column: "source");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_event_type",
                schema: "railsync",
                table: "external_event",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_received_at",
                schema: "railsync",
                table: "external_event",
                column: "received_at");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_event_time_raw",
                schema: "railsync",
                table: "external_event",
                column: "event_time_raw");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_processed",
                schema: "railsync",
                table: "external_event",
                column: "processed");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_source_event_type",
                schema: "railsync",
                table: "external_event",
                columns: new[] { "source", "event_type" });

            migrationBuilder.CreateIndex(
                name: "IX_external_event_source_received_at",
                schema: "railsync",
                table: "external_event",
                columns: new[] { "source", "received_at" });

            // ============================================================================
            // Table 3: artifact_link - Many-to-many mapping between artifacts and payments
            // ============================================================================
            migrationBuilder.CreateTable(
                name: "artifact_link",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    external_event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    match_strength = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    match_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    confidence_score = table.Column<decimal>(type: "numeric(5,4)", precision: 5, scale: 4, nullable: false),
                    matching_tier = table.Column<int>(type: "integer", nullable: false),
                    matched_values_json = table.Column<string>(type: "jsonb", nullable: true),
                    amount_variance = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    variance_reason = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    variance_within_tolerance = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    verified = table.Column<bool>(type: "boolean", nullable: false),
                    verified_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verified_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    disputed = table.Column<bool>(type: "boolean", nullable: false),
                    dispute_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_artifact_link", x => x.id);
                    table.ForeignKey(
                        name: "FK_artifact_link_canonical_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "railsync",
                        principalTable: "canonical_payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_artifact_link_external_event_external_event_id",
                        column: x => x.external_event_id,
                        principalSchema: "railsync",
                        principalTable: "external_event",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_artifact_link_payment_id",
                schema: "railsync",
                table: "artifact_link",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_artifact_link_external_event_id",
                schema: "railsync",
                table: "artifact_link",
                column: "external_event_id");

            migrationBuilder.CreateIndex(
                name: "IX_artifact_link_match_strength",
                schema: "railsync",
                table: "artifact_link",
                column: "match_strength");

            migrationBuilder.CreateIndex(
                name: "IX_artifact_link_confidence_score",
                schema: "railsync",
                table: "artifact_link",
                column: "confidence_score");

            migrationBuilder.CreateIndex(
                name: "IX_artifact_link_created_at",
                schema: "railsync",
                table: "artifact_link",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_artifact_link_payment_id_external_event_id",
                schema: "railsync",
                table: "artifact_link",
                columns: new[] { "payment_id", "external_event_id" },
                unique: true);

            // ============================================================================
            // Table 4: reconciliation_break - Tracks all breaks/exceptions
            // ============================================================================
            migrationBuilder.CreateTable(
                name: "reconciliation_break",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    break_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    break_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: true),
                    severity = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    status = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    owner_queue = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    opened_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    age_bucket = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    description = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    expected_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    actual_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    amount_variance = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    evidence_bundle_json = table.Column<string>(type: "jsonb", nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    waived = table.Column<bool>(type: "boolean", nullable: false),
                    waived_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    waived_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalation_count = table.Column<int>(type: "integer", nullable: false),
                    current_escalation_level = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    last_escalated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_trail_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconciliation_break", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconciliation_break_canonical_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "railsync",
                        principalTable: "canonical_payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_break_type",
                schema: "railsync",
                table: "reconciliation_break",
                column: "break_type");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_severity",
                schema: "railsync",
                table: "reconciliation_break",
                column: "severity");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_status",
                schema: "railsync",
                table: "reconciliation_break",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_owner_queue",
                schema: "railsync",
                table: "reconciliation_break",
                column: "owner_queue");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_opened_at",
                schema: "railsync",
                table: "reconciliation_break",
                column: "opened_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_sla_deadline",
                schema: "railsync",
                table: "reconciliation_break",
                column: "sla_deadline");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_age_bucket",
                schema: "railsync",
                table: "reconciliation_break",
                column: "age_bucket");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_payment_id",
                schema: "railsync",
                table: "reconciliation_break",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_status_severity",
                schema: "railsync",
                table: "reconciliation_break",
                columns: new[] { "status", "severity" });

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_status_sla_deadline",
                schema: "railsync",
                table: "reconciliation_break",
                columns: new[] { "status", "sla_deadline" });

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_owner_queue_status",
                schema: "railsync",
                table: "reconciliation_break",
                columns: new[] { "owner_queue", "status" });

            // ============================================================================
            // Table 5: idempotency_key - Persistent dedupe store
            // ============================================================================
            migrationBuilder.CreateTable(
                name: "idempotency_key",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    event_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    key_components_json = table.Column<string>(type: "jsonb", nullable: true),
                    first_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    last_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    occurrence_count = table.Column<int>(type: "integer", nullable: false),
                    canonical_payment_id = table.Column<Guid>(type: "uuid", nullable: true),
                    processing_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_idempotency_key", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_idempotency_key_idempotency_key",
                schema: "railsync",
                table: "idempotency_key",
                column: "idempotency_key",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_idempotency_key_source",
                schema: "railsync",
                table: "idempotency_key",
                column: "source");

            migrationBuilder.CreateIndex(
                name: "IX_idempotency_key_event_type",
                schema: "railsync",
                table: "idempotency_key",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_idempotency_key_first_seen_at",
                schema: "railsync",
                table: "idempotency_key",
                column: "first_seen_at");

            migrationBuilder.CreateIndex(
                name: "IX_idempotency_key_source_event_type",
                schema: "railsync",
                table: "idempotency_key",
                columns: new[] { "source", "event_type" });

            // ============================================================================
            // Table 6: evidence_bundle - Comprehensive audit package for payments
            // ============================================================================
            migrationBuilder.CreateTable(
                name: "evidence_bundle",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    bundle_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    bundle_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    external_events_json = table.Column<string>(type: "jsonb", nullable: true),
                    settlement_confirmations_json = table.Column<string>(type: "jsonb", nullable: true),
                    statement_lines_json = table.Column<string>(type: "jsonb", nullable: true),
                    gl_postings_json = table.Column<string>(type: "jsonb", nullable: true),
                    subledger_postings_json = table.Column<string>(type: "jsonb", nullable: true),
                    matching_decisions_json = table.Column<string>(type: "jsonb", nullable: true),
                    break_history_json = table.Column<string>(type: "jsonb", nullable: true),
                    state_transitions_json = table.Column<string>(type: "jsonb", nullable: true),
                    reversals_json = table.Column<string>(type: "jsonb", nullable: true),
                    compliance_checks_json = table.Column<string>(type: "jsonb", nullable: true),
                    risk_assessments_json = table.Column<string>(type: "jsonb", nullable: true),
                    timeline_json = table.Column<string>(type: "jsonb", nullable: true),
                    summary_json = table.Column<string>(type: "jsonb", nullable: true),
                    exported_for_audit = table.Column<bool>(type: "boolean", nullable: false),
                    audit_export_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_export_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    exported_for_regulator = table.Column<bool>(type: "boolean", nullable: false),
                    regulator_export_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    regulator_export_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    exported_for_discovery = table.Column<bool>(type: "boolean", nullable: false),
                    discovery_export_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    discovery_case_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    legal_hold = table.Column<bool>(type: "boolean", nullable: false),
                    legal_hold_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    retention_until = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_evidence_bundle", x => x.id);
                    table.ForeignKey(
                        name: "FK_evidence_bundle_canonical_payment_payment_id",
                        column: x => x.payment_id,
                        principalSchema: "railsync",
                        principalTable: "canonical_payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_evidence_bundle_payment_id",
                schema: "railsync",
                table: "evidence_bundle",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_bundle_bundle_type",
                schema: "railsync",
                table: "evidence_bundle",
                column: "bundle_type");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_bundle_created_at",
                schema: "railsync",
                table: "evidence_bundle",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_bundle_exported_for_audit",
                schema: "railsync",
                table: "evidence_bundle",
                column: "exported_for_audit");

            migrationBuilder.CreateIndex(
                name: "IX_evidence_bundle_exported_for_regulator",
                schema: "railsync",
                table: "evidence_bundle",
                column: "exported_for_regulator");

            // ============================================================================
            // Table 7: reversal - Tracks reversals, returns, and recalls
            // ============================================================================
            migrationBuilder.CreateTable(
                name: "reversal",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    reversal_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    original_payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    reversal_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    reason_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    reason_description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    original_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: false),
                    original_currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    recovered_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    recovery_confirmed = table.Column<bool>(type: "boolean", nullable: false),
                    recovery_confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    recovery_evidence_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    initiated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    external_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    break_id = table.Column<Guid>(type: "uuid", nullable: true),
                    ledger_updated = table.Column<bool>(type: "boolean", nullable: false),
                    ledger_updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reversal", x => x.id);
                    table.ForeignKey(
                        name: "FK_reversal_canonical_payment_original_payment_id",
                        column: x => x.original_payment_id,
                        principalSchema: "railsync",
                        principalTable: "canonical_payment",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_reversal_reconciliation_break_break_id",
                        column: x => x.break_id,
                        principalSchema: "railsync",
                        principalTable: "reconciliation_break",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateIndex(
                name: "IX_reversal_original_payment_id",
                schema: "railsync",
                table: "reversal",
                column: "original_payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_reversal_type",
                schema: "railsync",
                table: "reversal",
                column: "reversal_type");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_status",
                schema: "railsync",
                table: "reversal",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_created_at",
                schema: "railsync",
                table: "reversal",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_recovery_confirmed",
                schema: "railsync",
                table: "reversal",
                column: "recovery_confirmed");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_break_id",
                schema: "railsync",
                table: "reversal",
                column: "break_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "reversal", schema: "railsync");
            migrationBuilder.DropTable(name: "evidence_bundle", schema: "railsync");
            migrationBuilder.DropTable(name: "idempotency_key", schema: "railsync");
            migrationBuilder.DropTable(name: "reconciliation_break", schema: "railsync");
            migrationBuilder.DropTable(name: "artifact_link", schema: "railsync");
            migrationBuilder.DropTable(name: "external_event", schema: "railsync");
            migrationBuilder.DropTable(name: "canonical_payment", schema: "railsync");
        }
    }
}
