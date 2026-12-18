using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Common.Fabric.Genesis.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class GenesisActivationBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "posting_core");

            migrationBuilder.CreateTable(
                name: "activation_records",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ActivationId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    CurrentState = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    PreviousState = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ActivatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    LastTransitionAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    TransitionedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    TransitionReason = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    LickTimestamp = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    Metadata = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_activation_records", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "bank_vault_mirrors",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    MirrorId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BankAccountId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BankCode = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    BankName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    VaultBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    BankBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Drift = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    SyncStatus = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    VaultBalanceAsOf = table.Column<DateTime>(type: "datetime2", nullable: false),
                    BankBalanceAsOf = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastSyncAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    NextScheduledSyncUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ConsecutiveDriftCount = table.Column<int>(type: "int", nullable: false),
                    LastDriftAlertId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    Metadata = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_vault_mirrors", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "drift_detections",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    DriftId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    MirrorId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BankAccountId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    BankBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    DriftAmount = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    DriftPercentage = table.Column<decimal>(type: "decimal(10,4)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    Type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    Severity = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    DetectedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ResolvedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ResolvedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    ResolutionNotes = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    EscalationLevel = table.Column<int>(type: "int", nullable: false),
                    SentinelAlertId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    Evidence = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_drift_detections", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "evidence_bundles",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    BundleId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    GenesisHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    CaseReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    Subject = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    Description = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    BundleCreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    EvidenceFromUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    EvidenceToUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    TimestampAuthority = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    TimestampSignature = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    BundleHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    MerkleRoot = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    IncludedEntryHashes = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Timeline = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    HashProof = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    LickTimestamp = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    Signatories = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ForensicsReportPdf = table.Column<byte[]>(type: "varbinary(max)", nullable: true),
                    EventTimelineJson = table.Column<byte[]>(type: "varbinary(max)", nullable: true),
                    HashProofTxt = table.Column<byte[]>(type: "varbinary(max)", nullable: true),
                    GeneratedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Purpose = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    RegulatorReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    CourtReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_evidence_bundles", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "forensic_ledger",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    EntryId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BankAccountId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    EventType = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EventDescription = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    ArrivalTimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    PostingTimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    VisibilityTimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SpendableTimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    PostingDelaySeconds = table.Column<long>(type: "bigint", nullable: true),
                    SourceSystem = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    TargetSystem = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    IsInternalMovement = table.Column<bool>(type: "bit", nullable: false),
                    MovementPath = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: true),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", nullable: true),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: true),
                    UETR = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    ExternalReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    EntryHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    PreviousEntryHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    LickTimestamp = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    RecordedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    RecordedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Evidence = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_forensic_ledger", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "genesis_anchors",
                schema: "posting_core",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    epoch_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    genesis_hash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    merkle_root = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    ruleset_checksum = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    state = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    created_at_utc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    anchored_at_utc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    created_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    anchor_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    kore_id_count = table.Column<int>(type: "int", nullable: false),
                    vault_count = table.Column<int>(type: "int", nullable: false),
                    total_opening_balance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    opening_balance_currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    previous_epoch_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    previous_genesis_hash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    lick_signature = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    lick_timestamp = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_genesis_anchors", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "genesis_audit_logs",
                schema: "posting_core",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    audit_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    epoch_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    operation_type = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    operator_id = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    timestamp_utc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    entry_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    hash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    previous_audit_hash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_genesis_audit_logs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_mappings",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    MappingId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    InternalId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    InternalName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    ExternalId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    ExternalName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    BankCode = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    BankName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    AccountType = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastVerifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    VerificationStatus = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    Metadata = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_mappings", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "liquidity_states",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    StateId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BankAccountId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Flags = table.Column<int>(type: "int", nullable: false),
                    TotalBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    VisibleBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    PostedBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    SpendableBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    RestrictedBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    HeldBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    StateAsOfUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastUpdatedUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastUpdatedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    StateHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    PreviousStateHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_liquidity_states", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "posting_instructions",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    InstructionId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    GenesisHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    SequenceNumber = table.Column<int>(type: "int", nullable: false),
                    SourceAccount = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    SourceAccountName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    TargetAccount = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    TargetAccountName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    ValueDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    Narrative = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    InternalReference = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    ExternalReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    Status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ExecutedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ExecutedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    BankReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    RequiredApprovals = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Approvals = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_posting_instructions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_active_triggers",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    TriggerId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BankAccountId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    TriggerType = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Description = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", nullable: true),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: true),
                    DurationSeconds = table.Column<long>(type: "bigint", nullable: true),
                    TriggeredAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AcknowledgedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    AcknowledgedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    ResolvedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ResolvedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    Resolution = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    EscalationLevel = table.Column<int>(type: "int", nullable: false),
                    EscalationChain = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    Evidence = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_active_triggers", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_forensic_triggers",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    TriggerId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BankAccountId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    TriggerType = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Description = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    Severity = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    AnomalyType = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    AnomalyDescription = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    AnomalyValue = table.Column<decimal>(type: "decimal(28,8)", nullable: true),
                    ExpectedValue = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    ActualValue = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    AutoCaptureEnabled = table.Column<bool>(type: "bit", nullable: false),
                    TriggeredAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CaptureStartedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CaptureCompletedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    EvidenceBundleId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    Status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    AcknowledgedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    AcknowledgedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    ResolvedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ResolvedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    Resolution = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    EscalationLevel = table.Column<int>(type: "int", nullable: false),
                    EscalationChain = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    RequiresHumanAck = table.Column<bool>(type: "bit", nullable: false),
                    Evidence = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_forensic_triggers", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_observer_alerts",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    AlertId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Mode = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    AlertType = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Description = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    DriftAmount = table.Column<decimal>(type: "decimal(28,8)", nullable: true),
                    PostingDelaySeconds = table.Column<long>(type: "bigint", nullable: true),
                    DetectedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ResolvedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ResolvedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    Resolution = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    EscalationLevel = table.Column<int>(type: "int", nullable: false),
                    Evidence = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_observer_alerts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "vault_balance_snapshots",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    LedgerBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    AvailableBalance = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    PendingDebits = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    PendingCredits = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    HeldAmount = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    SnapshotAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastPostingId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    BalanceHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_balance_snapshots", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "vault_postings",
                schema: "posting_core",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    PostingId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    EpochId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    Type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    BalanceBefore = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    BalanceAfter = table.Column<decimal>(type: "decimal(28,8)", nullable: false),
                    Admissibility = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    PostedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    PostedBy = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Narrative = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    CounterpartyVaultId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    ExternalReference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    Hash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    PreviousPostingHash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vault_postings", x => x.Id);
                });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "activation_records",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "bank_vault_mirrors",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "drift_detections",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "evidence_bundles",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "forensic_ledger",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "genesis_anchors",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "genesis_audit_logs",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "ledger_mappings",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "liquidity_states",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "posting_instructions",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "sentinel_active_triggers",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "sentinel_forensic_triggers",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "sentinel_observer_alerts",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "vault_balance_snapshots",
                schema: "posting_core");

            migrationBuilder.DropTable(
                name: "vault_postings",
                schema: "posting_core");
        }
    }
}
