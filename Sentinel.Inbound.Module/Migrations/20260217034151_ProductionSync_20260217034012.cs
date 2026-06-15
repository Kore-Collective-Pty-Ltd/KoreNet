using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Sentinel.Inbound.Module.Migrations
{
    /// <inheritdoc />
    public partial class ProductionSync_20260217034012 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "sentinel_bank_ledger_inferences",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    inference_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    ledger_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    confidence_score = table.Column<double>(type: "double precision", nullable: false),
                    basis = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    evidence_json = table.Column<string>(type: "text", nullable: true),
                    inferred_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_bank_ledger_inferences", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_inbound_incidents",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    trn = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    beneficiary_iban = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    beneficiary_bank = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    bank_brand = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    settlement_confirmed = table.Column<bool>(type: "boolean", nullable: false),
                    settlement_confirmed_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ledger_posted = table.Column<bool>(type: "boolean", nullable: false),
                    ledger_posted_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reject_returned = table.Column<bool>(type: "boolean", nullable: false),
                    reject_returned_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    freeze_notice_served = table.Column<bool>(type: "boolean", nullable: false),
                    freeze_notice_served_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ops_confirmed_received = table.Column<bool>(type: "boolean", nullable: false),
                    is_treasury_or_large_value = table.Column<bool>(type: "boolean", nullable: false),
                    is_same_bank_treasury = table.Column<bool>(type: "boolean", nullable: false),
                    sla_category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    is_armed = table.Column<bool>(type: "boolean", nullable: false),
                    armed_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_due_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_minutes = table.Column<int>(type: "integer", nullable: true),
                    is_violation = table.Column<bool>(type: "boolean", nullable: false),
                    violation_detected_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    l1_escalated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    l2_escalated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    regulator_pack_ready = table.Column<bool>(type: "boolean", nullable: false),
                    regulator_pack_ready_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    inferred_ledger_location = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ledger_inference_confidence = table.Column<double>(type: "double precision", nullable: true),
                    narrative_change_count = table.Column<int>(type: "integer", nullable: false),
                    contradiction_count = table.Column<int>(type: "integer", nullable: false),
                    raw_payload_json = table.Column<string>(type: "text", nullable: true),
                    evidence_chain_head_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    resolution_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    resolved_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    occurred_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_inbound_incidents", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_inbound_signals",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    event_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    trn = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    beneficiary_json = table.Column<string>(type: "text", nullable: true),
                    signals_json = table.Column<string>(type: "text", nullable: true),
                    classification_hints_json = table.Column<string>(type: "text", nullable: true),
                    raw_payload = table.Column<string>(type: "text", nullable: true),
                    processed = table.Column<bool>(type: "boolean", nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: true),
                    occurred_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    received_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_inbound_signals", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_fire_actions",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    action_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    action_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    was_enforced = table.Column<bool>(type: "boolean", nullable: false),
                    mode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    details = table.Column<string>(type: "text", nullable: true),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_fire_actions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_live_fire_states",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    state_json = table.Column<string>(type: "text", nullable: false),
                    updated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_live_fire_states", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_shadow_mode_detections",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    detection_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    criterion_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    details_json = table.Column<string>(type: "text", nullable: true),
                    detected_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_shadow_mode_detections", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_shadow_mode_states",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    config_json = table.Column<string>(type: "text", nullable: false),
                    updated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_shadow_mode_states", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_inbound_escalations",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    escalation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    level = table.Column<int>(type: "integer", nullable: false),
                    trigger_reason = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    routing_target = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    routing_target_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    routing_target_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    notification_channels_json = table.Column<string>(type: "text", nullable: true),
                    message_subject = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    message_body = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    sent_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    acknowledged_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    acknowledged_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_inbound_escalations", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_inbound_escalations_sentinel_inbound_incidents_inc~",
                        column: x => x.incident_id,
                        principalTable: "sentinel_inbound_incidents",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_inbound_evidence",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    evidence_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    evidence_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    collected_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    content_json = table.Column<string>(type: "text", nullable: false),
                    content_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    previous_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    chain_position = table.Column<int>(type: "integer", nullable: false),
                    blob_uri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    lick_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    is_immutable = table.Column<bool>(type: "boolean", nullable: false),
                    collected_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_inbound_evidence", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_inbound_evidence_sentinel_inbound_incidents_incide~",
                        column: x => x.incident_id,
                        principalTable: "sentinel_inbound_incidents",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_inbound_narratives",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    narrative_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    actor_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    actor_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_brand = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    channel = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    text = table.Column<string>(type: "text", nullable: false),
                    normalized_text = table.Column<string>(type: "text", nullable: false),
                    text_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    captured_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_inbound_narratives", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_inbound_narratives_sentinel_inbound_incidents_inci~",
                        column: x => x.incident_id,
                        principalTable: "sentinel_inbound_incidents",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_inbound_transitions",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    from_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    to_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    trigger = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    triggered_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    data_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    transitioned_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_inbound_transitions", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_inbound_transitions_sentinel_inbound_incidents_inc~",
                        column: x => x.incident_id,
                        principalTable: "sentinel_inbound_incidents",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_regulator_briefings",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    briefing_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    bank_brand = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    regulator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    regulator_frameworks = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    frameworks = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    briefing_json = table.Column<string>(type: "text", nullable: false),
                    briefing_json_blob_uri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    briefing_json_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    pdf_blob_uri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    pdf_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    evidence_chain_head_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    generated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_regulator_briefings", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_regulator_briefings_sentinel_inbound_incidents_inc~",
                        column: x => x.incident_id,
                        principalTable: "sentinel_inbound_incidents",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_submissions",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    submission_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    bank_brand = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    mode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    prepared_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    submitted_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    human_ack_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    human_ack_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    requires_human_ack = table.Column<bool>(type: "boolean", nullable: false),
                    email_to = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    email_cc = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    kit_blob_uri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    kit_sha256 = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    draft_email_blob_uri = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    draft_email_sha256 = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    regulator_email_to = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    regulator_email_cc = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    internal_ops_email_to = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    internal_compliance_email_to = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    sent_message_id = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    webhook_response_json = table.Column<string>(type: "text", nullable: true),
                    ticket_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    last_error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_submissions", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_submissions_sentinel_inbound_incidents_incident_id",
                        column: x => x.incident_id,
                        principalTable: "sentinel_inbound_incidents",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_narrative_changes",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    change_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    incident_id = table.Column<long>(type: "bigint", nullable: false),
                    previous_narrative_id = table.Column<long>(type: "bigint", nullable: false),
                    current_narrative_id = table.Column<long>(type: "bigint", nullable: false),
                    change_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    confidence_score = table.Column<double>(type: "double precision", nullable: false),
                    lexical_diff = table.Column<string>(type: "text", nullable: true),
                    detected_patterns_json = table.Column<string>(type: "text", nullable: true),
                    triggered_escalation = table.Column<bool>(type: "boolean", nullable: false),
                    detected_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_narrative_changes", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_narrative_changes_sentinel_inbound_narratives_curr~",
                        column: x => x.current_narrative_id,
                        principalTable: "sentinel_inbound_narratives",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_sentinel_narrative_changes_sentinel_inbound_narratives_prev~",
                        column: x => x.previous_narrative_id,
                        principalTable: "sentinel_inbound_narratives",
                        principalColumn: "id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_bank_ledger_inferences_confidence_score",
                table: "sentinel_bank_ledger_inferences",
                column: "confidence_score");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_bank_ledger_inferences_incident_id",
                table: "sentinel_bank_ledger_inferences",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_bank_ledger_inferences_incident_id_ledger_type",
                table: "sentinel_bank_ledger_inferences",
                columns: new[] { "incident_id", "ledger_type" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_bank_ledger_inferences_inference_id",
                table: "sentinel_bank_ledger_inferences",
                column: "inference_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_bank_ledger_inferences_ledger_type",
                table: "sentinel_bank_ledger_inferences",
                column: "ledger_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_escalations_created_at_utc",
                table: "sentinel_inbound_escalations",
                column: "created_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_escalations_escalation_id",
                table: "sentinel_inbound_escalations",
                column: "escalation_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_escalations_incident_id",
                table: "sentinel_inbound_escalations",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_escalations_incident_id_level",
                table: "sentinel_inbound_escalations",
                columns: new[] { "incident_id", "level" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_escalations_level",
                table: "sentinel_inbound_escalations",
                column: "level");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_escalations_status",
                table: "sentinel_inbound_escalations",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_evidence_chain_position",
                table: "sentinel_inbound_evidence",
                column: "chain_position");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_evidence_collected_at_utc",
                table: "sentinel_inbound_evidence",
                column: "collected_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_evidence_content_hash",
                table: "sentinel_inbound_evidence",
                column: "content_hash");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_evidence_evidence_id",
                table: "sentinel_inbound_evidence",
                column: "evidence_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_evidence_evidence_type",
                table: "sentinel_inbound_evidence",
                column: "evidence_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_evidence_incident_id",
                table: "sentinel_inbound_evidence",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_evidence_incident_id_chain_position",
                table: "sentinel_inbound_evidence",
                columns: new[] { "incident_id", "chain_position" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_bank_brand",
                table: "sentinel_inbound_incidents",
                column: "bank_brand");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_bank_brand_status",
                table: "sentinel_inbound_incidents",
                columns: new[] { "bank_brand", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_created_at_utc",
                table: "sentinel_inbound_incidents",
                column: "created_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_escalation_level",
                table: "sentinel_inbound_incidents",
                column: "escalation_level");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_incident_id",
                table: "sentinel_inbound_incidents",
                column: "incident_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_is_armed",
                table: "sentinel_inbound_incidents",
                column: "is_armed");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_is_armed_sla_due_at_utc",
                table: "sentinel_inbound_incidents",
                columns: new[] { "is_armed", "sla_due_at_utc" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_is_violation",
                table: "sentinel_inbound_incidents",
                column: "is_violation");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_is_violation_escalation_level",
                table: "sentinel_inbound_incidents",
                columns: new[] { "is_violation", "escalation_level" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_kore_id",
                table: "sentinel_inbound_incidents",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_regulator_pack_ready",
                table: "sentinel_inbound_incidents",
                column: "regulator_pack_ready");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_status",
                table: "sentinel_inbound_incidents",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_incidents_uetr",
                table: "sentinel_inbound_incidents",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_bank_brand",
                table: "sentinel_inbound_narratives",
                column: "bank_brand");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_captured_at_utc",
                table: "sentinel_inbound_narratives",
                column: "captured_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_incident_id",
                table: "sentinel_inbound_narratives",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_incident_id_captured_at_utc",
                table: "sentinel_inbound_narratives",
                columns: new[] { "incident_id", "captured_at_utc" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_kore_id",
                table: "sentinel_inbound_narratives",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_narrative_id",
                table: "sentinel_inbound_narratives",
                column: "narrative_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_source",
                table: "sentinel_inbound_narratives",
                column: "source");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_narratives_text_hash",
                table: "sentinel_inbound_narratives",
                column: "text_hash");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_event_id",
                table: "sentinel_inbound_signals",
                column: "event_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_kore_id",
                table: "sentinel_inbound_signals",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_occurred_at_utc",
                table: "sentinel_inbound_signals",
                column: "occurred_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_processed",
                table: "sentinel_inbound_signals",
                column: "processed");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_processed_received_at_utc",
                table: "sentinel_inbound_signals",
                columns: new[] { "processed", "received_at_utc" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_received_at_utc",
                table: "sentinel_inbound_signals",
                column: "received_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_source",
                table: "sentinel_inbound_signals",
                column: "source");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_signals_uetr",
                table: "sentinel_inbound_signals",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_transitions_incident_id",
                table: "sentinel_inbound_transitions",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_transitions_incident_id_transitioned_at_utc",
                table: "sentinel_inbound_transitions",
                columns: new[] { "incident_id", "transitioned_at_utc" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_inbound_transitions_transitioned_at_utc",
                table: "sentinel_inbound_transitions",
                column: "transitioned_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_action_id",
                table: "sentinel_live_fire_actions",
                column: "action_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_action_type",
                table: "sentinel_live_fire_actions",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_created_at_utc",
                table: "sentinel_live_fire_actions",
                column: "created_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_escalation_level",
                table: "sentinel_live_fire_actions",
                column: "escalation_level");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_incident_id",
                table: "sentinel_live_fire_actions",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_incident_id_escalation_level",
                table: "sentinel_live_fire_actions",
                columns: new[] { "incident_id", "escalation_level" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_mode",
                table: "sentinel_live_fire_actions",
                column: "mode");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_was_enforced",
                table: "sentinel_live_fire_actions",
                column: "was_enforced");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_actions_was_enforced_mode",
                table: "sentinel_live_fire_actions",
                columns: new[] { "was_enforced", "mode" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_live_fire_states_updated_at_utc",
                table: "sentinel_live_fire_states",
                column: "updated_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_change_id",
                table: "sentinel_narrative_changes",
                column: "change_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_change_type",
                table: "sentinel_narrative_changes",
                column: "change_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_change_type_confidence_score",
                table: "sentinel_narrative_changes",
                columns: new[] { "change_type", "confidence_score" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_confidence_score",
                table: "sentinel_narrative_changes",
                column: "confidence_score");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_current_narrative_id",
                table: "sentinel_narrative_changes",
                column: "current_narrative_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_detected_at_utc",
                table: "sentinel_narrative_changes",
                column: "detected_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_incident_id",
                table: "sentinel_narrative_changes",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_previous_narrative_id",
                table: "sentinel_narrative_changes",
                column: "previous_narrative_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_narrative_changes_triggered_escalation",
                table: "sentinel_narrative_changes",
                column: "triggered_escalation");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_regulator_briefings_bank_brand",
                table: "sentinel_regulator_briefings",
                column: "bank_brand");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_regulator_briefings_briefing_id",
                table: "sentinel_regulator_briefings",
                column: "briefing_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_regulator_briefings_generated_at_utc",
                table: "sentinel_regulator_briefings",
                column: "generated_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_regulator_briefings_incident_id",
                table: "sentinel_regulator_briefings",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_regulator_briefings_incident_id_bank_brand",
                table: "sentinel_regulator_briefings",
                columns: new[] { "incident_id", "bank_brand" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_regulator_briefings_status",
                table: "sentinel_regulator_briefings",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_criterion_type",
                table: "sentinel_shadow_mode_detections",
                column: "criterion_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_criterion_type_detected_at_~",
                table: "sentinel_shadow_mode_detections",
                columns: new[] { "criterion_type", "detected_at_utc" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_detected_at_utc",
                table: "sentinel_shadow_mode_detections",
                column: "detected_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_detection_id",
                table: "sentinel_shadow_mode_detections",
                column: "detection_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_incident_id",
                table: "sentinel_shadow_mode_detections",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_detections_kore_id",
                table: "sentinel_shadow_mode_detections",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_shadow_mode_states_updated_at_utc",
                table: "sentinel_shadow_mode_states",
                column: "updated_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_bank_brand",
                table: "sentinel_submissions",
                column: "bank_brand");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_incident_id",
                table: "sentinel_submissions",
                column: "incident_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_incident_id_bank_brand",
                table: "sentinel_submissions",
                columns: new[] { "incident_id", "bank_brand" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_mode",
                table: "sentinel_submissions",
                column: "mode");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_prepared_at_utc",
                table: "sentinel_submissions",
                column: "prepared_at_utc");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_status",
                table: "sentinel_submissions",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_status_mode",
                table: "sentinel_submissions",
                columns: new[] { "status", "mode" });

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_submissions_submission_id",
                table: "sentinel_submissions",
                column: "submission_id",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sentinel_bank_ledger_inferences");

            migrationBuilder.DropTable(
                name: "sentinel_inbound_escalations");

            migrationBuilder.DropTable(
                name: "sentinel_inbound_evidence");

            migrationBuilder.DropTable(
                name: "sentinel_inbound_signals");

            migrationBuilder.DropTable(
                name: "sentinel_inbound_transitions");

            migrationBuilder.DropTable(
                name: "sentinel_live_fire_actions");

            migrationBuilder.DropTable(
                name: "sentinel_live_fire_states");

            migrationBuilder.DropTable(
                name: "sentinel_narrative_changes");

            migrationBuilder.DropTable(
                name: "sentinel_regulator_briefings");

            migrationBuilder.DropTable(
                name: "sentinel_shadow_mode_detections");

            migrationBuilder.DropTable(
                name: "sentinel_shadow_mode_states");

            migrationBuilder.DropTable(
                name: "sentinel_submissions");

            migrationBuilder.DropTable(
                name: "sentinel_inbound_narratives");

            migrationBuilder.DropTable(
                name: "sentinel_inbound_incidents");
        }
    }
}
