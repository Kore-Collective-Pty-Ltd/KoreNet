using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddRegulatoryRestrictionsTable : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_TreasuryCryptoWithdrawals_TreasuryMarketOrders_MarketOrderId",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropPrimaryKey(
                name: "PK_TreasuryCryptoWithdrawals",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropIndex(
                name: "IX_TreasuryCryptoWithdrawals_MarketOrderId",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropColumn(
                name: "ActualGasUsd",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropColumn(
                name: "BlockHash",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropColumn(
                name: "BlockNumber",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropColumn(
                name: "CurrentConfirmations",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropColumn(
                name: "EstimatedGasUsd",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropColumn(
                name: "GasPriceGwei",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.DropColumn(
                name: "RequiredConfirmations",
                table: "TreasuryCryptoWithdrawals");

            migrationBuilder.EnsureSchema(
                name: "railsync");

            migrationBuilder.EnsureSchema(
                name: "treasury_crypto");

            migrationBuilder.RenameTable(
                name: "TreasuryCryptoWithdrawals",
                newName: "treasury_crypto_withdrawals",
                newSchema: "treasury_crypto");

            migrationBuilder.RenameColumn(
                name: "MarketOrderId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                newName: "TreasuryCryptoMarketOrderId");

            migrationBuilder.RenameColumn(
                name: "GasLimit",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                newName: "Confirmations");

            migrationBuilder.RenameColumn(
                name: "ConfirmedAt",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                newName: "UpdatedAt");

            migrationBuilder.AlterColumn<string>(
                name: "WithdrawalId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "character varying(50)",
                maxLength: 50,
                nullable: false,
                defaultValue: "",
                oldClrType: typeof(string),
                oldType: "character varying(100)",
                oldMaxLength: 100,
                oldNullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "TxId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "character varying(66)",
                oldMaxLength: 66,
                oldNullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "Status",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "character varying(50)",
                maxLength: 50,
                nullable: false,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AlterColumn<string>(
                name: "ErrorMessage",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "character varying(500)",
                maxLength: 500,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "character varying(1000)",
                oldMaxLength: 1000,
                oldNullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "DestinationAddress",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "character varying(100)",
                maxLength: 100,
                nullable: false,
                oldClrType: typeof(string),
                oldType: "character varying(42)",
                oldMaxLength: 42);

            migrationBuilder.AddColumn<DateTime>(
                name: "ConfirmedOnChainAt",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "ExternalWithdrawalId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "character varying(100)",
                maxLength: 100,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<decimal>(
                name: "Fee",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                type: "numeric(38,8)",
                precision: 38,
                scale: 8,
                nullable: true);

            migrationBuilder.AddPrimaryKey(
                name: "PK_treasury_crypto_withdrawals",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                column: "Id");

            migrationBuilder.CreateTable(
                name: "canonical_payment",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    direction = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    corridor = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    expected_gross_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: false),
                    expected_net_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    payer_identifier = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    payer_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    payer_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    payee_identifier = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    payee_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    payee_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    sending_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    receiving_account = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    source_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    target_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    value_date_expected = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    value_date_actual = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    classification = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    booking_instruction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    risk_flags_json = table.Column<string>(type: "text", nullable: true),
                    finality_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    economic_finality = table.Column<bool>(type: "boolean", nullable: false),
                    economic_finality_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    trn = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    rail = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    rail_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    rail_sync_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    rail_sync_state_entered_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    previous_rail_sync_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    nostro_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    gl_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    fee_model = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    total_fees = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: true),
                    remittance_info = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_canonical_payment", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "external_event",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    external_event_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    received_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    event_time_raw = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    raw_payload = table.Column<string>(type: "jsonb", nullable: false),
                    normalized_payload = table.Column<string>(type: "jsonb", nullable: true),
                    idempotency_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    payload_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    transaction_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    value_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    sender_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    receiver_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    account_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    statement_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    statement_line_index = table.Column<int>(type: "integer", nullable: true),
                    processed = table.Column<bool>(type: "boolean", nullable: false),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    processing_result = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    processing_error = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    occurrence_count = table.Column<int>(type: "integer", nullable: false),
                    last_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_external_event", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "idempotency_key",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    event_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    first_event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    first_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    last_seen_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    occurrence_count = table.Column<int>(type: "integer", nullable: false),
                    all_event_ids_json = table.Column<string>(type: "text", nullable: true),
                    first_payload_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    processed = table.Column<bool>(type: "boolean", nullable: false),
                    processed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    processing_result = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: true),
                    key_components_json = table.Column<string>(type: "jsonb", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_idempotency_key", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "regulatory_restrictions",
                columns: table => new
                {
                    restriction_id = table.Column<Guid>(type: "uuid", nullable: false),
                    entity_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    restriction_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    regulatory_reference = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    sanctions_program = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    fedwire_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    source = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    deactivated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    deactivated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_regulatory_restrictions", x => x.restriction_id);
                });

            migrationBuilder.CreateTable(
                name: "treasury_crypto_audit_trail",
                schema: "treasury_crypto",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    CorrelationId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EventType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EntityId = table.Column<Guid>(type: "uuid", nullable: true),
                    PayloadJson = table.Column<string>(type: "text", nullable: false),
                    PayloadHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    SignedHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    SignedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IpAddress = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    UserAgent = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_crypto_audit_trail", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "treasury_crypto_payment_intents",
                schema: "treasury_crypto",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    CorrelationId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    IdempotencyKey = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AmountUsd = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    SourceCurrency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    SourceBank = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Rail = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    TargetAsset = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    OrderType = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    WithdrawalNetwork = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    DestinationWallet = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    RequestedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Memo = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    DeadlineUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    ErrorCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_crypto_payment_intents", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryCryptoPurchaseWithdrawals",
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
                    table.PrimaryKey("PK_TreasuryCryptoPurchaseWithdrawals", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TreasuryCryptoPurchaseWithdrawals_TreasuryMarketOrders_Mark~",
                        column: x => x.MarketOrderId,
                        principalTable: "TreasuryMarketOrders",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "evidence_bundle",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    bundle_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    bundle_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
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
                    artifact_count = table.Column<int>(type: "integer", nullable: false),
                    bundle_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    blockchain_anchor_tx = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    blockchain_anchor_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    exported_for_audit = table.Column<bool>(type: "boolean", nullable: false),
                    exported_for_audit_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_export_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    exported_for_regulator = table.Column<bool>(type: "boolean", nullable: false),
                    exported_for_regulator_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    regulator_export_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    exported_for_discovery = table.Column<bool>(type: "boolean", nullable: false),
                    exported_for_discovery_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    discovery_export_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    blob_path = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    blob_size_bytes = table.Column<long>(type: "bigint", nullable: true),
                    export_format = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    legal_hold = table.Column<bool>(type: "boolean", nullable: false),
                    legal_hold_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    legal_hold_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    retention_days = table.Column<int>(type: "integer", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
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

            migrationBuilder.CreateTable(
                name: "reconciliation_break",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    break_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    break_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: true),
                    kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    severity = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    previous_status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: true),
                    owner_queue = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    assigned_to = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    opened_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_deadline = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    sla_breached = table.Column<bool>(type: "boolean", nullable: false),
                    sla_breached_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    age_bucket = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    title = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    description = table.Column<string>(type: "character varying(4000)", maxLength: 4000, nullable: true),
                    evidence_bundle_json = table.Column<string>(type: "jsonb", nullable: true),
                    expected_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    actual_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    amount_variance = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    nostro_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    gl_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    subledger_account_ref = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    external_event_ids_json = table.Column<string>(type: "text", nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(4000)", maxLength: 4000, nullable: true),
                    resolution_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    resolution_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolved_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    escalation_count = table.Column<int>(type: "integer", nullable: false),
                    last_escalated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    escalation_history_json = table.Column<string>(type: "text", nullable: true),
                    audit_trail_json = table.Column<string>(type: "jsonb", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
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

            migrationBuilder.CreateTable(
                name: "artifact_link",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    external_event_id = table.Column<Guid>(type: "uuid", nullable: false),
                    match_strength = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    match_reason = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    confidence_score = table.Column<decimal>(type: "numeric(5,4)", precision: 5, scale: 4, nullable: false),
                    matching_tier = table.Column<int>(type: "integer", nullable: false),
                    matched_fields_json = table.Column<string>(type: "text", nullable: true),
                    matched_values_json = table.Column<string>(type: "jsonb", nullable: true),
                    is_manual = table.Column<bool>(type: "boolean", nullable: false),
                    manual_linked_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    manual_link_reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    verified = table.Column<bool>(type: "boolean", nullable: false),
                    verified_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verified_by = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    disputed = table.Column<bool>(type: "boolean", nullable: false),
                    dispute_reason = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    amount_variance = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    variance_explanation = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    variance_within_tolerance = table.Column<bool>(type: "boolean", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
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

            migrationBuilder.CreateTable(
                name: "treasury_crypto_approval_records",
                schema: "treasury_crypto",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryCryptoPaymentIntentId = table.Column<Guid>(type: "uuid", nullable: false),
                    ApproverKoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    ApproverName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    ApprovalType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    LickVariant = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    SignatureTimestamp = table.Column<long>(type: "bigint", nullable: false),
                    ApprovedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Comments = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_crypto_approval_records", x => x.Id);
                    table.ForeignKey(
                        name: "FK_treasury_crypto_approval_records_treasury_crypto_payment_in~",
                        column: x => x.TreasuryCryptoPaymentIntentId,
                        principalSchema: "treasury_crypto",
                        principalTable: "treasury_crypto_payment_intents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "treasury_crypto_fedwire_details",
                schema: "treasury_crypto",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryCryptoPaymentIntentId = table.Column<Guid>(type: "uuid", nullable: false),
                    FedwireId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    IMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    OMAD = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Sender = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    SenderBic = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    SenderRoutingNumber = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AckAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SettledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    RawFedwireMessage = table.Column<string>(type: "text", nullable: true),
                    RawAckMessage = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_crypto_fedwire_details", x => x.Id);
                    table.ForeignKey(
                        name: "FK_treasury_crypto_fedwire_details_treasury_crypto_payment_int~",
                        column: x => x.TreasuryCryptoPaymentIntentId,
                        principalSchema: "treasury_crypto",
                        principalTable: "treasury_crypto_payment_intents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "treasury_crypto_liquidity_credits",
                schema: "treasury_crypto",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryCryptoPaymentIntentId = table.Column<Guid>(type: "uuid", nullable: false),
                    CreditId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AmountUsd = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    LiquidityPoolId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    CreditedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_crypto_liquidity_credits", x => x.Id);
                    table.ForeignKey(
                        name: "FK_treasury_crypto_liquidity_credits_treasury_crypto_payment_i~",
                        column: x => x.TreasuryCryptoPaymentIntentId,
                        principalSchema: "treasury_crypto",
                        principalTable: "treasury_crypto_payment_intents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "treasury_crypto_state_transitions",
                schema: "treasury_crypto",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryCryptoPaymentIntentId = table.Column<Guid>(type: "uuid", nullable: false),
                    FromState = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ToState = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Trigger = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TransitionedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    TransitionedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_crypto_state_transitions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_treasury_crypto_state_transitions_treasury_crypto_payment_i~",
                        column: x => x.TreasuryCryptoPaymentIntentId,
                        principalSchema: "treasury_crypto",
                        principalTable: "treasury_crypto_payment_intents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "reversal",
                schema: "railsync",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    reversal_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    original_payment_id = table.Column<Guid>(type: "uuid", nullable: false),
                    original_kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    reversal_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    original_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: false),
                    recovered_amount = table.Column<decimal>(type: "numeric(20,4)", precision: 20, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    reason_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    recovery_confirmed = table.Column<bool>(type: "boolean", nullable: false),
                    recovery_confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    recovery_evidence_json = table.Column<string>(type: "jsonb", nullable: true),
                    trigger_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    recovery_event_id = table.Column<Guid>(type: "uuid", nullable: true),
                    reversal_uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    reversal_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    initiating_party = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    ledger_updated = table.Column<bool>(type: "boolean", nullable: false),
                    ledger_updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    break_id = table.Column<Guid>(type: "uuid", nullable: true),
                    correlation_id = table.Column<Guid>(type: "uuid", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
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

            migrationBuilder.CreateTable(
                name: "treasury_crypto_market_orders",
                schema: "treasury_crypto",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    TreasuryCryptoLiquidityCreditId = table.Column<Guid>(type: "uuid", nullable: false),
                    OrderId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ExternalOrderId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Asset = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    Side = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Type = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    TradingPair = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    QuoteAmountUsd = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    FilledAmount = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    AvgPrice = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    Fee = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    FeeCurrency = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    Exchange = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    FilledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ConfirmedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    RawOrderResponse = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_treasury_crypto_market_orders", x => x.Id);
                    table.ForeignKey(
                        name: "FK_treasury_crypto_market_orders_treasury_crypto_liquidity_cre~",
                        column: x => x.TreasuryCryptoLiquidityCreditId,
                        principalSchema: "treasury_crypto",
                        principalTable: "treasury_crypto_liquidity_credits",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_withdrawals_ExternalWithdrawalId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                column: "ExternalWithdrawalId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_withdrawals_Status",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_withdrawals_TreasuryCryptoMarketOrderId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                column: "TreasuryCryptoMarketOrderId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_withdrawals_TxId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                column: "TxId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_withdrawals_WithdrawalId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                column: "WithdrawalId");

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
                name: "IX_artifact_link_payment_id",
                schema: "railsync",
                table: "artifact_link",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_artifact_link_payment_id_external_event_id",
                schema: "railsync",
                table: "artifact_link",
                columns: new[] { "payment_id", "external_event_id" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_classification",
                schema: "railsync",
                table: "canonical_payment",
                column: "classification");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_corridor",
                schema: "railsync",
                table: "canonical_payment",
                column: "corridor");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_created_at",
                schema: "railsync",
                table: "canonical_payment",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_direction",
                schema: "railsync",
                table: "canonical_payment",
                column: "direction");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_economic_finality",
                schema: "railsync",
                table: "canonical_payment",
                column: "economic_finality");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_finality_state",
                schema: "railsync",
                table: "canonical_payment",
                column: "finality_state");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_kore_id",
                schema: "railsync",
                table: "canonical_payment",
                column: "kore_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_rail_sync_state",
                schema: "railsync",
                table: "canonical_payment",
                column: "rail_sync_state");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_uetr",
                schema: "railsync",
                table: "canonical_payment",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_canonical_payment_value_date_expected",
                schema: "railsync",
                table: "canonical_payment",
                column: "value_date_expected");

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

            migrationBuilder.CreateIndex(
                name: "IX_evidence_bundle_payment_id",
                schema: "railsync",
                table: "evidence_bundle",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_event_time_raw",
                schema: "railsync",
                table: "external_event",
                column: "event_time_raw");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_event_type",
                schema: "railsync",
                table: "external_event",
                column: "event_type");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_idempotency_key",
                schema: "railsync",
                table: "external_event",
                column: "idempotency_key",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_external_event_processed",
                schema: "railsync",
                table: "external_event",
                column: "processed");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_received_at",
                schema: "railsync",
                table: "external_event",
                column: "received_at");

            migrationBuilder.CreateIndex(
                name: "IX_external_event_source",
                schema: "railsync",
                table: "external_event",
                column: "source");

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
                name: "IX_idempotency_key_source_event_type",
                schema: "railsync",
                table: "idempotency_key",
                columns: new[] { "source", "event_type" });

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_age_bucket",
                schema: "railsync",
                table: "reconciliation_break",
                column: "age_bucket");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_break_type",
                schema: "railsync",
                table: "reconciliation_break",
                column: "break_type");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_opened_at",
                schema: "railsync",
                table: "reconciliation_break",
                column: "opened_at");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_owner_queue",
                schema: "railsync",
                table: "reconciliation_break",
                column: "owner_queue");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_owner_queue_status",
                schema: "railsync",
                table: "reconciliation_break",
                columns: new[] { "owner_queue", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_payment_id",
                schema: "railsync",
                table: "reconciliation_break",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_severity",
                schema: "railsync",
                table: "reconciliation_break",
                column: "severity");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_sla_deadline",
                schema: "railsync",
                table: "reconciliation_break",
                column: "sla_deadline");

            migrationBuilder.CreateIndex(
                name: "IX_reconciliation_break_status",
                schema: "railsync",
                table: "reconciliation_break",
                column: "status");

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
                name: "IX_reversal_break_id",
                schema: "railsync",
                table: "reversal",
                column: "break_id");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_created_at",
                schema: "railsync",
                table: "reversal",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_original_payment_id",
                schema: "railsync",
                table: "reversal",
                column: "original_payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_reversal_recovery_confirmed",
                schema: "railsync",
                table: "reversal",
                column: "recovery_confirmed");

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
                name: "IX_treasury_crypto_approval_records_ApproverKoreId",
                schema: "treasury_crypto",
                table: "treasury_crypto_approval_records",
                column: "ApproverKoreId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_approval_records_TreasuryCryptoPaymentInte~1",
                schema: "treasury_crypto",
                table: "treasury_crypto_approval_records",
                columns: new[] { "TreasuryCryptoPaymentIntentId", "ApproverKoreId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_approval_records_TreasuryCryptoPaymentInten~",
                schema: "treasury_crypto",
                table: "treasury_crypto_approval_records",
                column: "TreasuryCryptoPaymentIntentId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_audit_trail_CorrelationId",
                schema: "treasury_crypto",
                table: "treasury_crypto_audit_trail",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_audit_trail_CreatedAt",
                schema: "treasury_crypto",
                table: "treasury_crypto_audit_trail",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_audit_trail_EntityType",
                schema: "treasury_crypto",
                table: "treasury_crypto_audit_trail",
                column: "EntityType");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_audit_trail_EventType",
                schema: "treasury_crypto",
                table: "treasury_crypto_audit_trail",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_fedwire_details_FedwireId",
                schema: "treasury_crypto",
                table: "treasury_crypto_fedwire_details",
                column: "FedwireId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_fedwire_details_IMAD",
                schema: "treasury_crypto",
                table: "treasury_crypto_fedwire_details",
                column: "IMAD");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_fedwire_details_Status",
                schema: "treasury_crypto",
                table: "treasury_crypto_fedwire_details",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_fedwire_details_TreasuryCryptoPaymentIntent~",
                schema: "treasury_crypto",
                table: "treasury_crypto_fedwire_details",
                column: "TreasuryCryptoPaymentIntentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_liquidity_credits_CreditId",
                schema: "treasury_crypto",
                table: "treasury_crypto_liquidity_credits",
                column: "CreditId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_liquidity_credits_Status",
                schema: "treasury_crypto",
                table: "treasury_crypto_liquidity_credits",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_liquidity_credits_TreasuryCryptoPaymentInte~",
                schema: "treasury_crypto",
                table: "treasury_crypto_liquidity_credits",
                column: "TreasuryCryptoPaymentIntentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_market_orders_ExternalOrderId",
                schema: "treasury_crypto",
                table: "treasury_crypto_market_orders",
                column: "ExternalOrderId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_market_orders_OrderId",
                schema: "treasury_crypto",
                table: "treasury_crypto_market_orders",
                column: "OrderId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_market_orders_Status",
                schema: "treasury_crypto",
                table: "treasury_crypto_market_orders",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_market_orders_TreasuryCryptoLiquidityCredit~",
                schema: "treasury_crypto",
                table: "treasury_crypto_market_orders",
                column: "TreasuryCryptoLiquidityCreditId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_payment_intents_CorrelationId",
                schema: "treasury_crypto",
                table: "treasury_crypto_payment_intents",
                column: "CorrelationId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_payment_intents_CreatedAt",
                schema: "treasury_crypto",
                table: "treasury_crypto_payment_intents",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_payment_intents_IdempotencyKey",
                schema: "treasury_crypto",
                table: "treasury_crypto_payment_intents",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_payment_intents_KoreId",
                schema: "treasury_crypto",
                table: "treasury_crypto_payment_intents",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_payment_intents_Status",
                schema: "treasury_crypto",
                table: "treasury_crypto_payment_intents",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_state_transitions_TransitionedAt",
                schema: "treasury_crypto",
                table: "treasury_crypto_state_transitions",
                column: "TransitionedAt");

            migrationBuilder.CreateIndex(
                name: "IX_treasury_crypto_state_transitions_TreasuryCryptoPaymentInte~",
                schema: "treasury_crypto",
                table: "treasury_crypto_state_transitions",
                column: "TreasuryCryptoPaymentIntentId");

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryCryptoPurchaseWithdrawals_MarketOrderId",
                table: "TreasuryCryptoPurchaseWithdrawals",
                column: "MarketOrderId");

            migrationBuilder.AddForeignKey(
                name: "FK_treasury_crypto_withdrawals_treasury_crypto_market_orders_T~",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals",
                column: "TreasuryCryptoMarketOrderId",
                principalSchema: "treasury_crypto",
                principalTable: "treasury_crypto_market_orders",
                principalColumn: "Id",
                onDelete: ReferentialAction.Cascade);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_treasury_crypto_withdrawals_treasury_crypto_market_orders_T~",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropTable(
                name: "artifact_link",
                schema: "railsync");

            migrationBuilder.DropTable(
                name: "evidence_bundle",
                schema: "railsync");

            migrationBuilder.DropTable(
                name: "idempotency_key",
                schema: "railsync");

            migrationBuilder.DropTable(
                name: "regulatory_restrictions");

            migrationBuilder.DropTable(
                name: "reversal",
                schema: "railsync");

            migrationBuilder.DropTable(
                name: "treasury_crypto_approval_records",
                schema: "treasury_crypto");

            migrationBuilder.DropTable(
                name: "treasury_crypto_audit_trail",
                schema: "treasury_crypto");

            migrationBuilder.DropTable(
                name: "treasury_crypto_fedwire_details",
                schema: "treasury_crypto");

            migrationBuilder.DropTable(
                name: "treasury_crypto_market_orders",
                schema: "treasury_crypto");

            migrationBuilder.DropTable(
                name: "treasury_crypto_state_transitions",
                schema: "treasury_crypto");

            migrationBuilder.DropTable(
                name: "TreasuryCryptoPurchaseWithdrawals");

            migrationBuilder.DropTable(
                name: "external_event",
                schema: "railsync");

            migrationBuilder.DropTable(
                name: "reconciliation_break",
                schema: "railsync");

            migrationBuilder.DropTable(
                name: "treasury_crypto_liquidity_credits",
                schema: "treasury_crypto");

            migrationBuilder.DropTable(
                name: "canonical_payment",
                schema: "railsync");

            migrationBuilder.DropTable(
                name: "treasury_crypto_payment_intents",
                schema: "treasury_crypto");

            migrationBuilder.DropPrimaryKey(
                name: "PK_treasury_crypto_withdrawals",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropIndex(
                name: "IX_treasury_crypto_withdrawals_ExternalWithdrawalId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropIndex(
                name: "IX_treasury_crypto_withdrawals_Status",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropIndex(
                name: "IX_treasury_crypto_withdrawals_TreasuryCryptoMarketOrderId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropIndex(
                name: "IX_treasury_crypto_withdrawals_TxId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropIndex(
                name: "IX_treasury_crypto_withdrawals_WithdrawalId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropColumn(
                name: "ConfirmedOnChainAt",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropColumn(
                name: "ExternalWithdrawalId",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.DropColumn(
                name: "Fee",
                schema: "treasury_crypto",
                table: "treasury_crypto_withdrawals");

            migrationBuilder.RenameTable(
                name: "treasury_crypto_withdrawals",
                schema: "treasury_crypto",
                newName: "TreasuryCryptoWithdrawals");

            migrationBuilder.RenameColumn(
                name: "UpdatedAt",
                table: "TreasuryCryptoWithdrawals",
                newName: "ConfirmedAt");

            migrationBuilder.RenameColumn(
                name: "TreasuryCryptoMarketOrderId",
                table: "TreasuryCryptoWithdrawals",
                newName: "MarketOrderId");

            migrationBuilder.RenameColumn(
                name: "Confirmations",
                table: "TreasuryCryptoWithdrawals",
                newName: "GasLimit");

            migrationBuilder.AlterColumn<string>(
                name: "WithdrawalId",
                table: "TreasuryCryptoWithdrawals",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "character varying(50)",
                oldMaxLength: 50);

            migrationBuilder.AlterColumn<string>(
                name: "TxId",
                table: "TreasuryCryptoWithdrawals",
                type: "character varying(66)",
                maxLength: 66,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "character varying(100)",
                oldMaxLength: 100,
                oldNullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "Status",
                table: "TreasuryCryptoWithdrawals",
                type: "integer",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "character varying(50)",
                oldMaxLength: 50);

            migrationBuilder.AlterColumn<string>(
                name: "ErrorMessage",
                table: "TreasuryCryptoWithdrawals",
                type: "character varying(1000)",
                maxLength: 1000,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "character varying(500)",
                oldMaxLength: 500,
                oldNullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "DestinationAddress",
                table: "TreasuryCryptoWithdrawals",
                type: "character varying(42)",
                maxLength: 42,
                nullable: false,
                oldClrType: typeof(string),
                oldType: "character varying(100)",
                oldMaxLength: 100);

            migrationBuilder.AddColumn<decimal>(
                name: "ActualGasUsd",
                table: "TreasuryCryptoWithdrawals",
                type: "numeric(38,8)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "BlockHash",
                table: "TreasuryCryptoWithdrawals",
                type: "character varying(66)",
                maxLength: 66,
                nullable: true);

            migrationBuilder.AddColumn<long>(
                name: "BlockNumber",
                table: "TreasuryCryptoWithdrawals",
                type: "bigint",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "CurrentConfirmations",
                table: "TreasuryCryptoWithdrawals",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<decimal>(
                name: "EstimatedGasUsd",
                table: "TreasuryCryptoWithdrawals",
                type: "numeric(38,8)",
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "GasPriceGwei",
                table: "TreasuryCryptoWithdrawals",
                type: "numeric(38,8)",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "RequiredConfirmations",
                table: "TreasuryCryptoWithdrawals",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddPrimaryKey(
                name: "PK_TreasuryCryptoWithdrawals",
                table: "TreasuryCryptoWithdrawals",
                column: "Id");

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryCryptoWithdrawals_MarketOrderId",
                table: "TreasuryCryptoWithdrawals",
                column: "MarketOrderId");

            migrationBuilder.AddForeignKey(
                name: "FK_TreasuryCryptoWithdrawals_TreasuryMarketOrders_MarketOrderId",
                table: "TreasuryCryptoWithdrawals",
                column: "MarketOrderId",
                principalTable: "TreasuryMarketOrders",
                principalColumn: "Id",
                onDelete: ReferentialAction.Cascade);
        }
    }
}
