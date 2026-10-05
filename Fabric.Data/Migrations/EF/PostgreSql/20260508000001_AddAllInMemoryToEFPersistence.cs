using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class AddAllInMemoryToEFPersistence : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // ─────────────────────────────────────────────────────────────────
            // S.A.T.O.S.H.I. Settlement Engine (Version 7.7.7)
            // ─────────────────────────────────────────────────────────────────

            migrationBuilder.CreateTable(
                name: "SatoshiSettlementTransactions",
                columns: table => new
                {
                    TransactionId         = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    IdempotencyKey        = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    CorrelationId         = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Uetr                  = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Amount                = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    Currency              = table.Column<string>(type: "character varying(10)",  maxLength: 10,  nullable: false),
                    ValueDate             = table.Column<DateOnly>(type: "date", nullable: false),
                    InstructingKoreId     = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    DebtorKoreId          = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CreditorKoreId        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    IntermediaryKoreIdsJson = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false, defaultValue: ""),
                    TransactionType       = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CurrentState          = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    KoreChainSealTxId     = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    LedgerEntryRef        = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    SwiftMxRef            = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    CreatedAtUtc          = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    FinalizedAtUtc        = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    UpdatedAtUtc          = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SatoshiSettlementTransactions", x => x.TransactionId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_SatoshiSettlementTransactions_IdempotencyKey",
                table: "SatoshiSettlementTransactions",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SatoshiSettlementTransactions_CorrelationId",
                table: "SatoshiSettlementTransactions",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_SatoshiSettlementTransactions_CreatedAtUtc",
                table: "SatoshiSettlementTransactions",
                column: "CreatedAtUtc");

            migrationBuilder.CreateTable(
                name: "SatoshiSettlementEvents",
                columns: table => new
                {
                    EventId             = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    TransactionId       = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CorrelationId       = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    PreviousState       = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    NextState           = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Reason              = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Description         = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    AuthorizedByKoreId  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    EventAtUtc          = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    KoreChainTxId       = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    IsAnchored          = table.Column<bool>(type: "boolean", nullable: false),
                    MetadataJson        = table.Column<string>(type: "text", nullable: false, defaultValue: "{}")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SatoshiSettlementEvents", x => x.EventId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_SatoshiSettlementEvents_TransactionId",
                table: "SatoshiSettlementEvents",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_SatoshiSettlementEvents_EventAtUtc",
                table: "SatoshiSettlementEvents",
                column: "EventAtUtc");

            migrationBuilder.CreateTable(
                name: "SatoshiIdempotencyCache",
                columns: table => new
                {
                    CacheKey     = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    ResultJson   = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SatoshiIdempotencyCache", x => x.CacheKey);
                });

            // ─────────────────────────────────────────────────────────────────
            // KoreNation Genesis Orchestrator (Version 7.7.7)
            // ─────────────────────────────────────────────────────────────────

            migrationBuilder.CreateTable(
                name: "KoreNationGenesisContexts",
                columns: table => new
                {
                    ContextId               = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    NetworkName             = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    CurrentState            = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: "DORMANT"),
                    StateBeforeSuspension   = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    GenesisBlockId          = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    GenesisEpochId          = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    CreatedAtUtc            = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    LaunchAuthorizedAtUtc   = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    SchemaVersion           = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "7.7.7"),
                    UpdatedAtUtc            = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNationGenesisContexts", x => x.ContextId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_KoreNationGenesisContexts_CreatedAtUtc",
                table: "KoreNationGenesisContexts",
                column: "CreatedAtUtc");

            migrationBuilder.CreateTable(
                name: "KoreNationGenesisTransitions",
                columns: table => new
                {
                    TransitionId        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    GenesisBlockId      = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CorrelationId       = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    ContextId           = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    PreviousState       = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    NextState           = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Reason              = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Description         = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: false),
                    AuthorizedByKoreId  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CoSignatoriesJson   = table.Column<string>(type: "text", nullable: false, defaultValue: "[]"),
                    TransitionAtUtc     = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    LickSignature       = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    KoreChainTxId       = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    IsAnchored          = table.Column<bool>(type: "boolean", nullable: false),
                    MetadataJson        = table.Column<string>(type: "text", nullable: false, defaultValue: "{}")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNationGenesisTransitions", x => x.TransitionId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_KoreNationGenesisTransitions_ContextId",
                table: "KoreNationGenesisTransitions",
                column: "ContextId");

            migrationBuilder.CreateIndex(
                name: "IX_KoreNationGenesisTransitions_TransitionAtUtc",
                table: "KoreNationGenesisTransitions",
                column: "TransitionAtUtc");

            migrationBuilder.CreateTable(
                name: "KoreNationGenesisParticipants",
                columns: table => new
                {
                    Id                      = table.Column<Guid>(type: "uuid", nullable: false),
                    KoreId                  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    DisplayName             = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    Role                    = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EnrollmentState         = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: "PENDING_REGISTRATION"),
                    CertificateThumbprint   = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    KoreIdVerificationRef   = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    GenesisContextId        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    RegisteredAtUtc         = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    LastModifiedAtUtc       = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    LastStateChangeReason   = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    LastModifiedByKoreId    = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNationGenesisParticipants", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_KoreNationGenesisParticipants_KoreId",
                table: "KoreNationGenesisParticipants",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_KoreNationGenesisParticipants_GenesisContextId",
                table: "KoreNationGenesisParticipants",
                column: "GenesisContextId");

            migrationBuilder.CreateTable(
                name: "KoreNationGenesisIdempotencyCache",
                columns: table => new
                {
                    CacheKey     = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    ResultJson   = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNationGenesisIdempotencyCache", x => x.CacheKey);
                });

            // ─────────────────────────────────────────────────────────────────
            // KoreNet Connectivity Core (Version 7.7.7)
            // ─────────────────────────────────────────────────────────────────

            migrationBuilder.CreateTable(
                name: "KoreNetNodes",
                columns: table => new
                {
                    NodeId                  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    KoreId                  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    DisplayName             = table.Column<string>(type: "character varying(300)", maxLength: 300, nullable: false),
                    NodeType                = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    GenesisContextId        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    State                   = table.Column<string>(type: "character varying(50)",  maxLength: 50,  nullable: false),
                    CertificateThumbprint   = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    Endpoint                = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    RegisteredAtUtc         = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    CertifiedAtUtc          = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    ActiveSinceUtc          = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    CreatedAtUtc            = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetNodes", x => x.NodeId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_KoreNetNodes_KoreId",
                table: "KoreNetNodes",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_KoreNetNodes_GenesisContextId",
                table: "KoreNetNodes",
                column: "GenesisContextId");

            migrationBuilder.CreateTable(
                name: "KoreNetSessions",
                columns: table => new
                {
                    SessionId           = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    InitiatorNodeId     = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    ResponderNodeId     = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CorrelationId       = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    State               = table.Column<string>(type: "character varying(50)",  maxLength: 50,  nullable: false),
                    CreatedAtUtc        = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    ActiveSinceUtc      = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    TerminatedAtUtc     = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    TerminationReason   = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetSessions", x => x.SessionId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_KoreNetSessions_InitiatorNodeId",
                table: "KoreNetSessions",
                column: "InitiatorNodeId");

            migrationBuilder.CreateIndex(
                name: "IX_KoreNetSessions_CorrelationId",
                table: "KoreNetSessions",
                column: "CorrelationId");

            migrationBuilder.CreateTable(
                name: "KoreNetCorridors",
                columns: table => new
                {
                    CorridorId          = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    OriginNodeId        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    DestinationNodeId   = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CorridorType        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    GenesisContextId    = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    AuthorizedByKoreId  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    State               = table.Column<string>(type: "character varying(50)",  maxLength: 50,  nullable: false),
                    CreatedAtUtc        = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    ActiveSinceUtc      = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetCorridors", x => x.CorridorId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_KoreNetCorridors_GenesisContextId",
                table: "KoreNetCorridors",
                column: "GenesisContextId");

            migrationBuilder.CreateTable(
                name: "KoreNetConnectivityIdempotencyCache",
                columns: table => new
                {
                    Id           = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    ServiceName  = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CacheKey     = table.Column<string>(type: "character varying(300)", maxLength: 300, nullable: false),
                    CachedValue  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CreatedAtUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetConnectivityIdempotencyCache", x => x.Id);
                });

            // ─────────────────────────────────────────────────────────────────
            // Unified Audit Trail (Version 7.7.7)
            // ─────────────────────────────────────────────────────────────────

            migrationBuilder.CreateTable(
                name: "UnifiedAuditEntries",
                columns: table => new
                {
                    AuditId               = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BitcoinTxId           = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    Uetr                  = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    Amount                = table.Column<double>(type: "double precision", nullable: false),
                    Currency              = table.Column<string>(type: "character varying(10)",  maxLength: 10,  nullable: false, defaultValue: ""),
                    Timestamp             = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    UnifiedHash           = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousHash          = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ChainHash             = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    BitcoinBlockHash      = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    BitcoinConfirmations  = table.Column<int>(type: "integer", nullable: false),
                    SwiftReference        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    SwiftStatus           = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    SenderAccount         = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    ReceiverAccount       = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    BridgeDirection       = table.Column<string>(type: "character varying(50)",  maxLength: 50,  nullable: false, defaultValue: ""),
                    CreatedAt             = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    MetadataJson          = table.Column<string>(type: "text", nullable: false, defaultValue: "{}")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_UnifiedAuditEntries", x => x.AuditId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_UnifiedAuditEntries_CreatedAt",
                table: "UnifiedAuditEntries",
                column: "CreatedAt");

            // ─────────────────────────────────────────────────────────────────
            // Ledger Service (Version 7.7.7)
            // ─────────────────────────────────────────────────────────────────

            migrationBuilder.CreateTable(
                name: "ShadowLedgerEntries",
                columns: table => new
                {
                    EntryId           = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    KoreId            = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    VaultId           = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EntryType         = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Amount            = table.Column<double>(type: "double precision", nullable: false),
                    Currency          = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    Direction         = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: ""),
                    CreatedAt         = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    PreviousEntryHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    EntryHash         = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    BalanceAfter      = table.Column<double>(type: "double precision", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ShadowLedgerEntries", x => x.EntryId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_ShadowLedgerEntries_KoreId",
                table: "ShadowLedgerEntries",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_ShadowLedgerEntries_VaultId",
                table: "ShadowLedgerEntries",
                column: "VaultId");

            migrationBuilder.CreateIndex(
                name: "IX_ShadowLedgerEntries_CreatedAt",
                table: "ShadowLedgerEntries",
                column: "CreatedAt");

            migrationBuilder.CreateTable(
                name: "LedgerFrozenKoreIds",
                columns: table => new
                {
                    KoreId   = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    FrozenAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    Reason   = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false, defaultValue: "")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LedgerFrozenKoreIds", x => x.KoreId);
                });

            // ─────────────────────────────────────────────────────────────────
            // SettlementTruth services (Version 7.7.7)
            // ─────────────────────────────────────────────────────────────────

            migrationBuilder.CreateTable(
                name: "TreasuryBypassRequests",
                columns: table => new
                {
                    RequestId            = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    KoreId               = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    BankCode             = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    SourceVaultId        = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    DestinationVaultId   = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    Amount               = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    Currency             = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    Reason               = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false, defaultValue: ""),
                    Mode                 = table.Column<int>(type: "integer", nullable: false),
                    RequestedAt          = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    RequestedBy          = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    LickSignature        = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false, defaultValue: "")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryBypassRequests", x => x.RequestId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryBypassRequests_KoreId",
                table: "TreasuryBypassRequests",
                column: "KoreId");

            migrationBuilder.CreateTable(
                name: "TreasuryBypassResults",
                columns: table => new
                {
                    ResultId              = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    RequestId             = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Success               = table.Column<bool>(type: "boolean", nullable: false),
                    ExecutedMode          = table.Column<int>(type: "integer", nullable: false),
                    BridgeTransactionId   = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    AmountCredited        = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    CreditedToVaultId     = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    FormalPostingPending  = table.Column<bool>(type: "boolean", nullable: false),
                    ExecutedAt            = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    ExecutedBy            = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    LickSignature         = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false, defaultValue: ""),
                    ErrorsJson            = table.Column<string>(type: "text", nullable: false, defaultValue: "[]")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreasuryBypassResults", x => x.ResultId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryBypassResults_RequestId",
                table: "TreasuryBypassResults",
                column: "RequestId");

            migrationBuilder.CreateTable(
                name: "PasaRailSyncStates",
                columns: table => new
                {
                    KoreId              = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    SyncId              = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Uetr                = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Rail                = table.Column<int>(type: "integer", nullable: false),
                    Amount              = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    Currency            = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    SourceBank          = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    BeneficiaryBank     = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    BeneficiaryAccount  = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    BeneficiaryName     = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    Status              = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt           = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    CompletedAt         = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    StateJson           = table.Column<string>(type: "text", nullable: false, defaultValue: "{}")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PasaRailSyncStates", x => x.KoreId);
                });

            migrationBuilder.CreateTable(
                name: "PasaRailCrossingStates",
                columns: table => new
                {
                    KoreId              = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CrossingId          = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Uetr                = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Rail                = table.Column<int>(type: "integer", nullable: false),
                    Amount              = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    Currency            = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    SourceBank          = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    SourceAccount       = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    BeneficiaryBank     = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    BeneficiaryAccount  = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    BeneficiaryName     = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    Status              = table.Column<int>(type: "integer", nullable: false),
                    RailReference       = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    CreatedAt           = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    NodeDeskCrossedAt   = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    CompletedAt         = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    StateJson           = table.Column<string>(type: "text", nullable: false, defaultValue: "{}")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PasaRailCrossingStates", x => x.KoreId);
                });

            migrationBuilder.CreateTable(
                name: "PasaBridgeSubmissionStates",
                columns: table => new
                {
                    SubmissionId    = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    KoreId          = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Uetr            = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Rail            = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: ""),
                    Amount          = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    Currency        = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    Status          = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    RailReference   = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    ErrorMessage    = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false, defaultValue: ""),
                    CreatedAt       = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    CompletedAt     = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    DurationMs      = table.Column<long>(type: "bigint", nullable: false),
                    StepsJson       = table.Column<string>(type: "text", nullable: false, defaultValue: "[]")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PasaBridgeSubmissionStates", x => x.SubmissionId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_PasaBridgeSubmissionStates_KoreId",
                table: "PasaBridgeSubmissionStates",
                column: "KoreId");

            migrationBuilder.CreateTable(
                name: "CreditLineGovernanceRules",
                columns: table => new
                {
                    KoreId                      = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    RuleId                      = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    RequiredSettlementStatus    = table.Column<int>(type: "integer", nullable: false),
                    AccelerationWindowHours     = table.Column<int>(type: "integer", nullable: false),
                    Action                      = table.Column<int>(type: "integer", nullable: false),
                    BlockLongTermCredit         = table.Column<bool>(type: "boolean", nullable: false),
                    AllowBridgeCreditOnly       = table.Column<bool>(type: "boolean", nullable: false),
                    BridgeCreditTenor           = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: ""),
                    BridgeCreditFullySecured    = table.Column<bool>(type: "boolean", nullable: false),
                    AutoCancelOnPosting         = table.Column<bool>(type: "boolean", nullable: false),
                    DebtKillStrategy            = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    CreatedAt                   = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    LickSignature               = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false, defaultValue: "")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CreditLineGovernanceRules", x => x.KoreId);
                });

            migrationBuilder.CreateTable(
                name: "BridgeCreditApprovals",
                columns: table => new
                {
                    ApprovalId          = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    KoreId              = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Amount              = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    Currency            = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    TenorHours          = table.Column<int>(type: "integer", nullable: false),
                    Tenor               = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: ""),
                    FullySecured        = table.Column<bool>(type: "boolean", nullable: false),
                    AutoCancelOnPosting = table.Column<bool>(type: "boolean", nullable: false),
                    IsActive            = table.Column<bool>(type: "boolean", nullable: false),
                    ApprovedAt          = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    ExpiresAt           = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    CancelledAt         = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    CancellationReason  = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    LickSignature       = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false, defaultValue: "")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BridgeCreditApprovals", x => x.ApprovalId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_BridgeCreditApprovals_KoreId",
                table: "BridgeCreditApprovals",
                column: "KoreId");

            migrationBuilder.CreateTable(
                name: "SettlementProvenTimes",
                columns: table => new
                {
                    KoreId   = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    ProvenAt = table.Column<DateTime>(type: "timestamp without time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SettlementProvenTimes", x => x.KoreId);
                });

            migrationBuilder.CreateTable(
                name: "AfricanRailCrossingStates",
                columns: table => new
                {
                    KoreId              = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    CrossingId          = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Uetr                = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Rail                = table.Column<int>(type: "integer", nullable: false),
                    Amount              = table.Column<decimal>(type: "numeric(18,4)", nullable: false),
                    Currency            = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    SourceCountry       = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    SourceBank          = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    SourceAccount       = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    BeneficiaryCountry  = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false, defaultValue: ""),
                    BeneficiaryBank     = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false, defaultValue: ""),
                    BeneficiaryAccount  = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    BeneficiaryName     = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    Status              = table.Column<int>(type: "integer", nullable: false),
                    RailReference       = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    CreatedAt           = table.Column<DateTime>(type: "timestamp without time zone", nullable: false),
                    UpdatedAt           = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    NodeDeskCrossedAt   = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    CompletedAt         = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    StateJson           = table.Column<string>(type: "text", nullable: false, defaultValue: "{}")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AfricanRailCrossingStates", x => x.KoreId);
                });

            migrationBuilder.CreateTable(
                name: "GatewayOverrides",
                columns: table => new
                {
                    Rail      = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Url       = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: false),
                    Method    = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    SetAt     = table.Column<DateTime>(type: "timestamp without time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_GatewayOverrides", x => x.Rail);
                });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "SatoshiSettlementTransactions");
            migrationBuilder.DropTable(name: "SatoshiSettlementEvents");
            migrationBuilder.DropTable(name: "SatoshiIdempotencyCache");
            migrationBuilder.DropTable(name: "KoreNationGenesisContexts");
            migrationBuilder.DropTable(name: "KoreNationGenesisTransitions");
            migrationBuilder.DropTable(name: "KoreNationGenesisParticipants");
            migrationBuilder.DropTable(name: "KoreNationGenesisIdempotencyCache");
            migrationBuilder.DropTable(name: "KoreNetNodes");
            migrationBuilder.DropTable(name: "KoreNetSessions");
            migrationBuilder.DropTable(name: "KoreNetCorridors");
            migrationBuilder.DropTable(name: "KoreNetConnectivityIdempotencyCache");
            migrationBuilder.DropTable(name: "UnifiedAuditEntries");
            migrationBuilder.DropTable(name: "ShadowLedgerEntries");
            migrationBuilder.DropTable(name: "LedgerFrozenKoreIds");
            migrationBuilder.DropTable(name: "TreasuryBypassRequests");
            migrationBuilder.DropTable(name: "TreasuryBypassResults");
            migrationBuilder.DropTable(name: "PasaRailSyncStates");
            migrationBuilder.DropTable(name: "PasaRailCrossingStates");
            migrationBuilder.DropTable(name: "PasaBridgeSubmissionStates");
            migrationBuilder.DropTable(name: "CreditLineGovernanceRules");
            migrationBuilder.DropTable(name: "BridgeCreditApprovals");
            migrationBuilder.DropTable(name: "SettlementProvenTimes");
            migrationBuilder.DropTable(name: "AfricanRailCrossingStates");
            migrationBuilder.DropTable(name: "GatewayOverrides");
        }
    }
}
