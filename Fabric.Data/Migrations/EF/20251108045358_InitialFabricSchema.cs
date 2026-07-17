using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class InitialFabricSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "card_transactions",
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
                    table.PrimaryKey("PK_card_transactions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "card_vault_pairings",
                columns: table => new
                {
                    id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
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
                    table.PrimaryKey("PK_card_vault_pairings", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "cards",
                columns: table => new
                {
                    id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    card_number_hash = table.Column<string>(type: "text", nullable: false),
                    card_last_4 = table.Column<string>(type: "text", nullable: false),
                    card_network = table.Column<string>(type: "text", nullable: false),
                    vault_id = table.Column<string>(type: "text", nullable: true),
                    is_primary_funding = table.Column<bool>(type: "boolean", nullable: false),
                    balance = table.Column<double>(type: "double precision", nullable: false),
                    currency = table.Column<string>(type: "text", nullable: true),
                    available_balance = table.Column<double>(type: "double precision", nullable: false),
                    pending_balance = table.Column<double>(type: "double precision", nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_locked = table.Column<bool>(type: "boolean", nullable: false),
                    lock_reason = table.Column<string>(type: "text", nullable: true),
                    auto_topup_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    auto_topup_threshold = table.Column<double>(type: "double precision", nullable: false),
                    auto_topup_amount = table.Column<double>(type: "double precision", nullable: false),
                    daily_limit = table.Column<double>(type: "double precision", nullable: true),
                    weekly_limit = table.Column<double>(type: "double precision", nullable: true),
                    monthly_limit = table.Column<double>(type: "double precision", nullable: true),
                    per_transaction_limit = table.Column<double>(type: "double precision", nullable: true),
                    atm_daily_limit = table.Column<double>(type: "double precision", nullable: true),
                    three_d_secure_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    contactless_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    online_transactions_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    international_transactions_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    atm_withdrawals_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    ledger_sync_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    balance_sync_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    issuer_registration_id = table.Column<string>(type: "text", nullable: true),
                    issuer_registration_status = table.Column<string>(type: "text", nullable: true),
                    issuer_registration_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    last_modified = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    last_transaction_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_trail = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_cards", x => x.id);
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
                name: "Vaults",
                columns: table => new
                {
                    Id = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: false),
                    Balance = table.Column<double>(type: "double precision", nullable: false),
                    EncryptedOwnerId = table.Column<string>(type: "text", nullable: true),
                    VaultType = table.Column<int>(type: "integer", nullable: false),
                    IsPayLockXVault = table.Column<bool>(type: "boolean", nullable: false),
                    MultiSigThreshold = table.Column<int>(type: "integer", nullable: false),
                    AuthorizedSigners = table.Column<string>(type: "text", nullable: true),
                    WeeklyLimit = table.Column<double>(type: "double precision", nullable: false),
                    DailyLimit = table.Column<double>(type: "double precision", nullable: false),
                    PerTxLimit = table.Column<double>(type: "double precision", nullable: false),
                    CallableInsuranceBondId = table.Column<string>(type: "text", nullable: true),
                    Jurisdiction = table.Column<int>(type: "integer", nullable: true),
                    RegulatoryComplianceLevel = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastModified = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditTrail = table.Column<string>(type: "text", nullable: true),
                    IsLocked = table.Column<bool>(type: "boolean", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: true),
                    VaultName = table.Column<string>(type: "text", nullable: true),
                    PairedWallets = table.Column<string>(type: "text", nullable: true),
                    IssuedCards = table.Column<string>(type: "text", nullable: true)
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

            migrationBuilder.CreateIndex(
                name: "IX_BankAccountPairings_VaultId",
                table: "BankAccountPairings",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_card_transactions_card_id",
                table: "card_transactions",
                column: "card_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_transactions_created_at",
                table: "card_transactions",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_card_transactions_settlement_id",
                table: "card_transactions",
                column: "settlement_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_transactions_transaction_status",
                table: "card_transactions",
                column: "transaction_status");

            migrationBuilder.CreateIndex(
                name: "IX_card_transactions_vault_id",
                table: "card_transactions",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_vault_pairings_card_id",
                table: "card_vault_pairings",
                column: "card_id");

            migrationBuilder.CreateIndex(
                name: "IX_card_vault_pairings_card_id_vault_id",
                table: "card_vault_pairings",
                columns: new[] { "card_id", "vault_id" });

            migrationBuilder.CreateIndex(
                name: "IX_card_vault_pairings_vault_id",
                table: "card_vault_pairings",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_cards_card_last_4",
                table: "cards",
                column: "card_last_4");

            migrationBuilder.CreateIndex(
                name: "IX_cards_card_number_hash",
                table: "cards",
                column: "card_number_hash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_cards_vault_id",
                table: "cards",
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
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "BankAccountPairings");

            migrationBuilder.DropTable(
                name: "card_transactions");

            migrationBuilder.DropTable(
                name: "card_vault_pairings");

            migrationBuilder.DropTable(
                name: "cards");

            migrationBuilder.DropTable(
                name: "cis_biometrics");

            migrationBuilder.DropTable(
                name: "cis_documents");

            migrationBuilder.DropTable(
                name: "cis_officers");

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
                name: "ULLComplianceBroadcasts");

            migrationBuilder.DropTable(
                name: "ULLSnapshots");

            migrationBuilder.DropTable(
                name: "UserMigrationHistory");

            migrationBuilder.DropTable(
                name: "Values");

            migrationBuilder.DropTable(
                name: "Vaults");

            migrationBuilder.DropTable(
                name: "cis_records");
        }
    }
}
