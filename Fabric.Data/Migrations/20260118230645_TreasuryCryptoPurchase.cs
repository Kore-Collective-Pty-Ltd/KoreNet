using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <inheritdoc />
    public partial class TreasuryCryptoPurchase : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "invariants");

            migrationBuilder.EnsureSchema(
                name: "treasury");

            migrationBuilder.EnsureSchema(
                name: "settlement_authority");

            migrationBuilder.EnsureSchema(
                name: "teams");

            migrationBuilder.CreateTable(
                name: "acknowledgement_events",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    ack_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    ack_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    source = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    amount = table.Column<decimal>(type: "numeric(20,2)", precision: 20, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    acknowledged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    is_posted = table.Column<bool>(type: "boolean", nullable: false),
                    posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    posting_sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    posting_sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_triggered = table.Column<bool>(type: "boolean", nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: true),
                    raw_payload_json = table.Column<string>(type: "jsonb", nullable: true),
                    evidence_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    beneficiary_account_ref = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_acknowledgement_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "axiomatic_state_machines",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    machine_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    is_converged = table.Column<bool>(type: "boolean", nullable: false),
                    converged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    terminal_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    state_definition_json = table.Column<string>(type: "jsonb", nullable: false),
                    transition_history_json = table.Column<string>(type: "jsonb", nullable: true),
                    context_json = table.Column<string>(type: "jsonb", nullable: true),
                    transition_count = table.Column<int>(type: "integer", nullable: false),
                    last_transition_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    is_locked = table.Column<bool>(type: "boolean", nullable: false),
                    locked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_axiomatic_state_machines", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "foundational_invariants",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    invariant_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    category = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    enforcement_level = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_locked = table.Column<bool>(type: "boolean", nullable: false),
                    locked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    locked_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    validation_expression = table.Column<string>(type: "text", nullable: true),
                    violation_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false),
                    violation_severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    violation_action = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    violation_count = table.Column<long>(type: "bigint", nullable: false),
                    last_violation_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    configuration_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    version = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_foundational_invariants", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_truth_event",
                schema: "treasury",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    message_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    message_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    ack_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    ack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ack_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    settlement_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_system = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    posting_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    posting_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    originator_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    originator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    originator_bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    liability_clock_start = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    impairment_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    impairment_duration_minutes = table.Column<int>(type: "integer", nullable: true),
                    shadow_ledger_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    shadow_ledger_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    treasury_assertion_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    treasury_assertion_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    treasury_assertion_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    lick_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    lick_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sentinel_mode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    sentinel_escalation_level = table.Column<int>(type: "integer", nullable: false),
                    forensic_pack_generated = table.Column<bool>(type: "boolean", nullable: false),
                    forensic_pack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    raw_message_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_truth_event", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_audit_hashes",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    HashId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    HashAlgorithm = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ContentHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    ChainHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    IsBlockchainAnchored = table.Column<bool>(type: "boolean", nullable: false),
                    BlockchainAnchoredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    BlockchainNetwork = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    BlockchainTxHash = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_audit_hashes", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_bank_acks",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    AckId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    AckType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    AckStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AckReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    AckCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    AckMessage = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    Rail = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    MessageType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    AckReceivedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsPositiveAck = table.Column<bool>(type: "boolean", nullable: false),
                    IsSettlementFinal = table.Column<bool>(type: "boolean", nullable: false),
                    TriggersDeterministicPosting = table.Column<bool>(type: "boolean", nullable: false),
                    RawAckPayload = table.Column<string>(type: "jsonb", nullable: true),
                    ParsedAckData = table.Column<string>(type: "jsonb", nullable: true),
                    AckHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_bank_acks", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_events",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    TRN = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    IMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    OMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    EventType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    MessageType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Rail = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    SourceBank = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    SourceBankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    TargetBank = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TargetBankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    PostingStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    BankAckReceived = table.Column<bool>(type: "boolean", nullable: false),
                    BankAckReceivedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InternallyPosted = table.Column<bool>(type: "boolean", nullable: false),
                    InternallyPostedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SyntheticMt910Generated = table.Column<bool>(type: "boolean", nullable: false),
                    SyntheticMt910GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SyntheticCamtGenerated = table.Column<bool>(type: "boolean", nullable: false),
                    SyntheticCamtGeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PostingDemandEmitted = table.Column<bool>(type: "boolean", nullable: false),
                    PostingDemandEmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SlaStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    SlaBreachMinutes = table.Column<int>(type: "integer", nullable: true),
                    OriginalMessageJson = table.Column<string>(type: "jsonb", nullable: true),
                    SyntheticMt910Json = table.Column<string>(type: "jsonb", nullable: true),
                    SyntheticCamtJson = table.Column<string>(type: "jsonb", nullable: true),
                    PostingDemandJson = table.Column<string>(type: "jsonb", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_evidence_packs",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    PackId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    PackType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    TargetRegulator = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Jurisdiction = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    PackStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsSubmitted = table.Column<bool>(type: "boolean", nullable: false),
                    SubmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SubmissionReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    PdfPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    JsonPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    ZipPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    TimelineJson = table.Column<string>(type: "jsonb", nullable: true),
                    AckProofsJson = table.Column<string>(type: "jsonb", nullable: true),
                    PostingFailuresJson = table.Column<string>(type: "jsonb", nullable: true),
                    ExposureMapJson = table.Column<string>(type: "jsonb", nullable: true),
                    LegalAssertionsJson = table.Column<string>(type: "jsonb", nullable: true),
                    PackHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_evidence_packs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_force_release_notices",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    NoticeId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    EscalationId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    BankCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    NoticeType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    NoticeStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SentAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AckReferences = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    SlaBreachDetails = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    DemandedActions = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    EscalationPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    PdfPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    DocxPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    JsonPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    NoticeContentJson = table.Column<string>(type: "jsonb", nullable: true),
                    BankContactsJson = table.Column<string>(type: "jsonb", nullable: true),
                    NoticeHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    EvidenceHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_force_release_notices", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_ledger_exposures",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ExposureId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    InferredLedgerName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TrapState = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    HoldClassification = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    SlaBreachTimestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SlaBreachMinutes = table.Column<int>(type: "integer", nullable: true),
                    NarrativeContradictionIndex = table.Column<decimal>(type: "numeric(5,2)", precision: 5, scale: 2, nullable: true),
                    BankNarrative = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    KoreNetNarrative = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    ContradictionDetails = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    IsExposureActive = table.Column<bool>(type: "boolean", nullable: false),
                    ExposureResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionNotes = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    EvidenceJson = table.Column<string>(type: "jsonb", nullable: true),
                    TimelineJson = table.Column<string>(type: "jsonb", nullable: true),
                    ExposureHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_ledger_exposures", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_posting_assertions",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    AssertionId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    AssertionType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AssertionStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    BeneficiaryLedger = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TreasuryLedger = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AssertedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsWithdrawalReady = table.Column<bool>(type: "boolean", nullable: false),
                    WithdrawalReadyAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    BankAckId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    BankAckTimestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    BankPostedCredit = table.Column<bool>(type: "boolean", nullable: false),
                    BankPostedCreditAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SlaThresholdMinutes = table.Column<int>(type: "integer", nullable: false),
                    SlaBreached = table.Column<bool>(type: "boolean", nullable: false),
                    SlaBreachedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PostingDemandJson = table.Column<string>(type: "jsonb", nullable: true),
                    SyntheticMt910Json = table.Column<string>(type: "jsonb", nullable: true),
                    TreasuryBookingInstructionJson = table.Column<string>(type: "jsonb", nullable: true),
                    AssertionHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_posting_assertions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_regulator_cases",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    CaseId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    EvidencePackId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    Regulator = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Jurisdiction = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    CaseStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    SubmissionMode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    SubmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SubmissionReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RegulatorCaseNumber = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RegulatorAcknowledgedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RegulatorResponse = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    RegulatorRespondedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionNotes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    SubmissionPayloadJson = table.Column<string>(type: "jsonb", nullable: true),
                    ResponsePayloadJson = table.Column<string>(type: "jsonb", nullable: true),
                    CaseHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_regulator_cases", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_sentinel_escalations",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EscalationId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    EventId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    UETR = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    CurrentTier = table.Column<int>(type: "integer", nullable: false),
                    TierName = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    TriggerType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    TriggerReason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    EscalationStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EscalationStartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TierStartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    TierSlaMinutes = table.Column<int>(type: "integer", nullable: false),
                    TierSlaDeadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    TierSlaBreached = table.Column<bool>(type: "boolean", nullable: false),
                    TierSlaBreachedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    HumanGateRequired = table.Column<bool>(type: "boolean", nullable: false),
                    HumanGateAcknowledged = table.Column<bool>(type: "boolean", nullable: false),
                    HumanGateAcknowledgedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    HumanGateAcknowledgedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    CurrentActions = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    NotificationsSent = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    EscalationResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    ResolutionNotes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    TierHistoryJson = table.Column<string>(type: "jsonb", nullable: true),
                    EvidenceJson = table.Column<string>(type: "jsonb", nullable: true),
                    EscalationHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_sentinel_escalations", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_withdrawal_plan_steps",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    StepId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    PlanId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    StepOrder = table.Column<int>(type: "integer", nullable: false),
                    BankName = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankSwift = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    BankCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    StepStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ScheduledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsBlocked = table.Column<bool>(type: "boolean", nullable: false),
                    BlockReason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    BlockedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsAdapted = table.Column<bool>(type: "boolean", nullable: false),
                    AdaptationReason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    AssertionId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    EvidencePackId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    ExecutionDetailsJson = table.Column<string>(type: "jsonb", nullable: true),
                    StepHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_withdrawal_plan_steps", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_authority_withdrawal_plans",
                schema: "settlement_authority",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    PlanId = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    PlanName = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Strategy = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    PlanStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    TotalAmount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    TotalBanks = table.Column<int>(type: "integer", nullable: false),
                    CompletedBanks = table.Column<int>(type: "integer", nullable: false),
                    FailedBanks = table.Column<int>(type: "integer", nullable: false),
                    BlockedBanks = table.Column<int>(type: "integer", nullable: false),
                    PlannedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExecutionStartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExecutionCompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    BankTargetsJson = table.Column<string>(type: "jsonb", nullable: true),
                    ExecutionSequenceJson = table.Column<string>(type: "jsonb", nullable: true),
                    ExecutionLogsJson = table.Column<string>(type: "jsonb", nullable: true),
                    AdaptationsJson = table.Column<string>(type: "jsonb", nullable: true),
                    AssertionLinksJson = table.Column<string>(type: "jsonb", nullable: true),
                    EvidenceLinksJson = table.Column<string>(type: "jsonb", nullable: true),
                    PlaybookPath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    PlanHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_authority_withdrawal_plans", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "teams_case",
                schema: "teams",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    trn = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    bank = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    severity = table.Column<int>(type: "integer", nullable: false),
                    state = table.Column<int>(type: "integer", nullable: false),
                    current_milestone = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    teams_team_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    teams_channel_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    teams_message_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    teams_web_url = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    human_summary = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    next_action = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    pack_url = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    case_url = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    event_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    resolution_proof = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_teams_case", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryCryptoPurchaseAuditTrail",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    CorrelationId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EventType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    PayloadJson = table.Column<string>(type: "text", nullable: false),
                    SignedHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    IMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    OMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    OrderId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    WithdrawalId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    TxId = table.Column<string>(type: "character varying(66)", maxLength: 66, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryCryptoPurchaseAuditTrail", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryPaymentIntents",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CorrelationId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    IdempotencyKey = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    AmountUsd = table.Column<decimal>(type: "numeric(38,2)", nullable: false),
                    SourceBank = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Rail = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Asset = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    OrderType = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    WithdrawalNetwork = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    DestinationWalletErc20 = table.Column<string>(type: "character varying(42)", maxLength: 42, nullable: false),
                    RequestedByKoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    DeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Memo = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    RequiredApprovers = table.Column<int>(type: "integer", nullable: false),
                    CurrentApprovers = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    ErrorCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryPaymentIntents", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryWhitelistedWallets",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Address = table.Column<string>(type: "character varying(42)", maxLength: 42, nullable: false),
                    Network = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Label = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    AddedByKoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AddedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    DeactivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DeactivatedByKoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Notes = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    SanctionsScreened = table.Column<bool>(type: "boolean", nullable: false),
                    LastSanctionsCheckAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryWhitelistedWallets", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "convergence_obligations",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    obligation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    ack_event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    target_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    current_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breached_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_tier = table.Column<int>(type: "integer", nullable: false),
                    converged_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    last_retry_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    evidence_pack_id = table.Column<Guid>(type: "uuid", nullable: true),
                    actions_json = table.Column<string>(type: "jsonb", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_convergence_obligations", x => x.id);
                    table.ForeignKey(
                        name: "FK_convergence_obligations_acknowledgement_events_ack_event_id",
                        column: x => x.ack_event_id,
                        principalSchema: "invariants",
                        principalTable: "acknowledgement_events",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "invariant_violations",
                schema: "invariants",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    invariant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    invariant_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    violated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    context = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    actor_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: true),
                    vault_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    message = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    stack_trace = table.Column<string>(type: "text", nullable: true),
                    request_payload_json = table.Column<string>(type: "jsonb", nullable: true),
                    action_taken = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    is_resolved = table.Column<bool>(type: "boolean", nullable: false),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    evidence_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_invariant_violations", x => x.id);
                    table.ForeignKey(
                        name: "FK_invariant_violations_foundational_invariants_invariant_id",
                        column: x => x.invariant_id,
                        principalSchema: "invariants",
                        principalTable: "foundational_invariants",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "shadow_ledger_mapping",
                schema: "treasury",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    ledger_truth_event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    shadow_ledger_type = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    shadow_account_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    shadow_account_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    original_beneficiary_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    impairment_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    impairment_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    impairment_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    detected_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    liability_clock_start = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    impairment_duration_minutes = table.Column<int>(type: "integer", nullable: false),
                    resolution_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolution_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolution_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolution_method = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    escalation_tier = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    last_escalation_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    evidence_pack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    forensic_pack_generated = table.Column<bool>(type: "boolean", nullable: false),
                    forensic_pack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_contact_attempted = table.Column<bool>(type: "boolean", nullable: false),
                    bank_contact_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    bank_response_received = table.Column<bool>(type: "boolean", nullable: false),
                    bank_response_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    bank_response_summary = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    detection_method = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    detection_confidence = table.Column<int>(type: "integer", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_shadow_ledger_mapping", x => x.id);
                    table.ForeignKey(
                        name: "FK_shadow_ledger_mapping_ledger_truth_event_ledger_truth_event~",
                        column: x => x.ledger_truth_event_id,
                        principalSchema: "treasury",
                        principalTable: "ledger_truth_event",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "treasury_override_posting",
                schema: "treasury",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    ledger_truth_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    target_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    assertion_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    assertion_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    beneficiary_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    initiated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    asserted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    released_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reconciled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    assertion_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    internal_mt910_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    internal_camt_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    lick_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    lick_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    lick_variant = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    lick_signer_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    spend_before_post = table.Column<bool>(type: "boolean", nullable: false),
                    lawyer_trust_routing = table.Column<bool>(type: "boolean", nullable: false),
                    vault_liquidity_shift = table.Column<bool>(type: "boolean", nullable: false),
                    policy_gate = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    policy_approval_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    authorized_signers = table.Column<string>(type: "jsonb", nullable: true),
                    multisig_threshold = table.Column<int>(type: "integer", nullable: false),
                    multisig_collected = table.Column<int>(type: "integer", nullable: false),
                    bank_posting_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    bank_posting_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    bank_posting_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reconciliation_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    reconciliation_mismatch_amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    reconciliation_notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    evidence_pack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    audit_trail_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    blockchain_anchor_hash = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    blockchain_anchor_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_override_posting", x => x.id);
                    table.ForeignKey(
                        name: "FK_treasury_override_posting_ledger_truth_event_ledger_truth_e~",
                        column: x => x.ledger_truth_event_id,
                        principalSchema: "treasury",
                        principalTable: "ledger_truth_event",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "teams_approval",
                schema: "teams",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    case_id = table.Column<Guid>(type: "uuid", nullable: false),
                    action_name = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    action_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    required_groups = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: false),
                    status = table.Column<int>(type: "integer", nullable: false),
                    requested_by_aad_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    requested_by_display_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    context_json = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    final_status_reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_teams_approval", x => x.id);
                    table.ForeignKey(
                        name: "FK_teams_approval_teams_case_case_id",
                        column: x => x.case_id,
                        principalSchema: "teams",
                        principalTable: "teams_case",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "teams_audit_log",
                schema: "teams",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    case_id = table.Column<Guid>(type: "uuid", nullable: true),
                    actor_aad_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    actor_display_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    actor_role = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    action = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    action_category = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    payload_json = table.Column<string>(type: "text", nullable: true),
                    response_json = table.Column<string>(type: "text", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: false),
                    success = table.Column<bool>(type: "boolean", nullable: false),
                    error = table.Column<string>(type: "text", nullable: true),
                    error_code = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    duration_ms = table.Column<int>(type: "integer", nullable: true),
                    source_ip = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    user_agent = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    teams_channel_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    teams_message_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_teams_audit_log", x => x.id);
                    table.ForeignKey(
                        name: "FK_teams_audit_log_teams_case_case_id",
                        column: x => x.case_id,
                        principalSchema: "teams",
                        principalTable: "teams_case",
                        principalColumn: "id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "teams_escalation_pack",
                schema: "teams",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    case_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<Guid>(type: "uuid", nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    trn = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    bank = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    storage_uri = table.Column<string>(type: "character varying(2048)", maxLength: 2048, nullable: false),
                    hash_sha256 = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    file_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    content_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    file_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    components_json = table.Column<string>(type: "text", nullable: true),
                    generated_by_aad_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    generated_by_display_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    download_count = table.Column<int>(type: "integer", nullable: false),
                    last_downloaded_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_teams_escalation_pack", x => x.id);
                    table.ForeignKey(
                        name: "FK_teams_escalation_pack_teams_case_case_id",
                        column: x => x.case_id,
                        principalSchema: "teams",
                        principalTable: "teams_case",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryApprovalRecords",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryPaymentIntentId = table.Column<Guid>(type: "uuid", nullable: false),
                    ApproverKoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    SignatureType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ApprovedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ApprovalComment = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    UserAgent = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    PayloadHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryApprovalRecords", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TreasuryApprovalRecords_TreasuryPaymentIntents_TreasuryPaym~",
                        column: x => x.TreasuryPaymentIntentId,
                        principalTable: "TreasuryPaymentIntents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryFedwireDetails",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryPaymentIntentId = table.Column<Guid>(type: "uuid", nullable: false),
                    IMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    OMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Sender = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    SenderABA = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    Receiver = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    ReceiverABA = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    FedReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    AckAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SettledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RawAckPayload = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryFedwireDetails", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TreasuryFedwireDetails_TreasuryPaymentIntents_TreasuryPayme~",
                        column: x => x.TreasuryPaymentIntentId,
                        principalTable: "TreasuryPaymentIntents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryLiquidityCredits",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryPaymentIntentId = table.Column<Guid>(type: "uuid", nullable: false),
                    AmountUsd = table.Column<decimal>(type: "numeric(38,2)", nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    LiquidityPoolId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BalanceBefore = table.Column<decimal>(type: "numeric(38,2)", nullable: true),
                    BalanceAfter = table.Column<decimal>(type: "numeric(38,2)", nullable: true),
                    CreditedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LedgerEntryHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CreditReference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryLiquidityCredits", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TreasuryLiquidityCredits_TreasuryPaymentIntents_TreasuryPay~",
                        column: x => x.TreasuryPaymentIntentId,
                        principalTable: "TreasuryPaymentIntents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_enforcement_action",
                schema: "treasury",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    ledger_truth_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    shadow_ledger_mapping_id = table.Column<Guid>(type: "uuid", nullable: true),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    enforcement_mode = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    action_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    trigger_condition = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    trigger_description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    escalation_tier = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    escalation_level = table.Column<int>(type: "integer", nullable: false),
                    sla_hours = table.Column<int>(type: "integer", nullable: false),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    triggered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    action_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    posting_demand_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    posting_demand_sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    posting_demand_acknowledged = table.Column<bool>(type: "boolean", nullable: false),
                    posting_demand_ack_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    withdrawal_instruction_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    withdrawal_instruction_prepared_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    withdrawal_executed = table.Column<bool>(type: "boolean", nullable: false),
                    withdrawal_executed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    treasury_escalation_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    treasury_escalation_sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    regulator_evidence_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    regulator_evidence_prepared_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    regulator_submission_ready = table.Column<bool>(type: "boolean", nullable: false),
                    human_gate_required = table.Column<bool>(type: "boolean", nullable: false),
                    human_gate_actor = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    human_gate_acknowledged = table.Column<bool>(type: "boolean", nullable: false),
                    human_gate_ack_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    forensic_pack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    forensic_pack_generated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    bank_contact_method = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    bank_contact_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_response_received = table.Column<bool>(type: "boolean", nullable: false),
                    bank_response_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    bank_response_classification = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    bank_response_summary = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    next_action_scheduled = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    next_action_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    auto_escalation_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    lick_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    lick_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    evidence_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    audit_trail_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    result_summary = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    error_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_enforcement_action", x => x.id);
                    table.ForeignKey(
                        name: "FK_sentinel_enforcement_action_ledger_truth_event_ledger_truth~",
                        column: x => x.ledger_truth_event_id,
                        principalSchema: "treasury",
                        principalTable: "ledger_truth_event",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_sentinel_enforcement_action_shadow_ledger_mapping_shadow_le~",
                        column: x => x.shadow_ledger_mapping_id,
                        principalSchema: "treasury",
                        principalTable: "shadow_ledger_mapping",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "teams_approval_decision",
                schema: "teams",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    approval_id = table.Column<Guid>(type: "uuid", nullable: false),
                    actor_aad_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    actor_display_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    actor_group = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    decision = table.Column<int>(type: "integer", nullable: false),
                    reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_teams_approval_decision", x => x.id);
                    table.ForeignKey(
                        name: "FK_teams_approval_decision_teams_approval_approval_id",
                        column: x => x.approval_id,
                        principalSchema: "teams",
                        principalTable: "teams_approval",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryMarketOrders",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    LiquidityCreditId = table.Column<Guid>(type: "uuid", nullable: false),
                    Asset = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Side = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Type = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    QuoteAmountUsd = table.Column<decimal>(type: "numeric(38,2)", nullable: false),
                    FilledAmount = table.Column<decimal>(type: "numeric(38,8)", nullable: true),
                    AvgPrice = table.Column<decimal>(type: "numeric(38,8)", nullable: true),
                    ExternalRef = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Exchange = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    FilledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ConfirmedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    RawOrderResponse = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryMarketOrders", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TreasuryMarketOrders_TreasuryLiquidityCredits_LiquidityCred~",
                        column: x => x.LiquidityCreditId,
                        principalTable: "TreasuryLiquidityCredits",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "forensic_regulator_pack",
                schema: "treasury",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    ledger_truth_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    shadow_ledger_mapping_id = table.Column<Guid>(type: "uuid", nullable: true),
                    sentinel_action_id = table.Column<Guid>(type: "uuid", nullable: true),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    pack_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    pack_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    pack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    pack_version = table.Column<int>(type: "integer", nullable: false),
                    target_regulator = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    target_jurisdiction = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incident_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    incident_severity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    incident_start = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    incident_end = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    incident_duration_hours = table.Column<int>(type: "integer", nullable: true),
                    amount = table.Column<decimal>(type: "numeric(38,4)", precision: 38, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    executive_summary = table.Column<string>(type: "text", nullable: true),
                    transaction_timeline_json = table.Column<string>(type: "jsonb", nullable: true),
                    suppression_evidence_json = table.Column<string>(type: "jsonb", nullable: true),
                    bank_obligation_json = table.Column<string>(type: "jsonb", nullable: true),
                    legal_annex_json = table.Column<string>(type: "jsonb", nullable: true),
                    supporting_documents_json = table.Column<string>(type: "jsonb", nullable: true),
                    pdf_blob_reference = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    pdf_size_bytes = table.Column<long>(type: "bigint", nullable: true),
                    pdf_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    generated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    generated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reviewed_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    review_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    approved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    approval_notes = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    submitted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    submitted_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    submission_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    regulator_ack_received = table.Column<bool>(type: "boolean", nullable: false),
                    regulator_ack_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    regulator_ack_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_briefing_sent = table.Column<bool>(type: "boolean", nullable: false),
                    bank_briefing_sent_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    bank_briefing_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_response_received = table.Column<bool>(type: "boolean", nullable: false),
                    bank_response_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    bank_response_summary = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    lick_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    lick_timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    notarized_by_bw_maiden = table.Column<bool>(type: "boolean", nullable: false),
                    notarized_by_general_benjii = table.Column<bool>(type: "boolean", nullable: false),
                    notarized_by_kore_society = table.Column<bool>(type: "boolean", nullable: false),
                    notarized_by_notary_public = table.Column<bool>(type: "boolean", nullable: false),
                    notarization_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    notarization_certificate_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    blockchain_anchor_hash = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    blockchain_anchor_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    evidence_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    audit_trail_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    retention_years = table.Column<int>(type: "integer", nullable: false),
                    retention_expiry = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    confidentiality_level = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_forensic_regulator_pack", x => x.id);
                    table.ForeignKey(
                        name: "FK_forensic_regulator_pack_ledger_truth_event_ledger_truth_eve~",
                        column: x => x.ledger_truth_event_id,
                        principalSchema: "treasury",
                        principalTable: "ledger_truth_event",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_forensic_regulator_pack_sentinel_enforcement_action_sentine~",
                        column: x => x.sentinel_action_id,
                        principalSchema: "treasury",
                        principalTable: "sentinel_enforcement_action",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_forensic_regulator_pack_shadow_ledger_mapping_shadow_ledger~",
                        column: x => x.shadow_ledger_mapping_id,
                        principalSchema: "treasury",
                        principalTable: "shadow_ledger_mapping",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "TreasuryCryptoWithdrawals",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    MarketOrderId = table.Column<Guid>(type: "uuid", nullable: false),
                    Asset = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Network = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,8)", nullable: false),
                    DestinationAddress = table.Column<string>(type: "character varying(42)", maxLength: 42, nullable: false),
                    TxId = table.Column<string>(type: "character varying(66)", maxLength: 66, nullable: true),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    EstimatedGasUsd = table.Column<decimal>(type: "numeric(38,8)", nullable: true),
                    ActualGasUsd = table.Column<decimal>(type: "numeric(38,8)", nullable: true),
                    GasPriceGwei = table.Column<decimal>(type: "numeric(38,8)", nullable: true),
                    GasLimit = table.Column<int>(type: "integer", nullable: true),
                    RequiredConfirmations = table.Column<int>(type: "integer", nullable: false),
                    CurrentConfirmations = table.Column<int>(type: "integer", nullable: false),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: true),
                    BlockHash = table.Column<string>(type: "character varying(66)", maxLength: 66, nullable: true),
                    WithdrawalId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TxIdAssignedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ConfirmedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    RawWithdrawalResponse = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryCryptoWithdrawals", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TreasuryCryptoWithdrawals_TreasuryMarketOrders_MarketOrderId",
                        column: x => x.MarketOrderId,
                        principalTable: "TreasuryMarketOrders",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_ack_id",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "ack_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_ack_type",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "ack_type");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_acknowledged_at",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "acknowledged_at");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_is_posted",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "is_posted");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_kore_id",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_acknowledgement_events_uetr",
                schema: "invariants",
                table: "acknowledgement_events",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_axiomatic_state_machines_current_state",
                schema: "invariants",
                table: "axiomatic_state_machines",
                column: "current_state");

            migrationBuilder.CreateIndex(
                name: "IX_axiomatic_state_machines_is_converged",
                schema: "invariants",
                table: "axiomatic_state_machines",
                column: "is_converged");

            migrationBuilder.CreateIndex(
                name: "IX_axiomatic_state_machines_machine_code",
                schema: "invariants",
                table: "axiomatic_state_machines",
                column: "machine_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_ack_event_id",
                schema: "invariants",
                table: "convergence_obligations",
                column: "ack_event_id");

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_obligation_id",
                schema: "invariants",
                table: "convergence_obligations",
                column: "obligation_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_sla_deadline",
                schema: "invariants",
                table: "convergence_obligations",
                column: "sla_deadline");

            migrationBuilder.CreateIndex(
                name: "IX_convergence_obligations_status",
                schema: "invariants",
                table: "convergence_obligations",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_bank_swift",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "bank_swift");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_generated_at",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "generated_at");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_kore_id",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_ledger_truth_event_id",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "ledger_truth_event_id");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_pack_status",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "pack_status");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_pack_type",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "pack_type");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_sentinel_action_id",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "sentinel_action_id");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_shadow_ledger_mapping_id",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "shadow_ledger_mapping_id");

            migrationBuilder.CreateIndex(
                name: "IX_forensic_regulator_pack_target_regulator",
                schema: "treasury",
                table: "forensic_regulator_pack",
                column: "target_regulator");

            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_category",
                schema: "invariants",
                table: "foundational_invariants",
                column: "category");

            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_enforcement_level",
                schema: "invariants",
                table: "foundational_invariants",
                column: "enforcement_level");

            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_invariant_code",
                schema: "invariants",
                table: "foundational_invariants",
                column: "invariant_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_foundational_invariants_is_active",
                schema: "invariants",
                table: "foundational_invariants",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_invariant_id",
                schema: "invariants",
                table: "invariant_violations",
                column: "invariant_id");

            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_is_resolved",
                schema: "invariants",
                table: "invariant_violations",
                column: "is_resolved");

            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_severity",
                schema: "invariants",
                table: "invariant_violations",
                column: "severity");

            migrationBuilder.CreateIndex(
                name: "IX_invariant_violations_violated_at",
                schema: "invariants",
                table: "invariant_violations",
                column: "violated_at");

            migrationBuilder.CreateIndex(
                name: "IX_ledger_truth_event_bank_swift_ack_status",
                schema: "treasury",
                table: "ledger_truth_event",
                columns: new[] { "bank_swift", "ack_status" });

            migrationBuilder.CreateIndex(
                name: "IX_ledger_truth_event_kore_id",
                schema: "treasury",
                table: "ledger_truth_event",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_ledger_truth_event_liability_clock_start",
                schema: "treasury",
                table: "ledger_truth_event",
                column: "liability_clock_start");

            migrationBuilder.CreateIndex(
                name: "IX_ledger_truth_event_message_type_received_at",
                schema: "treasury",
                table: "ledger_truth_event",
                columns: new[] { "message_type", "received_at" });

            migrationBuilder.CreateIndex(
                name: "IX_ledger_truth_event_posting_status",
                schema: "treasury",
                table: "ledger_truth_event",
                column: "posting_status");

            migrationBuilder.CreateIndex(
                name: "IX_ledger_truth_event_settlement_reference",
                schema: "treasury",
                table: "ledger_truth_event",
                column: "settlement_reference");

            migrationBuilder.CreateIndex(
                name: "IX_ledger_truth_event_uetr",
                schema: "treasury",
                table: "ledger_truth_event",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_action_status",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "action_status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_action_type",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "action_type");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_bank_swift",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "bank_swift");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_enforcement_mode",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "enforcement_mode");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_escalation_tier",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "escalation_tier");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_kore_id",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_ledger_truth_event_id",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "ledger_truth_event_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_shadow_ledger_mapping_id",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "shadow_ledger_mapping_id");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_enforcement_action_triggered_at",
                schema: "treasury",
                table: "sentinel_enforcement_action",
                column: "triggered_at");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_BlockchainAnchoredAt",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "BlockchainAnchoredAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_BlockchainNetwork",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "BlockchainNetwork");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_BlockchainTxHash",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "BlockchainTxHash");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_ChainHash",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "ChainHash");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_ContentHash",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "ContentHash");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_EntityId",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_EntityType",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "EntityType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_EntityType_EntityId",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                columns: new[] { "EntityType", "EntityId" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_HashId",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "HashId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_IsBlockchainAnchored",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "IsBlockchainAnchored");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_IsBlockchainAnchored_Bloc~",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                columns: new[] { "IsBlockchainAnchored", "BlockchainNetwork" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_audit_hashes_KoreId_EntityType",
                schema: "settlement_authority",
                table: "settlement_authority_audit_hashes",
                columns: new[] { "KoreId", "EntityType" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_AckId",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "AckId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_AckReceivedAt",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "AckReceivedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_AckStatus",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "AckStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_AckType",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "AckType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_BankName",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_BankName_AckStatus",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                columns: new[] { "BankName", "AckStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "EventId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_EventId_AckType",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                columns: new[] { "EventId", "AckType" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_IsPositiveAck",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "IsPositiveAck");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_IsPositiveAck_IsSettlementFi~",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                columns: new[] { "IsPositiveAck", "IsSettlementFinal" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_IsSettlementFinal",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "IsSettlementFinal");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_MessageType",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "MessageType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_Rail",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "Rail");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_TriggersDeterministicPosting",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "TriggersDeterministicPosting");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_bank_acks_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_bank_acks",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_BankAckReceived",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "BankAckReceived");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_BankAckReceived_InternallyPosted",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                columns: new[] { "BankAckReceived", "InternallyPosted" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "EventId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_EventType",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_IMAD",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "IMAD");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_InternallyPosted",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "InternallyPosted");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_KoreId_EventType",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                columns: new[] { "KoreId", "EventType" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_MessageType",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "MessageType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_OMAD",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "OMAD");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_PostingStatus",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "PostingStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_Rail",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "Rail");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_Rail_MessageType",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                columns: new[] { "Rail", "MessageType" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_SlaStatus",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "SlaStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_SourceBank",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "SourceBank");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_SourceBank_Status",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                columns: new[] { "SourceBank", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_Status",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_TargetBank",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "TargetBank");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_TRN",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "TRN");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_events_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_events",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_BankName",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_BankName_PackType",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                columns: new[] { "BankName", "PackType" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "EventId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_GeneratedAt",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "GeneratedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_IsSubmitted",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "IsSubmitted");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_Jurisdiction",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "Jurisdiction");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_Jurisdiction_IsSubmitted",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                columns: new[] { "Jurisdiction", "IsSubmitted" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_PackId",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "PackId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_PackStatus",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "PackStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_PackType",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "PackType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_SubmittedAt",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "SubmittedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_TargetRegulator",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "TargetRegulator");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_TargetRegulator_PackSta~",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                columns: new[] { "TargetRegulator", "PackStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_evidence_packs_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_evidence_packs",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_BankCode",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_BankCode_NoticeS~",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                columns: new[] { "BankCode", "NoticeStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_BankName",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_Deadline",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "Deadline");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_Deadline_NoticeS~",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                columns: new[] { "Deadline", "NoticeStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_EscalationId",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "EscalationId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "EventId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_GeneratedAt",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "GeneratedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_NoticeId",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "NoticeId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_NoticeStatus",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "NoticeStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_NoticeType",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "NoticeType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_NoticeType_Notic~",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                columns: new[] { "NoticeType", "NoticeStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_SentAt",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "SentAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_force_release_notices_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_force_release_notices",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_BankName",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_BankName_TrapState",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                columns: new[] { "BankName", "TrapState" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "EventId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_ExposureId",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "ExposureId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_HoldClassification",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "HoldClassification");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_InferredLedgerName",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "InferredLedgerName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_IsExposureActive",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "IsExposureActive");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_IsExposureActive_Trap~",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                columns: new[] { "IsExposureActive", "TrapState" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_KoreId_IsExposureActi~",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                columns: new[] { "KoreId", "IsExposureActive" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_SlaBreachTimestamp",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "SlaBreachTimestamp");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_TrapState",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "TrapState");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_ledger_exposures_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_ledger_exposures",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_AssertedAt",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "AssertedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_AssertionId",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "AssertionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_AssertionStatus",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "AssertionStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_AssertionType",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "AssertionType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_BankAckId",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "BankAckId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_BeneficiaryLedger",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "BeneficiaryLedger");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "EventId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_IsWithdrawalReady",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "IsWithdrawalReady");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_IsWithdrawalReady_A~",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                columns: new[] { "IsWithdrawalReady", "AssertionStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_KoreId_AssertionSta~",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                columns: new[] { "KoreId", "AssertionStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_SlaBreached",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "SlaBreached");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_SlaBreached_Asserti~",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                columns: new[] { "SlaBreached", "AssertionStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_TreasuryLedger",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "TreasuryLedger");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_posting_assertions_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_posting_assertions",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_BankName",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_BankName_CaseStatus",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                columns: new[] { "BankName", "CaseStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_CaseId",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "CaseId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_CaseStatus",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "CaseStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "EventId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_EvidencePackId",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "EvidencePackId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_Jurisdiction",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "Jurisdiction");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_Jurisdiction_Submissio~",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                columns: new[] { "Jurisdiction", "SubmissionMode" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_Regulator",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "Regulator");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_Regulator_CaseStatus",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                columns: new[] { "Regulator", "CaseStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_RegulatorCaseNumber",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "RegulatorCaseNumber");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_ResolutionStatus",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "ResolutionStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_SubmissionMode",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "SubmissionMode");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_SubmittedAt",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "SubmittedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_regulator_cases_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_regulator_cases",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_BankName",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_BankName_Escalati~",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                columns: new[] { "BankName", "EscalationStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_CurrentTier",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "CurrentTier");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_CurrentTier_Escal~",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                columns: new[] { "CurrentTier", "EscalationStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_EscalationId",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "EscalationId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_EscalationStarted~",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "EscalationStartedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_EscalationStatus",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "EscalationStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_EventId",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "EventId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_HumanGateAcknowle~",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "HumanGateAcknowledged");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_HumanGateRequired",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "HumanGateRequired");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_HumanGateRequired~",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                columns: new[] { "HumanGateRequired", "HumanGateAcknowledged" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_TierName",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "TierName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_TierSlaBreached",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "TierSlaBreached");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_TriggerType",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "TriggerType");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_sentinel_escalations_UETR",
                schema: "settlement_authority",
                table: "settlement_authority_sentinel_escalations",
                column: "UETR");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_AssertionId",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "AssertionId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_BankCode",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "BankCode");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_BankCode_StepSta~",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                columns: new[] { "BankCode", "StepStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_BankName",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "BankName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_EvidencePackId",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "EvidencePackId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_ExecutedAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "ExecutedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_IsAdapted",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "IsAdapted");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_IsBlocked",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "IsBlocked");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_PlanId",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "PlanId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_PlanId_StepOrder",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                columns: new[] { "PlanId", "StepOrder" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_PlanId_StepStatus",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                columns: new[] { "PlanId", "StepStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_ScheduledAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "ScheduledAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_StepId",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "StepId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_StepOrder",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "StepOrder");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plan_steps_StepStatus",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plan_steps",
                column: "StepStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_CreatedAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_ExecutionCompletedAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "ExecutionCompletedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_ExecutionStartedAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "ExecutionStartedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_KoreId",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_PlanId",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "PlanId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_PlanName",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "PlanName");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_PlannedAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "PlannedAt");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_PlanStatus",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "PlanStatus");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_PlanStatus_PlannedAt",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                columns: new[] { "PlanStatus", "PlannedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_Strategy",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                column: "Strategy");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_authority_withdrawal_plans_Strategy_PlanStatus",
                schema: "settlement_authority",
                table: "settlement_authority_withdrawal_plans",
                columns: new[] { "Strategy", "PlanStatus" });

            migrationBuilder.CreateIndex(
                name: "IX_shadow_ledger_mapping_bank_swift_shadow_ledger_type",
                schema: "treasury",
                table: "shadow_ledger_mapping",
                columns: new[] { "bank_swift", "shadow_ledger_type" });

            migrationBuilder.CreateIndex(
                name: "IX_shadow_ledger_mapping_detected_at",
                schema: "treasury",
                table: "shadow_ledger_mapping",
                column: "detected_at");

            migrationBuilder.CreateIndex(
                name: "IX_shadow_ledger_mapping_impairment_type",
                schema: "treasury",
                table: "shadow_ledger_mapping",
                column: "impairment_type");

            migrationBuilder.CreateIndex(
                name: "IX_shadow_ledger_mapping_ledger_truth_event_id",
                schema: "treasury",
                table: "shadow_ledger_mapping",
                column: "ledger_truth_event_id");

            migrationBuilder.CreateIndex(
                name: "IX_shadow_ledger_mapping_resolution_status",
                schema: "treasury",
                table: "shadow_ledger_mapping",
                column: "resolution_status");

            migrationBuilder.CreateIndex(
                name: "IX_teams_approval_case_status",
                schema: "teams",
                table: "teams_approval",
                columns: new[] { "case_id", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_approval_expires",
                schema: "teams",
                table: "teams_approval",
                column: "expires_at");

            migrationBuilder.CreateIndex(
                name: "IX_teams_approval_status_created",
                schema: "teams",
                table: "teams_approval",
                columns: new[] { "status", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_approval_decision_actor",
                schema: "teams",
                table: "teams_approval_decision",
                column: "actor_aad_id");

            migrationBuilder.CreateIndex(
                name: "IX_teams_approval_decision_approval",
                schema: "teams",
                table: "teams_approval_decision",
                column: "approval_id");

            migrationBuilder.CreateIndex(
                name: "IX_teams_approval_decision_group_decision",
                schema: "teams",
                table: "teams_approval_decision",
                columns: new[] { "actor_group", "decision" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_audit_log_action_timestamp",
                schema: "teams",
                table: "teams_audit_log",
                columns: new[] { "action", "timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_audit_log_actor_timestamp",
                schema: "teams",
                table: "teams_audit_log",
                columns: new[] { "actor_aad_id", "timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_audit_log_case_timestamp",
                schema: "teams",
                table: "teams_audit_log",
                columns: new[] { "case_id", "timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_audit_log_correlation",
                schema: "teams",
                table: "teams_audit_log",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_teams_audit_log_success_timestamp",
                schema: "teams",
                table: "teams_audit_log",
                columns: new[] { "success", "timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_case_bank_state",
                schema: "teams",
                table: "teams_case",
                columns: new[] { "bank", "state" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_case_channel_message",
                schema: "teams",
                table: "teams_case",
                columns: new[] { "teams_channel_id", "teams_message_id" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_case_kore_id",
                schema: "teams",
                table: "teams_case",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_teams_case_state_created",
                schema: "teams",
                table: "teams_case",
                columns: new[] { "state", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_case_trn",
                schema: "teams",
                table: "teams_case",
                column: "trn");

            migrationBuilder.CreateIndex(
                name: "IX_teams_case_uetr",
                schema: "teams",
                table: "teams_case",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_teams_escalation_pack_bank_created",
                schema: "teams",
                table: "teams_escalation_pack",
                columns: new[] { "bank", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_escalation_pack_case_created",
                schema: "teams",
                table: "teams_escalation_pack",
                columns: new[] { "case_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_teams_escalation_pack_hash",
                schema: "teams",
                table: "teams_escalation_pack",
                column: "hash_sha256");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_override_posting_asserted_at",
                schema: "treasury",
                table: "treasury_override_posting",
                column: "asserted_at");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_override_posting_assertion_status",
                schema: "treasury",
                table: "treasury_override_posting",
                column: "assertion_status");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_override_posting_bank_swift",
                schema: "treasury",
                table: "treasury_override_posting",
                column: "bank_swift");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_override_posting_kore_id",
                schema: "treasury",
                table: "treasury_override_posting",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_override_posting_ledger_truth_event_id",
                schema: "treasury",
                table: "treasury_override_posting",
                column: "ledger_truth_event_id");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_override_posting_vault_id",
                schema: "treasury",
                table: "treasury_override_posting",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryApprovalRecords_TreasuryPaymentIntentId",
                table: "TreasuryApprovalRecords",
                column: "TreasuryPaymentIntentId");

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryCryptoWithdrawals_MarketOrderId",
                table: "TreasuryCryptoWithdrawals",
                column: "MarketOrderId");

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryFedwireDetails_TreasuryPaymentIntentId",
                table: "TreasuryFedwireDetails",
                column: "TreasuryPaymentIntentId");

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryLiquidityCredits_TreasuryPaymentIntentId",
                table: "TreasuryLiquidityCredits",
                column: "TreasuryPaymentIntentId");

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryMarketOrders_LiquidityCreditId",
                table: "TreasuryMarketOrders",
                column: "LiquidityCreditId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "axiomatic_state_machines",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "convergence_obligations",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "forensic_regulator_pack",
                schema: "treasury");

            migrationBuilder.DropTable(
                name: "invariant_violations",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "settlement_authority_audit_hashes",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_bank_acks",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_events",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_evidence_packs",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_force_release_notices",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_ledger_exposures",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_posting_assertions",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_regulator_cases",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_sentinel_escalations",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_withdrawal_plan_steps",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "settlement_authority_withdrawal_plans",
                schema: "settlement_authority");

            migrationBuilder.DropTable(
                name: "teams_approval_decision",
                schema: "teams");

            migrationBuilder.DropTable(
                name: "teams_audit_log",
                schema: "teams");

            migrationBuilder.DropTable(
                name: "teams_escalation_pack",
                schema: "teams");

            migrationBuilder.DropTable(
                name: "treasury_override_posting",
                schema: "treasury");

            migrationBuilder.DropTable(
                name: "TreasuryApprovalRecords");

            migrationBuilder.DropTable(
                name: "TreasuryCryptoPurchaseAuditTrail");

            migrationBuilder.DropTable(
                name: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropTable(
                name: "TreasuryFedwireDetails");

            migrationBuilder.DropTable(
                name: "TreasuryWhitelistedWallets");

            migrationBuilder.DropTable(
                name: "acknowledgement_events",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "sentinel_enforcement_action",
                schema: "treasury");

            migrationBuilder.DropTable(
                name: "foundational_invariants",
                schema: "invariants");

            migrationBuilder.DropTable(
                name: "teams_approval",
                schema: "teams");

            migrationBuilder.DropTable(
                name: "TreasuryMarketOrders");

            migrationBuilder.DropTable(
                name: "shadow_ledger_mapping",
                schema: "treasury");

            migrationBuilder.DropTable(
                name: "teams_case",
                schema: "teams");

            migrationBuilder.DropTable(
                name: "TreasuryLiquidityCredits");

            migrationBuilder.DropTable(
                name: "ledger_truth_event",
                schema: "treasury");

            migrationBuilder.DropTable(
                name: "TreasuryPaymentIntents");
        }
    }
}
