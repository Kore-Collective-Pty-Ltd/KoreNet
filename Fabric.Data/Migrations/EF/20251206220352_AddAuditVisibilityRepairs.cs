using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddAuditVisibilityRepairs : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "audit_visibility_repairs",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    repair_job_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operation_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    target_entity_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    target_entity_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    kore_id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    beneficiary_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    previous_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    new_state = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    previous_visibility_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    new_visibility_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true),
                    repair_action = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    repair_details = table.Column<string>(type: "text", nullable: true),
                    sql_executed = table.Column<string>(type: "text", nullable: true),
                    affected_rows = table.Column<int>(type: "integer", nullable: false),
                    operator_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    operator_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    operator_role = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    is_idempotent = table.Column<bool>(type: "boolean", nullable: false),
                    idempotency_key = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    was_already_repaired = table.Column<bool>(type: "boolean", nullable: false),
                    success = table.Column<bool>(type: "boolean", nullable: false),
                    error_message = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    kore_chain_anchor_hash = table.Column<string>(type: "character varying(66)", maxLength: 66, nullable: true),
                    kore_chain_block_number = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    ull_broadcast_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sentinel_trigger_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_visibility_repairs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "CardRecords",
                columns: table => new
                {
                    Id = table.Column<string>(type: "text", nullable: false),
                    CardNumberHash = table.Column<string>(type: "text", nullable: false),
                    CardLast4 = table.Column<string>(type: "text", nullable: false),
                    CardNetwork = table.Column<string>(type: "text", nullable: false),
                    VaultId = table.Column<string>(type: "text", nullable: true),
                    IsPrimaryFunding = table.Column<bool>(type: "boolean", nullable: false),
                    Balance = table.Column<double>(type: "double precision", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    AvailableBalance = table.Column<double>(type: "double precision", nullable: false),
                    PendingBalance = table.Column<double>(type: "double precision", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsLocked = table.Column<bool>(type: "boolean", nullable: false),
                    AutoTopupEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    AutoTopupThreshold = table.Column<double>(type: "double precision", nullable: false),
                    AutoTopupAmount = table.Column<double>(type: "double precision", nullable: false),
                    DailyLimit = table.Column<double>(type: "double precision", nullable: true),
                    WeeklyLimit = table.Column<double>(type: "double precision", nullable: true),
                    MonthlyLimit = table.Column<double>(type: "double precision", nullable: true),
                    PerTransactionLimit = table.Column<double>(type: "double precision", nullable: true),
                    AtmDailyLimit = table.Column<double>(type: "double precision", nullable: true),
                    ThreeDSecureEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    ContactlessEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    OnlineTransactionsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    InternationalTransactionsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    AtmWithdrawalsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    LedgerSyncEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    BalanceSyncEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastModified = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditTrail = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CardRecords", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CardTransactions",
                columns: table => new
                {
                    id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    card_id = table.Column<string>(type: "text", nullable: false),
                    vault_id = table.Column<string>(type: "text", nullable: true),
                    transaction_type = table.Column<string>(type: "text", nullable: false),
                    amount = table.Column<double>(type: "double precision", nullable: false),
                    currency = table.Column<string>(type: "text", nullable: false),
                    settlement_type = table.Column<string>(type: "text", nullable: true),
                    settlement_id = table.Column<string>(type: "text", nullable: true),
                    settlement_status = table.Column<string>(type: "text", nullable: true),
                    blockchain_anchor_hash = table.Column<string>(type: "text", nullable: true),
                    reference = table.Column<string>(type: "text", nullable: true),
                    merchant_name = table.Column<string>(type: "text", nullable: true),
                    merchant_category = table.Column<string>(type: "text", nullable: true),
                    transaction_status = table.Column<string>(type: "text", nullable: true),
                    aml_check_passed = table.Column<bool>(type: "boolean", nullable: true),
                    sanctions_check_passed = table.Column<bool>(type: "boolean", nullable: true),
                    kyc_verification_passed = table.Column<bool>(type: "boolean", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    settled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_trail = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CardTransactions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "CardVaultPairings",
                columns: table => new
                {
                    id = table.Column<string>(type: "text", nullable: false),
                    card_id = table.Column<string>(type: "text", nullable: false),
                    vault_id = table.Column<string>(type: "text", nullable: false),
                    is_primary_funding = table.Column<bool>(type: "boolean", nullable: false),
                    pairing_status = table.Column<string>(type: "text", nullable: true),
                    paired_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    dissolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    dissolution_reason = table.Column<string>(type: "text", nullable: true),
                    audit_trail = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CardVaultPairings", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "cis_records",
                columns: table => new
                {
                    registration_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    corporation_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    date_of_incorporation = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    incorporated_city = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incorporated_state = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    incorporated_country = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    registered_address = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    mailing_address = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    bank_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    bank_address = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    swift_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    account_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    local_bank_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_officer = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    bank_notes = table.Column<string>(type: "text", nullable: true),
                    certification_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    certifying_officer = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    kyc_verified = table.Column<bool>(type: "boolean", nullable: false),
                    aml_cleared = table.Column<bool>(type: "boolean", nullable: false),
                    risk_level = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    last_verification_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verification_officer = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_cis_records", x => x.registration_number);
                });

            migrationBuilder.CreateTable(
                name: "credit_line_transactions",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    credit_line_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    transaction_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    linked_transfer_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    linked_treasury_transfer_id = table.Column<Guid>(type: "uuid", nullable: true),
                    description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    operation_kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    uetr = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    audit_tags = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_credit_line_transactions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "credit_lines",
                columns: table => new
                {
                    id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    account_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    account_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    limit_amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    used_amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    available_amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    interest_rate = table.Column<decimal>(type: "numeric(10,4)", precision: 10, scale: 4, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    operation_kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    sovereign_certificate_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ull_broadcast_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    funding_source_vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    bank_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    bank_swift_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    account_number = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    relationship_manager_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    relationship_manager_email = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    bank_officer_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    bank_officer_email = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_spendable = table.Column<bool>(type: "boolean", nullable: false),
                    is_callable = table.Column<bool>(type: "boolean", nullable: false),
                    is_monetisable = table.Column<bool>(type: "boolean", nullable: false),
                    is_tradable = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_credit_lines", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "Identities",
                columns: table => new
                {
                    Id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    Username = table.Column<string>(type: "text", nullable: true),
                    Email = table.Column<string>(type: "text", nullable: true),
                    PasswordHash = table.Column<byte[]>(type: "bytea", nullable: true),
                    PasswordSalt = table.Column<byte[]>(type: "bytea", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    DisplayNumber = table.Column<int>(type: "integer", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Identities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "KoreCurrencies",
                columns: table => new
                {
                    Code = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    Hex = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreCurrencies", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreGuidRegistry",
                columns: table => new
                {
                    DisplayId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    FullGuid = table.Column<Guid>(type: "uuid", nullable: false),
                    Metadata = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreGuidRegistry", x => x.DisplayId);
                });

            migrationBuilder.CreateTable(
                name: "KoreIdTypes",
                columns: table => new
                {
                    Code = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreIdTypes", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreNetworkCurrents",
                columns: table => new
                {
                    Code = table.Column<string>(type: "character varying(8)", maxLength: 8, nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetworkCurrents", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreNetworks",
                columns: table => new
                {
                    Code = table.Column<string>(type: "character varying(5)", maxLength: 5, nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetworks", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreSequences",
                columns: table => new
                {
                    MonthYear = table.Column<string>(type: "character varying(4)", maxLength: 4, nullable: false),
                    CurrentType = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: false),
                    Treasury = table.Column<string>(type: "character varying(1)", maxLength: 1, nullable: false),
                    Network = table.Column<string>(type: "character varying(5)", maxLength: 5, nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    ParentSequence = table.Column<int>(type: "integer", nullable: false),
                    CurrentSequence = table.Column<int>(type: "integer", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreSequences", x => new { x.MonthYear, x.CurrentType, x.Treasury, x.Network, x.Currency });
                });

            migrationBuilder.CreateTable(
                name: "KoreTreasuries",
                columns: table => new
                {
                    Code = table.Column<string>(type: "character varying(1)", maxLength: 1, nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreTreasuries", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "MigrationNotifications",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    MigrationId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    NotificationType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Recipient = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SentAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RetryCount = table.Column<int>(type: "integer", nullable: false),
                    ErrorMessage = table.Column<string>(type: "text", nullable: true),
                    NotificationContent = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_MigrationNotifications", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "nostro_accounts",
                columns: table => new
                {
                    nostro_account_id = table.Column<string>(type: "text", nullable: false),
                    vault_id = table.Column<string>(type: "text", nullable: false),
                    bank_name = table.Column<string>(type: "text", nullable: false),
                    swift_code = table.Column<string>(type: "text", nullable: false),
                    account_number = table.Column<string>(type: "text", nullable: false),
                    currency = table.Column<string>(type: "text", nullable: false),
                    jurisdiction = table.Column<string>(type: "text", nullable: true),
                    current_balance = table.Column<double>(type: "double precision", nullable: false),
                    minimum_balance = table.Column<double>(type: "double precision", nullable: false),
                    maximum_balance = table.Column<double>(type: "double precision", nullable: false),
                    intermediary_bank = table.Column<string>(type: "text", nullable: true),
                    intermediary_swift = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "text", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_reconciled = table.Column<bool>(type: "boolean", nullable: false),
                    enable_auto_reconciliation = table.Column<bool>(type: "boolean", nullable: false),
                    enable_real_time_settlement = table.Column<bool>(type: "boolean", nullable: false),
                    authorized_signers = table.Column<string>(type: "text", nullable: true),
                    pending_transactions = table.Column<int>(type: "integer", nullable: false),
                    pending_amount = table.Column<double>(type: "double precision", nullable: false),
                    last_reconciliation_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_transaction_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nostro_accounts", x => x.nostro_account_id);
                });

            migrationBuilder.CreateTable(
                name: "nostro_payment_authorizations",
                columns: table => new
                {
                    authorization_id = table.Column<string>(type: "text", nullable: false),
                    vault_id = table.Column<string>(type: "text", nullable: false),
                    nostro_account_id = table.Column<string>(type: "text", nullable: false),
                    payment_type = table.Column<string>(type: "text", nullable: false),
                    daily_limit = table.Column<double>(type: "double precision", nullable: false),
                    transaction_limit = table.Column<double>(type: "double precision", nullable: false),
                    allowed_currencies = table.Column<string>(type: "text", nullable: true),
                    allowed_rails = table.Column<string>(type: "text", nullable: true),
                    require_multi_signature = table.Column<bool>(type: "boolean", nullable: false),
                    multi_signature_threshold = table.Column<int>(type: "integer", nullable: false),
                    authorized_signers = table.Column<string>(type: "text", nullable: true),
                    enable_auto_approval = table.Column<bool>(type: "boolean", nullable: false),
                    enable_compliance_checks = table.Column<bool>(type: "boolean", nullable: false),
                    status = table.Column<string>(type: "text", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nostro_payment_authorizations", x => x.authorization_id);
                });

            migrationBuilder.CreateTable(
                name: "nostro_transactions",
                columns: table => new
                {
                    transaction_id = table.Column<string>(type: "text", nullable: false),
                    payment_id = table.Column<string>(type: "text", nullable: true),
                    uetr = table.Column<string>(type: "text", nullable: true),
                    source_vault_id = table.Column<string>(type: "text", nullable: true),
                    target_nostro_account_id = table.Column<string>(type: "text", nullable: true),
                    amount = table.Column<double>(type: "double precision", nullable: false),
                    currency = table.Column<string>(type: "text", nullable: true),
                    payment_reference = table.Column<string>(type: "text", nullable: true),
                    payment_purpose = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "text", nullable: true),
                    swift_mt103 = table.Column<string>(type: "text", nullable: true),
                    pacs008_message = table.Column<string>(type: "text", nullable: true),
                    comprehensive_pdf_path = table.Column<string>(type: "text", nullable: true),
                    executed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    settlement_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    signers = table.Column<string>(type: "text", nullable: true),
                    enable_t0_settlement = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nostro_transactions", x => x.transaction_id);
                });

            migrationBuilder.CreateTable(
                name: "ProductionUsers",
                columns: table => new
                {
                    UserId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    Username = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    EncryptedEmail = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    EncryptedFullName = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    UserType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    SandboxUserId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastLoginAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    ComplianceVerified = table.Column<bool>(type: "boolean", nullable: false),
                    AssociatedVaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    Roles = table.Column<string>(type: "text", nullable: true),
                    KycAmlCertificateId = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    KycAmlValidatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LastComplianceCheckAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ApiKeyHash = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    ApiKeyCreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    FailedLoginAttempts = table.Column<int>(type: "integer", nullable: false),
                    AccountLockedUntil = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProductionUsers", x => x.UserId);
                });

            migrationBuilder.CreateTable(
                name: "Sequences",
                columns: table => new
                {
                    Type = table.Column<string>(type: "text", nullable: false),
                    MonthYear = table.Column<string>(type: "text", nullable: false),
                    CurrentId = table.Column<int>(type: "integer", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Sequences", x => new { x.Type, x.MonthYear });
                });

            migrationBuilder.CreateTable(
                name: "settlement_transactions",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    payment_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    gl_posted = table.Column<bool>(type: "boolean", nullable: false),
                    amount = table.Column<decimal>(type: "numeric(18,2)", nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    customer_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    customer_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    account_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    branch_code = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    gl_account = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    description = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    settled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reconciled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_error = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_transactions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "StagedTransactions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    VaultId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Type = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    Currency = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    State = table.Column<int>(type: "integer", nullable: false),
                    PreparedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    PreparedBy = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    ApprovalsJson = table.Column<string>(type: "text", nullable: true),
                    MetadataJson = table.Column<string>(type: "text", nullable: true),
                    RowVersion = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_StagedTransactions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryPidCodes",
                columns: table => new
                {
                    Id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    PidCode = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CodeType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Institution = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TreasuryOperation = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AmountLimit = table.Column<double>(type: "double precision", nullable: false),
                    Currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastModified = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    AuditTrail = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryPidCodes", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryRecipients",
                columns: table => new
                {
                    RecipientId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    RecipientCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    RecipientType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    ExternalReference = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Provider = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    AccountIdentifier = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    Notes = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    KycStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryRecipients", x => x.RecipientId);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryReservations",
                columns: table => new
                {
                    ReservationId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    VaultId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(18,2)", nullable: false),
                    Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Purpose = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReservedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InitiatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryReservations", x => x.ReservationId);
                });

            migrationBuilder.CreateTable(
                name: "TreasuryTransfers",
                columns: table => new
                {
                    TransferId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    FromVaultId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ToRecipientCode = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ReservationId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Amount = table.Column<decimal>(type: "numeric(18,2)", nullable: false),
                    Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    TransferType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Provider = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Method = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    DestinationDetails = table.Column<string>(type: "text", nullable: true),
                    Metadata = table.Column<string>(type: "text", nullable: true),
                    ProviderReference = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    WebhookUrl = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InitiatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryTransfers", x => x.TransferId);
                });

            migrationBuilder.CreateTable(
                name: "ULLComplianceBroadcasts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    BroadcastId = table.Column<Guid>(type: "uuid", nullable: false),
                    Timestamp = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    EntityId = table.Column<string>(type: "text", nullable: true),
                    EntityName = table.Column<string>(type: "text", nullable: true),
                    CISCorporationName = table.Column<string>(type: "text", nullable: true),
                    CISRegistrationNumber = table.Column<string>(type: "text", nullable: true),
                    CISDateOfIncorporation = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CISJurisdiction = table.Column<string>(type: "text", nullable: true),
                    CISRegisteredAddress = table.Column<string>(type: "text", nullable: true),
                    CISBoardMemberCount = table.Column<int>(type: "integer", nullable: false),
                    CISNonExecutiveDirectorCount = table.Column<int>(type: "integer", nullable: false),
                    CISCertificationStatus = table.Column<string>(type: "text", nullable: true),
                    CISCertificationDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CISCertifyingOfficer = table.Column<string>(type: "text", nullable: true),
                    BiometricsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    BiometricVerificationStatus = table.Column<string>(type: "text", nullable: true),
                    BiometricLastVerificationDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    BiometricAverageVerificationScore = table.Column<double>(type: "double precision", nullable: false),
                    BiometricRecordCount = table.Column<int>(type: "integer", nullable: false),
                    KYCStatus = table.Column<string>(type: "text", nullable: true),
                    AMLStatus = table.Column<string>(type: "text", nullable: true),
                    RiskLevel = table.Column<string>(type: "text", nullable: true),
                    LastKYCVerification = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastAMLScreening = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SARBCompliant = table.Column<bool>(type: "boolean", nullable: false),
                    FICRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    FATFCompliant = table.Column<bool>(type: "boolean", nullable: false),
                    ComplianceScore = table.Column<double>(type: "double precision", nullable: false),
                    ComplianceFlags = table.Column<string>(type: "text", nullable: true),
                    OFACScreeningStatus = table.Column<string>(type: "text", nullable: true),
                    OFACCleared = table.Column<bool>(type: "boolean", nullable: false),
                    OFACLastScreeningDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    OFACSDNListMatch = table.Column<bool>(type: "boolean", nullable: false),
                    OFACConsolidatedListMatch = table.Column<bool>(type: "boolean", nullable: false),
                    OFACSanctionsMatch = table.Column<bool>(type: "boolean", nullable: false),
                    OFACRiskRating = table.Column<string>(type: "text", nullable: true),
                    OFACScreeningResults = table.Column<string>(type: "text", nullable: true),
                    SovereigntyStatus = table.Column<string>(type: "text", nullable: true),
                    SovereigntyIsCompliant = table.Column<bool>(type: "boolean", nullable: false),
                    SovereigntyComplianceScore = table.Column<double>(type: "double precision", nullable: false),
                    SovereigntyLastValidationDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SovereigntyRecognizedJurisdictions = table.Column<string>(type: "text", nullable: true),
                    SovereigntyRegulatoryAuthorities = table.Column<string>(type: "text", nullable: true),
                    SovereigntyCrossBorderPermissions = table.Column<string>(type: "text", nullable: true),
                    SovereigntyInternationalTreaties = table.Column<string>(type: "text", nullable: true),
                    SovereigntyEntityClassification = table.Column<string>(type: "text", nullable: true),
                    SovereigntyMultiJurisdictionalCompliance = table.Column<bool>(type: "boolean", nullable: false),
                    SovereigntyJurisdictionScores = table.Column<string>(type: "text", nullable: true),
                    ReservesAttestationStatus = table.Column<string>(type: "text", nullable: true),
                    ReservesIsAttested = table.Column<bool>(type: "boolean", nullable: false),
                    ReservesLastAuditDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReservesAuditorName = table.Column<string>(type: "text", nullable: true),
                    ReservesAuditorFirm = table.Column<string>(type: "text", nullable: true),
                    ReservesAssetsList = table.Column<string>(type: "text", nullable: true),
                    ReservesTotalReservesUSD = table.Column<decimal>(type: "numeric", nullable: false),
                    ReservesReserveCoverageRatio = table.Column<double>(type: "double precision", nullable: false),
                    ReservesCollateralizationLevel = table.Column<double>(type: "double precision", nullable: false),
                    ReservesProofType = table.Column<string>(type: "text", nullable: true),
                    ReservesBlockchainProofHash = table.Column<string>(type: "text", nullable: true),
                    ReservesNextAuditDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    BroadcastStatus = table.Column<string>(type: "text", nullable: true),
                    Recipients = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ULLComplianceBroadcasts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ULLSnapshots",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    Timestamp = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    UllValue = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    Aggregated = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ULLSnapshots", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "UserMigrationHistory",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    MigrationId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    SandboxUserId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    ProductionUserId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Stage = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    KycAmlPassed = table.Column<bool>(type: "boolean", nullable: false),
                    OfacScreeningPassed = table.Column<bool>(type: "boolean", nullable: false),
                    RetryCount = table.Column<int>(type: "integer", nullable: false),
                    ErrorDetails = table.Column<string>(type: "text", nullable: true),
                    ValidationErrors = table.Column<string>(type: "text", nullable: true),
                    AssignedRoles = table.Column<string>(type: "text", nullable: true),
                    InitiatedBy = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    AuditTrail = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_UserMigrationHistory", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "Values",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    Key = table.Column<string>(type: "text", nullable: true),
                    Value = table.Column<string>(type: "text", nullable: true),
                    Owner = table.Column<string>(type: "text", nullable: true),
                    Updated = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Values", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "vault_forced_credits",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    correlation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    uetr = table.Column<string>(type: "character varying(36)", maxLength: 36, nullable: true),
                    amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    beneficiary_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    beneficiary_account_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    beneficiary_iban = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    target_bank_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    target_bank_swift = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    target_bank_branch = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    settlement_reference = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    usi_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    classification = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    sovereign_lick_signature = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    standard_lick_signature = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    universal_lick_signature = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    bank_common_account_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    bank_suspense_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    customer_ledger_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    visibility_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    is_spendable = table.Column<bool>(type: "boolean", nullable: false),
                    last_error = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    initiator_kore_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    priority = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    settled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    posted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    visible_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_forced_credits", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "Vaults",
                columns: table => new
                {
                    Id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    OwnerId = table.Column<string>(type: "text", nullable: true),
                    Balance = table.Column<double>(type: "double precision", nullable: false),
                    EncryptedOwnerId = table.Column<string>(type: "text", nullable: true),
                    VaultType = table.Column<int>(type: "integer", nullable: false),
                    OrganizationType = table.Column<int>(type: "integer", nullable: false),
                    IsPayLockXVault = table.Column<bool>(type: "boolean", nullable: false),
                    MultiSigThreshold = table.Column<int>(type: "integer", nullable: false),
                    AuthorizedSigners = table.Column<string[]>(type: "text[]", nullable: true),
                    WeeklyLimit = table.Column<double>(type: "double precision", nullable: false),
                    DailyLimit = table.Column<double>(type: "double precision", nullable: false),
                    PerTxLimit = table.Column<double>(type: "double precision", nullable: false),
                    CallableInsuranceBondId = table.Column<string>(type: "text", nullable: true),
                    Jurisdiction = table.Column<int>(type: "integer", nullable: true),
                    RegulatoryComplianceLevel = table.Column<string>(type: "text", nullable: true),
                    EnableInfinityFeatures = table.Column<bool>(type: "boolean", nullable: false),
                    EnableDrawdownManagement = table.Column<bool>(type: "boolean", nullable: false),
                    EnableImmediateSettlement = table.Column<bool>(type: "boolean", nullable: false),
                    Custodian = table.Column<string>(type: "text", nullable: true),
                    IntegrationTags = table.Column<string[]>(type: "text[]", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastModified = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditTrail = table.Column<string>(type: "text", nullable: true),
                    IsLocked = table.Column<bool>(type: "boolean", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    VaultName = table.Column<string>(type: "text", nullable: true),
                    PairedWallets = table.Column<string[]>(type: "text[]", nullable: true),
                    IssuedCards = table.Column<string[]>(type: "text[]", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Vaults", x => x.Id);
                    table.CheckConstraint("CK_Vault_Amount_Ceiling", "WeeklyLimit <= 10000000 AND DailyLimit <= 2000000");
                    table.CheckConstraint("CK_Vault_Limits_Positive", "WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0");
                });

            migrationBuilder.CreateTable(
                name: "cis_biometrics",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    registration_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    passport_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    social_security_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    biometric_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    biometric_data = table.Column<byte[]>(type: "bytea", nullable: true),
                    biometric_hash = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    capture_method = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    capture_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    captured_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    verified = table.Column<bool>(type: "boolean", nullable: false),
                    verification_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verified_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    verification_score = table.Column<decimal>(type: "numeric", nullable: true),
                    verification_status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    expiry_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_cis_biometrics", x => x.id);
                    table.ForeignKey(
                        name: "FK_cis_biometrics_cis_records_registration_number",
                        column: x => x.registration_number,
                        principalTable: "cis_records",
                        principalColumn: "registration_number",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "cis_documents",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    registration_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    document_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    document_path = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    document_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    document_category = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    upload_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    uploaded_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    verified = table.Column<bool>(type: "boolean", nullable: false),
                    verification_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    verified_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_cis_documents", x => x.id);
                    table.ForeignKey(
                        name: "FK_cis_documents_cis_records_registration_number",
                        column: x => x.registration_number,
                        principalTable: "cis_records",
                        principalColumn: "registration_number",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "cis_officers",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    registration_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    first_name = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    middle_name = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    last_name = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    title = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    officer_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    gender = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    date_of_birth = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    social_security_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    country_of_citizenship = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    languages = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    passport_number = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    passport_date_of_issue = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    passport_date_of_expiry = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    passport_issuing_authority = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    home_address = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_cis_officers", x => x.id);
                    table.ForeignKey(
                        name: "FK_cis_officers_cis_records_registration_number",
                        column: x => x.registration_number,
                        principalTable: "cis_records",
                        principalColumn: "registration_number",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "BankAccountPairings",
                columns: table => new
                {
                    Id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    VaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    BankName = table.Column<string>(type: "text", nullable: true),
                    SwiftCode = table.Column<string>(type: "text", nullable: true),
                    RoutingNumber = table.Column<string>(type: "text", nullable: true),
                    IBAN = table.Column<string>(type: "text", nullable: true),
                    AccountNumber = table.Column<string>(type: "text", nullable: true),
                    AuthorizedSigners = table.Column<string>(type: "text", nullable: true),
                    Jurisdiction = table.Column<int>(type: "integer", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastModified = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IsGlobalCollateralAccount = table.Column<bool>(type: "boolean", nullable: false),
                    IsNostroAccount = table.Column<bool>(type: "boolean", nullable: false),
                    IsInfinityAccount = table.Column<bool>(type: "boolean", nullable: false),
                    CollateralAccountType = table.Column<string>(type: "text", nullable: true),
                    NostroAccountReference = table.Column<string>(type: "text", nullable: true),
                    EscrowEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    LedgerSyncEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    STPEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    MoneyCreationEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    GoldCertificatesEnabled = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BankAccountPairings", x => x.Id);
                    table.CheckConstraint("CK_Banking_Features_Valid", "EscrowEnabled IN (0,1) AND LedgerSyncEnabled IN (0,1) AND STPEnabled IN (0,1)");
                    table.ForeignKey(
                        name: "FK_BankAccountPairings_Vaults_VaultId",
                        column: x => x.VaultId,
                        principalTable: "Vaults",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "UccFilings",
                columns: table => new
                {
                    Id = table.Column<string>(type: "text", nullable: false),
                    VaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    FilingNumber = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    FilingDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Jurisdiction = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    StateCode = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    DebtorName = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    DebtorAddress = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    SecuredPartyName = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    SecuredPartyAddress = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    AssigneeName = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CollateralDescription = table.Column<string>(type: "text", nullable: false),
                    CollateralValue = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: false),
                    Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    M1Value = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    M0Value = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    M00Value = table.Column<decimal>(type: "numeric(38,2)", precision: 38, scale: 2, nullable: true),
                    PdfDocumentHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PdfDocumentPath = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ExpiryDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VerificationUrl = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    ContactName = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    ContactEmail = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    ContactPhone = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    Purpose = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    FilingType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    VerificationStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    CisNameMatchScore = table.Column<double>(type: "double precision", nullable: true),
                    ComplianceNotes = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_UccFilings", x => x.Id);
                    table.ForeignKey(
                        name: "FK_UccFilings_Vaults_VaultId",
                        column: x => x.VaultId,
                        principalTable: "Vaults",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_bank_code",
                table: "audit_visibility_repairs",
                column: "bank_code");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_created_at",
                table: "audit_visibility_repairs",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_idempotency_key",
                table: "audit_visibility_repairs",
                column: "idempotency_key",
                unique: true,
                filter: "[idempotency_key] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_kore_id",
                table: "audit_visibility_repairs",
                column: "kore_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_operation_type_created_at",
                table: "audit_visibility_repairs",
                columns: new[] { "operation_type", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_repair_job_id",
                table: "audit_visibility_repairs",
                column: "repair_job_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_target_entity_id",
                table: "audit_visibility_repairs",
                column: "target_entity_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_target_entity_type_target_entity_id",
                table: "audit_visibility_repairs",
                columns: new[] { "target_entity_type", "target_entity_id" });

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_uetr",
                table: "audit_visibility_repairs",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_audit_visibility_repairs_vault_id",
                table: "audit_visibility_repairs",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_BankAccountPairings_VaultId",
                table: "BankAccountPairings",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_CardRecords_CardNumberHash",
                table: "CardRecords",
                column: "CardNumberHash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_CardRecords_VaultId",
                table: "CardRecords",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_CardTransactions_card_id",
                table: "CardTransactions",
                column: "card_id");

            migrationBuilder.CreateIndex(
                name: "IX_CardTransactions_created_at",
                table: "CardTransactions",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_CardTransactions_settlement_id",
                table: "CardTransactions",
                column: "settlement_id");

            migrationBuilder.CreateIndex(
                name: "IX_CardTransactions_transaction_status",
                table: "CardTransactions",
                column: "transaction_status");

            migrationBuilder.CreateIndex(
                name: "IX_CardTransactions_vault_id",
                table: "CardTransactions",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_CardVaultPairings_card_id",
                table: "CardVaultPairings",
                column: "card_id");

            migrationBuilder.CreateIndex(
                name: "IX_CardVaultPairings_card_id_vault_id",
                table: "CardVaultPairings",
                columns: new[] { "card_id", "vault_id" });

            migrationBuilder.CreateIndex(
                name: "IX_CardVaultPairings_vault_id",
                table: "CardVaultPairings",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_cis_biometrics_registration_number",
                table: "cis_biometrics",
                column: "registration_number");

            migrationBuilder.CreateIndex(
                name: "IX_cis_documents_registration_number",
                table: "cis_documents",
                column: "registration_number");

            migrationBuilder.CreateIndex(
                name: "IX_cis_officers_registration_number",
                table: "cis_officers",
                column: "registration_number");

            migrationBuilder.CreateIndex(
                name: "IX_MigrationNotifications_MigrationId",
                table: "MigrationNotifications",
                column: "MigrationId");

            migrationBuilder.CreateIndex(
                name: "IX_MigrationNotifications_Status_CreatedAt",
                table: "MigrationNotifications",
                columns: new[] { "Status", "CreatedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_nostro_accounts_swift_code",
                table: "nostro_accounts",
                column: "swift_code");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_accounts_vault_id",
                table: "nostro_accounts",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_accounts_vault_id_currency",
                table: "nostro_accounts",
                columns: new[] { "vault_id", "currency" });

            migrationBuilder.CreateIndex(
                name: "IX_nostro_payment_authorizations_nostro_account_id",
                table: "nostro_payment_authorizations",
                column: "nostro_account_id");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_payment_authorizations_vault_id",
                table: "nostro_payment_authorizations",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_payment_authorizations_vault_id_is_active",
                table: "nostro_payment_authorizations",
                columns: new[] { "vault_id", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_nostro_transactions_payment_id",
                table: "nostro_transactions",
                column: "payment_id");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_transactions_source_vault_id",
                table: "nostro_transactions",
                column: "source_vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_transactions_status",
                table: "nostro_transactions",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_transactions_target_nostro_account_id",
                table: "nostro_transactions",
                column: "target_nostro_account_id");

            migrationBuilder.CreateIndex(
                name: "IX_nostro_transactions_uetr",
                table: "nostro_transactions",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_ProductionUsers_AssociatedVaultId",
                table: "ProductionUsers",
                column: "AssociatedVaultId");

            migrationBuilder.CreateIndex(
                name: "IX_ProductionUsers_SandboxUserId",
                table: "ProductionUsers",
                column: "SandboxUserId");

            migrationBuilder.CreateIndex(
                name: "IX_ProductionUsers_Username",
                table: "ProductionUsers",
                column: "Username",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_UccFilings_FilingNumber",
                table: "UccFilings",
                column: "FilingNumber");

            migrationBuilder.CreateIndex(
                name: "IX_UccFilings_Status",
                table: "UccFilings",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_UccFilings_VaultId",
                table: "UccFilings",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_UccFilings_VaultId_Status",
                table: "UccFilings",
                columns: new[] { "VaultId", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_UccFilings_VerificationStatus",
                table: "UccFilings",
                column: "VerificationStatus");

            migrationBuilder.CreateIndex(
                name: "IX_ULLComplianceBroadcasts_AMLStatus",
                table: "ULLComplianceBroadcasts",
                column: "AMLStatus");

            migrationBuilder.CreateIndex(
                name: "IX_ULLComplianceBroadcasts_BroadcastId",
                table: "ULLComplianceBroadcasts",
                column: "BroadcastId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ULLComplianceBroadcasts_EntityId",
                table: "ULLComplianceBroadcasts",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_ULLComplianceBroadcasts_EntityId_Timestamp",
                table: "ULLComplianceBroadcasts",
                columns: new[] { "EntityId", "Timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_ULLComplianceBroadcasts_KYCStatus",
                table: "ULLComplianceBroadcasts",
                column: "KYCStatus");

            migrationBuilder.CreateIndex(
                name: "IX_ULLComplianceBroadcasts_OFACScreeningStatus",
                table: "ULLComplianceBroadcasts",
                column: "OFACScreeningStatus");

            migrationBuilder.CreateIndex(
                name: "IX_ULLComplianceBroadcasts_Timestamp",
                table: "ULLComplianceBroadcasts",
                column: "Timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_UserMigrationHistory_MigrationId",
                table: "UserMigrationHistory",
                column: "MigrationId");

            migrationBuilder.CreateIndex(
                name: "IX_UserMigrationHistory_SandboxUserId_ProductionUserId",
                table: "UserMigrationHistory",
                columns: new[] { "SandboxUserId", "ProductionUserId" });

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_classification",
                table: "vault_forced_credits",
                column: "classification");

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_correlation_id",
                table: "vault_forced_credits",
                column: "correlation_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_created_at",
                table: "vault_forced_credits",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_created_at_status",
                table: "vault_forced_credits",
                columns: new[] { "created_at", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_currency",
                table: "vault_forced_credits",
                column: "currency");

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_status",
                table: "vault_forced_credits",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_target_bank_name",
                table: "vault_forced_credits",
                column: "target_bank_name");

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_uetr",
                table: "vault_forced_credits",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_vault_id",
                table: "vault_forced_credits",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_vault_forced_credits_vault_id_status",
                table: "vault_forced_credits",
                columns: new[] { "vault_id", "status" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "audit_visibility_repairs");

            migrationBuilder.DropTable(
                name: "BankAccountPairings");

            migrationBuilder.DropTable(
                name: "CardRecords");

            migrationBuilder.DropTable(
                name: "CardTransactions");

            migrationBuilder.DropTable(
                name: "CardVaultPairings");

            migrationBuilder.DropTable(
                name: "cis_biometrics");

            migrationBuilder.DropTable(
                name: "cis_documents");

            migrationBuilder.DropTable(
                name: "cis_officers");

            migrationBuilder.DropTable(
                name: "credit_line_transactions");

            migrationBuilder.DropTable(
                name: "credit_lines");

            migrationBuilder.DropTable(
                name: "Identities");

            migrationBuilder.DropTable(
                name: "KoreCurrencies");

            migrationBuilder.DropTable(
                name: "KoreGuidRegistry");

            migrationBuilder.DropTable(
                name: "KoreIdTypes");

            migrationBuilder.DropTable(
                name: "KoreNetworkCurrents");

            migrationBuilder.DropTable(
                name: "KoreNetworks");

            migrationBuilder.DropTable(
                name: "KoreSequences");

            migrationBuilder.DropTable(
                name: "KoreTreasuries");

            migrationBuilder.DropTable(
                name: "MigrationNotifications");

            migrationBuilder.DropTable(
                name: "nostro_accounts");

            migrationBuilder.DropTable(
                name: "nostro_payment_authorizations");

            migrationBuilder.DropTable(
                name: "nostro_transactions");

            migrationBuilder.DropTable(
                name: "ProductionUsers");

            migrationBuilder.DropTable(
                name: "Sequences");

            migrationBuilder.DropTable(
                name: "settlement_transactions");

            migrationBuilder.DropTable(
                name: "StagedTransactions");

            migrationBuilder.DropTable(
                name: "TreasuryPidCodes");

            migrationBuilder.DropTable(
                name: "TreasuryRecipients");

            migrationBuilder.DropTable(
                name: "TreasuryReservations");

            migrationBuilder.DropTable(
                name: "TreasuryTransfers");

            migrationBuilder.DropTable(
                name: "UccFilings");

            migrationBuilder.DropTable(
                name: "ULLComplianceBroadcasts");

            migrationBuilder.DropTable(
                name: "ULLSnapshots");

            migrationBuilder.DropTable(
                name: "UserMigrationHistory");

            migrationBuilder.DropTable(
                name: "Values");

            migrationBuilder.DropTable(
                name: "vault_forced_credits");

            migrationBuilder.DropTable(
                name: "cis_records");

            migrationBuilder.DropTable(
                name: "Vaults");
        }
    }
}
