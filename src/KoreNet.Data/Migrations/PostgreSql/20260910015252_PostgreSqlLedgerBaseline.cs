using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Data.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class PostgreSqlLedgerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "ledger");

            migrationBuilder.CreateTable(
                name: "AccountBalances",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    AccountId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AvailableBalance = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    PendingBalance = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    HoldBalance = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    LedgerBalance = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    CurrencyCode = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    BalanceDate = table.Column<DateOnly>(type: "date", nullable: false),
                    BalanceTimestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    LastEntryId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    LastEntryTimestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    BalanceHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousBalanceHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    SnapshotType = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "REALTIME"),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RowVersion = table.Column<byte[]>(type: "bytea", nullable: true),
                    xmin = table.Column<uint>(type: "xid", rowVersion: true, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AccountBalances", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "GenesisAnchors",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    AnchorId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AnchorType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AnchorHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousAnchorHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    GenesisTimestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    GenesisBlock = table.Column<long>(type: "bigint", nullable: false, defaultValue: 0L),
                    GenesisSequence = table.Column<long>(type: "bigint", nullable: false),
                    SignatureAlgorithm = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: "SHA256"),
                    Signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    SignerIdentity = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    SignerPublicKeyHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PayloadType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    PayloadHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PayloadJson = table.Column<string>(type: "text", nullable: true),
                    VaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    TransactionId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    BlockchainNetwork = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    BlockchainTxHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    BlockchainBlockNumber = table.Column<long>(type: "bigint", nullable: true),
                    BlockchainConfirmations = table.Column<int>(type: "integer", nullable: true, defaultValue: 0),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_GenesisAnchors", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "GlobalBankStructures",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    InstitutionId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    InstitutionName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    SwiftBic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    Country = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: false),
                    Region = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    PrimaryCurrency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EntityCategory = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EntityStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "ACTIVE"),
                    EntityValue = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    DeploymentId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    MergeId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    MetadataJson = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    xmin = table.Column<uint>(type: "xid", rowVersion: true, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_GlobalBankStructures", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "LedgerAccounts",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    AccountId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    AccountType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AccountName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    AccountStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "ACTIVE"),
                    AccountClass = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AccountSubClass = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    CurrencyCode = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    OwnerType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    OwnerId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    OwnerName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    VaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    CreditLimit = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    DebitLimit = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    DailyLimit = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    KycStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "PENDING"),
                    AmlStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "PENDING"),
                    RiskRating = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    MetadataJson = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RowVersion = table.Column<byte[]>(type: "bytea", nullable: true),
                    xmin = table.Column<uint>(type: "xid", rowVersion: true, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LedgerAccounts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "LiquidityStates",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    StateId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    PoolId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    PoolName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    PoolType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    CurrencyCode = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    TotalLiquidity = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    AvailableLiquidity = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    ReservedLiquidity = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    PendingInflow = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    PendingOutflow = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false, defaultValue: 0m),
                    MinimumThreshold = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    MaximumThreshold = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    AlertThreshold = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    LiquidityStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "NORMAL"),
                    StateTimestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    StateDate = table.Column<DateOnly>(type: "date", nullable: false),
                    SourceVaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    SourceAccountId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    StateHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousStateHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    MetadataJson = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RowVersion = table.Column<byte[]>(type: "bytea", nullable: true),
                    xmin = table.Column<uint>(type: "xid", rowVersion: true, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LiquidityStates", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "EvidenceBundles",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    BundleId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BundleType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    BundleStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "PENDING"),
                    BundleName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    BundleDescription = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    StorageLocation = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    StorageType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    StorageContainer = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    StoragePath = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    ContentHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ContentSize = table.Column<long>(type: "bigint", nullable: false),
                    ContentType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    FileCount = table.Column<int>(type: "integer", nullable: false, defaultValue: 1),
                    IsEncrypted = table.Column<bool>(type: "boolean", nullable: false, defaultValue: true),
                    EncryptionKeyId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    EncryptionAlgorithm = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    TransactionId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    VaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    Uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    RetentionPeriodDays = table.Column<int>(type: "integer", nullable: false, defaultValue: 2555),
                    RetentionExpiryDate = table.Column<DateOnly>(type: "date", nullable: true),
                    ComplianceStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "ACTIVE"),
                    GenesisAnchorId = table.Column<Guid>(type: "uuid", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    VerifiedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VerifiedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RowVersion = table.Column<byte[]>(type: "bytea", nullable: true),
                    xmin = table.Column<uint>(type: "xid", rowVersion: true, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EvidenceBundles", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EvidenceBundles_GenesisAnchors_GenesisAnchorId",
                        column: x => x.GenesisAnchorId,
                        principalSchema: "ledger",
                        principalTable: "GenesisAnchors",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "ForensicEvents",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    EventId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EventType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EventCategory = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EventSeverity = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "INFO"),
                    SourceSystem = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    SourceComponent = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    SourceHost = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    SourceIp = table.Column<string>(type: "character varying(45)", maxLength: 45, nullable: true),
                    ActorType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    ActorId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    ActorName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    ActorRole = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    TargetType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    TargetId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    TargetName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    EventTimestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    EventDescription = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false),
                    EventDataJson = table.Column<string>(type: "text", nullable: true),
                    CorrelationId = table.Column<Guid>(type: "uuid", nullable: true),
                    CausationId = table.Column<Guid>(type: "uuid", nullable: true),
                    SessionId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RequestId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    TransactionId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    VaultId = table.Column<string>(type: "character varying(34)", maxLength: 34, nullable: true),
                    Uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    EventHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousEventHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    Signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    GenesisAnchorId = table.Column<Guid>(type: "uuid", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ForensicEvents", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ForensicEvents_GenesisAnchors_GenesisAnchorId",
                        column: x => x.GenesisAnchorId,
                        principalSchema: "ledger",
                        principalTable: "GenesisAnchors",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "LedgerEntries",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    EntryId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    JournalId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EntryType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EntryStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "PENDING"),
                    DebitAccountId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CreditAccountId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: false),
                    CurrencyCode = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    ExchangeRate = table.Column<decimal>(type: "numeric(18,8)", precision: 18, scale: 8, nullable: true),
                    BaseAmount = table.Column<decimal>(type: "numeric(38,8)", precision: 38, scale: 8, nullable: true),
                    BaseCurrencyCode = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: true, defaultValue: "USD"),
                    TransactionId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    TransactionType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    KoreId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Uetr = table.Column<Guid>(type: "uuid", nullable: true),
                    EntryDate = table.Column<DateOnly>(type: "date", nullable: false),
                    ValueDate = table.Column<DateOnly>(type: "date", nullable: false),
                    SettlementDate = table.Column<DateOnly>(type: "date", nullable: true),
                    Narrative = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    Reference = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    ComplianceStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "PENDING"),
                    ComplianceCheckId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousEntryHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    GenesisAnchorId = table.Column<Guid>(type: "uuid", nullable: true),
                    MetadataJson = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    PostedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PostedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    RowVersion = table.Column<byte[]>(type: "bytea", nullable: true),
                    xmin = table.Column<uint>(type: "xid", rowVersion: true, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LedgerEntries", x => x.Id);
                    table.ForeignKey(
                        name: "FK_LedgerEntries_GenesisAnchors_GenesisAnchorId",
                        column: x => x.GenesisAnchorId,
                        principalSchema: "ledger",
                        principalTable: "GenesisAnchors",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_AccountId",
                schema: "ledger",
                table: "AccountBalances",
                column: "AccountId");

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_AccountId_BalanceDate_SnapshotType",
                schema: "ledger",
                table: "AccountBalances",
                columns: new[] { "AccountId", "BalanceDate", "SnapshotType" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_BalanceDate",
                schema: "ledger",
                table: "AccountBalances",
                column: "BalanceDate");

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_BalanceHash",
                schema: "ledger",
                table: "AccountBalances",
                column: "BalanceHash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_CreatedAt",
                schema: "ledger",
                table: "AccountBalances",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_CurrencyCode",
                schema: "ledger",
                table: "AccountBalances",
                column: "CurrencyCode");

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_LastEntryId",
                schema: "ledger",
                table: "AccountBalances",
                column: "LastEntryId");

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_PreviousBalanceHash",
                schema: "ledger",
                table: "AccountBalances",
                column: "PreviousBalanceHash");

            migrationBuilder.CreateIndex(
                name: "IX_AccountBalances_SnapshotType",
                schema: "ledger",
                table: "AccountBalances",
                column: "SnapshotType");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_BundleId",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "BundleId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_BundleStatus",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "BundleStatus");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_BundleType",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "BundleType");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_ComplianceStatus",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "ComplianceStatus");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_ContentHash",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "ContentHash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_CreatedAt",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_GenesisAnchorId",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "GenesisAnchorId");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_KoreId",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_RetentionExpiryDate",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "RetentionExpiryDate");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_StorageType",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "StorageType");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_TransactionId",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_Uetr",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "Uetr");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_VaultId",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_EvidenceBundles_VerifiedAt",
                schema: "ledger",
                table: "EvidenceBundles",
                column: "VerifiedAt");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_ActorId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "ActorId");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_CorrelationId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_CreatedAt",
                schema: "ledger",
                table: "ForensicEvents",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_EventCategory",
                schema: "ledger",
                table: "ForensicEvents",
                column: "EventCategory");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_EventHash",
                schema: "ledger",
                table: "ForensicEvents",
                column: "EventHash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_EventId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "EventId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_EventSeverity",
                schema: "ledger",
                table: "ForensicEvents",
                column: "EventSeverity");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_EventTimestamp",
                schema: "ledger",
                table: "ForensicEvents",
                column: "EventTimestamp");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_EventType",
                schema: "ledger",
                table: "ForensicEvents",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_GenesisAnchorId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "GenesisAnchorId");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_KoreId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_PreviousEventHash",
                schema: "ledger",
                table: "ForensicEvents",
                column: "PreviousEventHash");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_SessionId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "SessionId");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_SourceSystem",
                schema: "ledger",
                table: "ForensicEvents",
                column: "SourceSystem");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_TargetId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "TargetId");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_TransactionId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_Uetr",
                schema: "ledger",
                table: "ForensicEvents",
                column: "Uetr");

            migrationBuilder.CreateIndex(
                name: "IX_ForensicEvents_VaultId",
                schema: "ledger",
                table: "ForensicEvents",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_AnchorHash",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "AnchorHash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_AnchorId",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "AnchorId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_AnchorType",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "AnchorType");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_BlockchainTxHash",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "BlockchainTxHash");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_CreatedAt",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_GenesisSequence",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "GenesisSequence");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_GenesisTimestamp",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "GenesisTimestamp");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_KoreId",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_PreviousAnchorHash",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "PreviousAnchorHash");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_TransactionId",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_GenesisAnchors_VaultId",
                schema: "ledger",
                table: "GenesisAnchors",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_Country",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "Country");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_CreatedAt",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_DeploymentId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "DeploymentId");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityCategory",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityCategory");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityStatus",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityStatus");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityType",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityType");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_InstitutionId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "InstitutionId");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_InstitutionId_EntityCategory",
                schema: "ledger",
                table: "GlobalBankStructures",
                columns: new[] { "InstitutionId", "EntityCategory" });

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_MergeId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "MergeId");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_PrimaryCurrency",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "PrimaryCurrency");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_SwiftBic",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "SwiftBic");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_AccountClass",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "AccountClass");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_AccountId",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "AccountId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_AccountType",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "AccountType");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_AmlStatus",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "AmlStatus");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_CreatedAt",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_CurrencyCode",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "CurrencyCode");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_KoreId",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_KycStatus",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "KycStatus");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_OwnerId",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "OwnerId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerAccounts_VaultId",
                schema: "ledger",
                table: "LedgerAccounts",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_AuditHash",
                schema: "ledger",
                table: "LedgerEntries",
                column: "AuditHash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_ComplianceStatus",
                schema: "ledger",
                table: "LedgerEntries",
                column: "ComplianceStatus");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_CreatedAt",
                schema: "ledger",
                table: "LedgerEntries",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_CreditAccountId",
                schema: "ledger",
                table: "LedgerEntries",
                column: "CreditAccountId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_CurrencyCode",
                schema: "ledger",
                table: "LedgerEntries",
                column: "CurrencyCode");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_DebitAccountId",
                schema: "ledger",
                table: "LedgerEntries",
                column: "DebitAccountId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_EntryDate",
                schema: "ledger",
                table: "LedgerEntries",
                column: "EntryDate");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_EntryId",
                schema: "ledger",
                table: "LedgerEntries",
                column: "EntryId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_EntryStatus",
                schema: "ledger",
                table: "LedgerEntries",
                column: "EntryStatus");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_EntryType",
                schema: "ledger",
                table: "LedgerEntries",
                column: "EntryType");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_GenesisAnchorId",
                schema: "ledger",
                table: "LedgerEntries",
                column: "GenesisAnchorId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_JournalId",
                schema: "ledger",
                table: "LedgerEntries",
                column: "JournalId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_KoreId",
                schema: "ledger",
                table: "LedgerEntries",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_PostedAt",
                schema: "ledger",
                table: "LedgerEntries",
                column: "PostedAt");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_PreviousEntryHash",
                schema: "ledger",
                table: "LedgerEntries",
                column: "PreviousEntryHash");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_SettlementDate",
                schema: "ledger",
                table: "LedgerEntries",
                column: "SettlementDate");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_TransactionId",
                schema: "ledger",
                table: "LedgerEntries",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_Uetr",
                schema: "ledger",
                table: "LedgerEntries",
                column: "Uetr");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_ValueDate",
                schema: "ledger",
                table: "LedgerEntries",
                column: "ValueDate");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_CreatedAt",
                schema: "ledger",
                table: "LiquidityStates",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_CurrencyCode",
                schema: "ledger",
                table: "LiquidityStates",
                column: "CurrencyCode");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_LiquidityStatus",
                schema: "ledger",
                table: "LiquidityStates",
                column: "LiquidityStatus");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_PoolId",
                schema: "ledger",
                table: "LiquidityStates",
                column: "PoolId");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_PoolType",
                schema: "ledger",
                table: "LiquidityStates",
                column: "PoolType");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_PreviousStateHash",
                schema: "ledger",
                table: "LiquidityStates",
                column: "PreviousStateHash");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_SourceAccountId",
                schema: "ledger",
                table: "LiquidityStates",
                column: "SourceAccountId");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_SourceVaultId",
                schema: "ledger",
                table: "LiquidityStates",
                column: "SourceVaultId");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_StateDate",
                schema: "ledger",
                table: "LiquidityStates",
                column: "StateDate");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_StateHash",
                schema: "ledger",
                table: "LiquidityStates",
                column: "StateHash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityStates_StateId",
                schema: "ledger",
                table: "LiquidityStates",
                column: "StateId",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "AccountBalances",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "EvidenceBundles",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "ForensicEvents",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "GlobalBankStructures",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "LedgerAccounts",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "LedgerEntries",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "LiquidityStates",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "GenesisAnchors",
                schema: "ledger");
        }
    }
}
