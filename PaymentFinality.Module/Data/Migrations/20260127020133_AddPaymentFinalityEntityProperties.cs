using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace PaymentFinality.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddPaymentFinalityEntityProperties : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "finality");

            migrationBuilder.CreateTable(
                name: "payment_finality",
                schema: "finality",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    trn = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    state_entered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    rail = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    booking_class = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    posting_gl_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    subledger_target = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    asset_classification = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    legal_ownership_class = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    compliance_state = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    interbank_settled = table.Column<bool>(type: "boolean", nullable: false),
                    interbank_settled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    interbank_settlement_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    processor_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    instruction_accepted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    nostro_confirmed = table.Column<bool>(type: "boolean", nullable: false),
                    nostro_confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    nostro_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    nostro_statement_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_system = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    settlement_artifact_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    settlement_artifact_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    treasury_booked = table.Column<bool>(type: "boolean", nullable: false),
                    treasury_booked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    treasury_booking_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    gl_posted = table.Column<bool>(type: "boolean", nullable: false),
                    gl_posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    gl_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_posted = table.Column<bool>(type: "boolean", nullable: false),
                    subledger_posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    subledger_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reconciled = table.Column<bool>(type: "boolean", nullable: false),
                    reconciled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reconciliation_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    nostro_gl_balanced = table.Column<bool>(type: "boolean", nullable: false),
                    gl_subledger_balanced = table.Column<bool>(type: "boolean", nullable: false),
                    economically_final = table.Column<bool>(type: "boolean", nullable: false),
                    economically_final_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    client_can_withdraw = table.Column<bool>(type: "boolean", nullable: false),
                    client_can_pledge = table.Column<bool>(type: "boolean", nullable: false),
                    funds_visible_in_portal = table.Column<bool>(type: "boolean", nullable: false),
                    funds_not_reversible = table.Column<bool>(type: "boolean", nullable: false),
                    legal_ownership_established = table.Column<bool>(type: "boolean", nullable: false),
                    legal_ownership_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    legal_ownership_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    legal_ownership_established_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    customer_status_frozen = table.Column<bool>(type: "boolean", nullable: false),
                    sla_interbank_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    interbank_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_gl_posting_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    gl_posting_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_subledger_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    subledger_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_reconciliation_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reconciliation_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breach_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_breached_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    escalated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    source_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    target_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sender_institution = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    receiver_institution = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    customer_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_artifact_data = table.Column<byte[]>(type: "bytea", nullable: true),
                    imad = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    omad = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    chips_ref = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    legal_basis = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    is_visible_in_portal = table.Column<bool>(type: "boolean", nullable: true),
                    portal_visibility_updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    transition_count = table.Column<int>(type: "integer", nullable: false),
                    evidence_pack_id = table.Column<Guid>(type: "uuid", nullable: true),
                    booking_instruction_id = table.Column<Guid>(type: "uuid", nullable: true),
                    reconciliation_record_id = table.Column<Guid>(type: "uuid", nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment_finality", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "booking_instruction",
                schema: "finality",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_finality_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    posting_gl_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    subledger_target = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    asset_classification = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    legal_ownership_class = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    compliance_state = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    booking_class = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    requires_human_review = table.Column<bool>(type: "boolean", nullable: false),
                    human_review_completed = table.Column<bool>(type: "boolean", nullable: false),
                    reviewed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    review_notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    human_review_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    validated = table.Column<bool>(type: "boolean", nullable: false),
                    validated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    validation_errors = table.Column<string>(type: "jsonb", nullable: true),
                    approved = table.Column<bool>(type: "boolean", nullable: false),
                    approved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    rejection_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    executed = table.Column<bool>(type: "boolean", nullable: false),
                    executed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    gl_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    source_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    originator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    originator_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_booking_instruction", x => x.id);
                    table.ForeignKey(
                        name: "FK_booking_instruction_payment_finality_payment_finality_id",
                        column: x => x.payment_finality_id,
                        principalSchema: "finality",
                        principalTable: "payment_finality",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "payment_finality_transition",
                schema: "finality",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_finality_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    from_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    to_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    trigger = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    transitioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    actor = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    actor_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    settlement_artifact_ref = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    settlement_artifact_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    gl_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reconciliation_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    evidence_refs = table.Column<string>(type: "jsonb", nullable: true),
                    evidence_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    validated = table.Column<bool>(type: "boolean", nullable: false),
                    validated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    validation_result = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    validation_errors = table.Column<string>(type: "jsonb", nullable: true),
                    lick_signature_id = table.Column<Guid>(type: "uuid", nullable: true),
                    lick_signature_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    lick_signature_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    transition_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    triggered_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    evidence_json = table.Column<string>(type: "jsonb", nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment_finality_transition", x => x.id);
                    table.ForeignKey(
                        name: "FK_payment_finality_transition_payment_finality_payment_finali~",
                        column: x => x.payment_finality_id,
                        principalSchema: "finality",
                        principalTable: "payment_finality",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reconciliation_record",
                schema: "finality",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_finality_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    reconciliation_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    nostro_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    nostro_balance = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    nostro_balance_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    nostro_statement_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    gl_account_ref = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    gl_balance = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    gl_balance_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    gl_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_balance = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    subledger_balance_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    subledger_posting_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_sum = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    has_mismatch = table.Column<bool>(type: "boolean", nullable: false),
                    nostro_gl_mismatch = table.Column<bool>(type: "boolean", nullable: false),
                    nostro_gl_difference = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    gl_subledger_mismatch = table.Column<bool>(type: "boolean", nullable: false),
                    gl_subledger_difference = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    reconciled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    exception_created = table.Column<bool>(type: "boolean", nullable: false),
                    exception_id = table.Column<Guid>(type: "uuid", nullable: true),
                    exception_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    exception_description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    exception_aging_start = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    exception_aging_minutes = table.Column<int>(type: "integer", nullable: true),
                    exception_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    exception_sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    resolved = table.Column<bool>(type: "boolean", nullable: false),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolution_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    resolution_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_artifact_ref = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    settlement_artifact_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    settlement_artifact_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    settlement_artifact_verified = table.Column<bool>(type: "boolean", nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reconciliation_record", x => x.id);
                    table.ForeignKey(
                        name: "FK_reconciliation_record_payment_finality_payment_finality_id",
                        column: x => x.payment_finality_id,
                        principalSchema: "finality",
                        principalTable: "payment_finality",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_alert",
                schema: "finality",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_finality_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    sentinel_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    alert_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    title = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    expected_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    actual_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breach_minutes = table.Column<int>(type: "integer", nullable: true),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    escalation_target = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    escalated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_acknowledged = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_acknowledged_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalation_acknowledged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    downstream_blocked = table.Column<bool>(type: "boolean", nullable: false),
                    downstream_blocked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    customer_status_frozen = table.Column<bool>(type: "boolean", nullable: false),
                    customer_status_frozen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ops_incident_generated = table.Column<bool>(type: "boolean", nullable: false),
                    ops_incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    evidence_pack_generated = table.Column<bool>(type: "boolean", nullable: false),
                    evidence_pack_id = table.Column<Guid>(type: "uuid", nullable: true),
                    resolved = table.Column<bool>(type: "boolean", nullable: false),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolution_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    monitored_artifact = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    monitored_artifact_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    last_checked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    check_count = table.Column<int>(type: "integer", nullable: false),
                    next_check_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_alert", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_alert_payment_finality_payment_finality_id",
                        column: x => x.payment_finality_id,
                        principalSchema: "finality",
                        principalTable: "payment_finality",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_booking_instruction_created_at",
                schema: "finality",
                table: "booking_instruction",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_booking_instruction_kore_id",
                schema: "finality",
                table: "booking_instruction",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_booking_instruction_payment_finality_id",
                schema: "finality",
                table: "booking_instruction",
                column: "payment_finality_id");

            migrationBuilder.CreateIndex(
                name: "IX_booking_instruction_status",
                schema: "finality",
                table: "booking_instruction",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_created_at",
                schema: "finality",
                table: "payment_finality",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_current_state",
                schema: "finality",
                table: "payment_finality",
                column: "current_state");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_economically_final",
                schema: "finality",
                table: "payment_finality",
                column: "economically_final");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_kore_id",
                schema: "finality",
                table: "payment_finality",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_rail_current_state",
                schema: "finality",
                table: "payment_finality",
                columns: new[] { "rail", "current_state" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_uetr",
                schema: "finality",
                table: "payment_finality",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_transition_correlation_id",
                schema: "finality",
                table: "payment_finality_transition",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_transition_payment_finality_id",
                schema: "finality",
                table: "payment_finality_transition",
                column: "payment_finality_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_transition_to_state",
                schema: "finality",
                table: "payment_finality_transition",
                column: "to_state");

            migrationBuilder.CreateIndex(
                name: "IX_payment_finality_transition_transitioned_at",
                schema: "finality",
                table: "payment_finality_transition",
                column: "transitioned_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_record_created_at",
                schema: "finality",
                table: "reconciliation_record",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_record_has_mismatch",
                schema: "finality",
                table: "reconciliation_record",
                column: "has_mismatch");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_record_kore_id",
                schema: "finality",
                table: "reconciliation_record",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_record_payment_finality_id",
                schema: "finality",
                table: "reconciliation_record",
                column: "payment_finality_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_record_reconciliation_type",
                schema: "finality",
                table: "reconciliation_record",
                column: "reconciliation_type");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_record_status",
                schema: "finality",
                table: "reconciliation_record",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_alert_alert_type",
                schema: "finality",
                table: "sentinel_alert",
                column: "alert_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_alert_created_at",
                schema: "finality",
                table: "sentinel_alert",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_alert_escalation_level",
                schema: "finality",
                table: "sentinel_alert",
                column: "escalation_level");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_alert_kore_id",
                schema: "finality",
                table: "sentinel_alert",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_alert_payment_finality_id",
                schema: "finality",
                table: "sentinel_alert",
                column: "payment_finality_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_alert_sentinel_type",
                schema: "finality",
                table: "sentinel_alert",
                column: "sentinel_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_alert_status",
                schema: "finality",
                table: "sentinel_alert",
                column: "status");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "booking_instruction",
                schema: "finality");

            migrationBuilder.DropTable(
                name: "payment_finality_transition",
                schema: "finality");

            migrationBuilder.DropTable(
                name: "reconciliation_record",
                schema: "finality");

            migrationBuilder.DropTable(
                name: "sentinel_alert",
                schema: "finality");

            migrationBuilder.DropTable(
                name: "payment_finality",
                schema: "finality");
        }
    }
}
