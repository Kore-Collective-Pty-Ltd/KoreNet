using System;
using System.Collections.Generic;
using KoreNet.Ledger.Core.Enums;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace KoreNet.Ledger.Core.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialLedgerSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "AuditHashChains",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ChainId = table.Column<string>(type: "text", nullable: false),
                    ChainName = table.Column<string>(type: "text", nullable: false),
                    Layer = table.Column<int>(type: "integer", nullable: false),
                    GenesisHash = table.Column<string>(type: "text", nullable: false),
                    HeadHash = table.Column<string>(type: "text", nullable: false),
                    MerkleRoot = table.Column<string>(type: "text", nullable: false),
                    BlockCount = table.Column<long>(type: "bigint", nullable: false),
                    LastBlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsSealed = table.Column<bool>(type: "boolean", nullable: false),
                    SealedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SealedBy = table.Column<string>(type: "text", nullable: true),
                    SealSignature = table.Column<string>(type: "text", nullable: true),
                    SealReason = table.Column<string>(type: "text", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastBlockAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    HashAlgorithm = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AuditHashChains", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CapitalImpact",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EntryId = table.Column<Guid>(type: "uuid", nullable: false),
                    RwaAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    RiskWeight = table.Column<decimal>(type: "numeric", nullable: false),
                    ImpactClass = table.Column<int>(type: "integer", nullable: false),
                    LiquidityUsage = table.Column<decimal>(type: "numeric", nullable: false),
                    LcrImpact = table.Column<decimal>(type: "numeric", nullable: false),
                    NsfrImpact = table.Column<decimal>(type: "numeric", nullable: false),
                    ExposureAmount = table.Column<decimal>(type: "numeric", nullable: false),
                    ExposureAtDefault = table.Column<decimal>(type: "numeric", nullable: false),
                    ProbabilityOfDefault = table.Column<decimal>(type: "numeric", nullable: false),
                    LossGivenDefault = table.Column<decimal>(type: "numeric", nullable: false),
                    ExpectedLoss = table.Column<decimal>(type: "numeric", nullable: false),
                    UnexpectedLoss = table.Column<decimal>(type: "numeric", nullable: false),
                    AssessedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AssessedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CapitalImpact", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "InstitutionalIdentities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InstitutionCode = table.Column<string>(type: "text", nullable: false),
                    InstitutionName = table.Column<string>(type: "text", nullable: false),
                    InstitutionType = table.Column<string>(type: "text", nullable: false),
                    Lei = table.Column<string>(type: "text", nullable: true),
                    BicCode = table.Column<string>(type: "text", nullable: true),
                    Jurisdiction = table.Column<string>(type: "text", nullable: false),
                    RegulatoryStatus = table.Column<string>(type: "text", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsSuspended = table.Column<bool>(type: "boolean", nullable: false),
                    SuspensionReason = table.Column<string>(type: "text", nullable: true),
                    SuspendedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspendedBy = table.Column<string>(type: "text", nullable: true),
                    Country = table.Column<string>(type: "text", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    ModifiedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_InstitutionalIdentities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "LiquidityFacilities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    FacilityCode = table.Column<string>(type: "text", nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false),
                    FacilityType = table.Column<int>(type: "integer", nullable: false),
                    PrincipalInstitutionId = table.Column<string>(type: "text", nullable: false),
                    PrincipalInstitutionName = table.Column<string>(type: "text", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    TotalLimit = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    UtilizedAmount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    SingleCounterpartyLimit = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    ConnectedCounterpartyLimit = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    DailyDrawdownLimit = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    CurrentDailyDrawdown = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    Pricing_BaseRate = table.Column<string>(type: "text", nullable: false),
                    Pricing_BaseRateValue = table.Column<decimal>(type: "numeric(18,8)", precision: 18, scale: 8, nullable: false),
                    Pricing_SpreadBps = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_CommitmentFeeBps = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_UtilizationFeeBps = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_UtilizationFeeThreshold = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_ArrangementFee = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    Pricing_AnnualFacilityFee = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    Pricing_DayCountConvention = table.Column<string>(type: "text", nullable: false),
                    Pricing_InterestFrequency = table.Column<string>(type: "text", nullable: false),
                    Ageing_MaxTenorDays = table.Column<int>(type: "integer", nullable: false),
                    Ageing_GracePeriodDays = table.Column<int>(type: "integer", nullable: false),
                    Ageing_OverduePenaltyBps = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsFrozen = table.Column<bool>(type: "boolean", nullable: false),
                    FreezeReason = table.Column<string>(type: "text", nullable: true),
                    FrozenAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    FrozenBy = table.Column<string>(type: "text", nullable: true),
                    EffectiveDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiryDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    ModifiedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LiquidityFacilities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SentinelAlerts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AlertReference = table.Column<string>(type: "text", nullable: false),
                    AlertType = table.Column<int>(type: "integer", nullable: false),
                    Severity = table.Column<int>(type: "integer", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: true),
                    AffectedKoreIds = table.Column<List<string>>(type: "jsonb", nullable: false),
                    Tags = table.Column<List<string>>(type: "jsonb", nullable: false),
                    RelatedEntryId = table.Column<Guid>(type: "uuid", nullable: true),
                    RelatedKoreId = table.Column<string>(type: "text", nullable: true),
                    RelatedFacilityId = table.Column<Guid>(type: "uuid", nullable: true),
                    RelatedInstitutionId = table.Column<Guid>(type: "uuid", nullable: true),
                    ActorId = table.Column<string>(type: "text", nullable: true),
                    ActorName = table.Column<string>(type: "text", nullable: true),
                    ActorIpAddress = table.Column<string>(type: "text", nullable: true),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    IsAcknowledged = table.Column<bool>(type: "boolean", nullable: false),
                    AcknowledgedBy = table.Column<string>(type: "text", nullable: true),
                    AcknowledgedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    IsResolved = table.Column<bool>(type: "boolean", nullable: false),
                    ResolvedBy = table.Column<string>(type: "text", nullable: true),
                    ResolvedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ResolutionNotes = table.Column<string>(type: "text", nullable: true),
                    IsFalsePositive = table.Column<bool>(type: "boolean", nullable: false),
                    FalsePositiveReason = table.Column<string>(type: "text", nullable: true),
                    FalsePositiveMarkedBy = table.Column<string>(type: "text", nullable: true),
                    FalsePositiveMarkedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AssignedTo = table.Column<string>(type: "text", nullable: true),
                    AssignedBy = table.Column<string>(type: "text", nullable: true),
                    AssignedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    EscalationTier = table.Column<int>(type: "integer", nullable: false),
                    EscalatedBy = table.Column<string>(type: "text", nullable: true),
                    EscalatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    EscalationReason = table.Column<string>(type: "text", nullable: true),
                    Resolution = table.Column<string>(type: "text", nullable: true),
                    ClosedBy = table.Column<string>(type: "text", nullable: true),
                    ClosedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CloseReason = table.Column<string>(type: "text", nullable: true),
                    DetectionRule = table.Column<string>(type: "text", nullable: false),
                    DetectionRuleVersion = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AlertHash = table.Column<string>(type: "text", nullable: false),
                    Metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SentinelAlerts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SentinelDetectionRules",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    RuleId = table.Column<string>(type: "text", nullable: false),
                    RuleName = table.Column<string>(type: "text", nullable: false),
                    RuleDescription = table.Column<string>(type: "text", nullable: false),
                    RuleVersion = table.Column<string>(type: "text", nullable: false),
                    AlertType = table.Column<int>(type: "integer", nullable: false),
                    DefaultSeverity = table.Column<int>(type: "integer", nullable: false),
                    DetectionLogic = table.Column<string>(type: "text", nullable: false),
                    QueryLanguage = table.Column<string>(type: "text", nullable: true),
                    Query = table.Column<string>(type: "text", nullable: true),
                    ThresholdCount = table.Column<int>(type: "integer", nullable: false),
                    ThresholdWindowMinutes = table.Column<int>(type: "integer", nullable: false),
                    IsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    RequiresApproval = table.Column<bool>(type: "boolean", nullable: false),
                    AutomatedActions = table.Column<int[]>(type: "integer[]", nullable: false),
                    NotificationChannels = table.Column<List<string>>(type: "text[]", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    ModifiedBy = table.Column<string>(type: "text", nullable: false),
                    EnabledBy = table.Column<string>(type: "text", nullable: true),
                    EnabledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DisabledBy = table.Column<string>(type: "text", nullable: true),
                    DisabledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DisabledReason = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SentinelDetectionRules", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SigningSessions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    MandateId = table.Column<Guid>(type: "uuid", nullable: false),
                    EntryId = table.Column<Guid>(type: "uuid", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uuid", nullable: false),
                    SessionReference = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    RequiredSignatures = table.Column<int>(type: "integer", nullable: false),
                    CollectedSignatures = table.Column<int>(type: "integer", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiresAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InitiatedBy = table.Column<string>(type: "text", nullable: false),
                    RejectionReason = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SigningSessions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SovereignRepositoryEntries",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    RepositoryId = table.Column<string>(type: "text", nullable: false),
                    EntryReference = table.Column<string>(type: "text", nullable: false),
                    EntryType = table.Column<string>(type: "text", nullable: false),
                    SourceChainId = table.Column<Guid>(type: "uuid", nullable: true),
                    SourceBlockNumber = table.Column<long>(type: "bigint", nullable: true),
                    SourceBlockHash = table.Column<string>(type: "text", nullable: false),
                    ContentHash = table.Column<string>(type: "text", nullable: false),
                    ContentSummary = table.Column<string>(type: "text", nullable: true),
                    PublishedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    PublishedBy = table.Column<string>(type: "text", nullable: false),
                    IsPublic = table.Column<bool>(type: "boolean", nullable: false),
                    AccessRestrictions = table.Column<string>(type: "text", nullable: true),
                    ExternalUrl = table.Column<string>(type: "text", nullable: true),
                    IpfsHash = table.Column<string>(type: "text", nullable: true),
                    BlockchainAnchor = table.Column<string>(type: "text", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: true),
                    Tags = table.Column<List<string>>(type: "jsonb", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SovereignRepositoryEntries", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "AuditBlocks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ChainId = table.Column<Guid>(type: "uuid", nullable: false),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    BlockHash = table.Column<string>(type: "text", nullable: false),
                    PreviousBlockHash = table.Column<string>(type: "text", nullable: false),
                    MerkleRoot = table.Column<string>(type: "text", nullable: false),
                    TimestampUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EntryCount = table.Column<int>(type: "integer", nullable: false),
                    BlockSizeBytes = table.Column<long>(type: "bigint", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: true),
                    Nonce = table.Column<long>(type: "bigint", nullable: false),
                    IsVerified = table.Column<bool>(type: "boolean", nullable: false),
                    LastVerifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VerificationResult = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AuditBlocks", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AuditBlocks_AuditHashChains_ChainId",
                        column: x => x.ChainId,
                        principalTable: "AuditHashChains",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "ChainCheckpoints",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ChainId = table.Column<Guid>(type: "uuid", nullable: false),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    BlockHash = table.Column<string>(type: "text", nullable: false),
                    MerkleRoot = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CheckpointAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CheckpointedBy = table.Column<string>(type: "text", nullable: false),
                    ExternalAnchor = table.Column<string>(type: "text", nullable: true),
                    ExternalAnchorType = table.Column<string>(type: "text", nullable: true),
                    ExternalAnchorTxHash = table.Column<string>(type: "text", nullable: true),
                    IsVerified = table.Column<bool>(type: "boolean", nullable: false),
                    VerifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VerifiedBy = table.Column<string>(type: "text", nullable: true),
                    AuditHashChainId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ChainCheckpoints", x => x.Id);
                    table.ForeignKey(
                        name: "FK_ChainCheckpoints_AuditHashChains_AuditHashChainId",
                        column: x => x.AuditHashChainId,
                        principalTable: "AuditHashChains",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "LedgerEntries",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    KoreId = table.Column<string>(type: "text", nullable: false),
                    ParentEntryId = table.Column<Guid>(type: "uuid", nullable: true),
                    CorrelationId = table.Column<string>(type: "text", nullable: false),
                    Uetr = table.Column<string>(type: "text", nullable: true),
                    Layer = table.Column<int>(type: "integer", nullable: false),
                    LegalStatus = table.Column<int>(type: "integer", nullable: false),
                    PromotionState = table.Column<int>(type: "integer", nullable: false),
                    RecognitionState = table.Column<int>(type: "integer", nullable: false),
                    EntryType = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    OriginalAmount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: true),
                    ExchangeRate = table.Column<decimal>(type: "numeric(18,8)", precision: 18, scale: 8, nullable: true),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    SourceAccountId = table.Column<string>(type: "text", nullable: false),
                    TargetAccountId = table.Column<string>(type: "text", nullable: false),
                    ValueDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    BookingDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Narrative = table.Column<string>(type: "text", nullable: false),
                    ExternalReference = table.Column<string>(type: "text", nullable: true),
                    InternalReference = table.Column<string>(type: "text", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RecognizedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PromotedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SettledAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ImmutableAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    ModifiedBy = table.Column<string>(type: "text", nullable: false),
                    EntryHash = table.Column<string>(type: "text", nullable: false),
                    PreviousEntryHash = table.Column<string>(type: "text", nullable: true),
                    MerkleRoot = table.Column<string>(type: "text", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: true),
                    SequenceNumber = table.Column<long>(type: "bigint", nullable: false),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    Metadata = table.Column<string>(type: "jsonb", nullable: true),
                    SourceVaultId = table.Column<string>(type: "text", nullable: true),
                    DestinationVaultId = table.Column<string>(type: "text", nullable: true),
                    IsDeleted = table.Column<bool>(type: "boolean", nullable: false),
                    DeletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DeletedBy = table.Column<string>(type: "text", nullable: true),
                    DeletionReason = table.Column<string>(type: "text", nullable: true),
                    CapitalImpactId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LedgerEntries", x => x.Id);
                    table.ForeignKey(
                        name: "FK_LedgerEntries_CapitalImpact_CapitalImpactId",
                        column: x => x.CapitalImpactId,
                        principalTable: "CapitalImpact",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "StressTestResult",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ScenarioType = table.Column<int>(type: "integer", nullable: false),
                    ScenarioName = table.Column<string>(type: "text", nullable: false),
                    StressedRwa = table.Column<decimal>(type: "numeric", nullable: false),
                    StressedExposure = table.Column<decimal>(type: "numeric", nullable: false),
                    StressedLoss = table.Column<decimal>(type: "numeric", nullable: false),
                    CapitalShortfall = table.Column<decimal>(type: "numeric", nullable: false),
                    LiquidityShortfall = table.Column<decimal>(type: "numeric", nullable: false),
                    PassesThreshold = table.Column<bool>(type: "boolean", nullable: false),
                    Notes = table.Column<string>(type: "text", nullable: true),
                    CalculatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CapitalImpactId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_StressTestResult", x => x.Id);
                    table.ForeignKey(
                        name: "FK_StressTestResult_CapitalImpact_CapitalImpactId",
                        column: x => x.CapitalImpactId,
                        principalTable: "CapitalImpact",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "AuthorizedSignatories",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uuid", nullable: false),
                    UserId = table.Column<string>(type: "text", nullable: false),
                    UserName = table.Column<string>(type: "text", nullable: false),
                    Email = table.Column<string>(type: "text", nullable: false),
                    Title = table.Column<string>(type: "text", nullable: false),
                    Role = table.Column<int>(type: "integer", nullable: false),
                    SigningAuthority = table.Column<string>(type: "text", nullable: false),
                    SigningLimit = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: true),
                    SigningLimitCurrency = table.Column<string>(type: "text", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    IsSuspended = table.Column<bool>(type: "boolean", nullable: false),
                    SuspensionReason = table.Column<string>(type: "text", nullable: true),
                    SuspendedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspendedBy = table.Column<string>(type: "text", nullable: true),
                    EffectiveFrom = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EffectiveTo = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PublicKeyFingerprint = table.Column<string>(type: "text", nullable: true),
                    LickPublicKey = table.Column<string>(type: "text", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    ModifiedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AuthorizedSignatories", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AuthorizedSignatories_InstitutionalIdentities_InstitutionId",
                        column: x => x.InstitutionId,
                        principalTable: "InstitutionalIdentities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "RoleAssignments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uuid", nullable: false),
                    UserId = table.Column<string>(type: "text", nullable: false),
                    UserName = table.Column<string>(type: "text", nullable: false),
                    Role = table.Column<int>(type: "integer", nullable: false),
                    Permissions = table.Column<List<string>>(type: "jsonb", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EffectiveFrom = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EffectiveTo = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AssignedBy = table.Column<string>(type: "text", nullable: true),
                    AssignedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedBy = table.Column<string>(type: "text", nullable: true),
                    RevokedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevocationReason = table.Column<string>(type: "text", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_RoleAssignments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_RoleAssignments_InstitutionalIdentities_InstitutionId",
                        column: x => x.InstitutionId,
                        principalTable: "InstitutionalIdentities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "SigningMandates",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uuid", nullable: false),
                    MandateCode = table.Column<string>(type: "text", nullable: false),
                    MandateName = table.Column<string>(type: "text", nullable: false),
                    OperationType = table.Column<string>(type: "text", nullable: false),
                    ThresholdType = table.Column<int>(type: "integer", nullable: false),
                    RequiredSignatures = table.Column<int>(type: "integer", nullable: false),
                    TotalSignatories = table.Column<int>(type: "integer", nullable: false),
                    AmountThreshold = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: true),
                    AmountThresholdCurrency = table.Column<string>(type: "text", nullable: true),
                    RequiredRoles = table.Column<List<InstitutionalRole>>(type: "jsonb", nullable: false),
                    RequiresDualControl = table.Column<bool>(type: "boolean", nullable: false),
                    RequiresSegregationOfDuties = table.Column<bool>(type: "boolean", nullable: false),
                    TimeoutMinutes = table.Column<int>(type: "integer", nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    EffectiveFrom = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    EffectiveTo = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedBy = table.Column<string>(type: "text", nullable: false),
                    ModifiedBy = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SigningMandates", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SigningMandates_InstitutionalIdentities_InstitutionId",
                        column: x => x.InstitutionId,
                        principalTable: "InstitutionalIdentities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "AgeingBucket",
                columns: table => new
                {
                    FacilityAgeingLiquidityFacilityId = table.Column<Guid>(type: "uuid", nullable: false),
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    Name = table.Column<string>(type: "text", nullable: false),
                    BucketName = table.Column<string>(type: "text", nullable: false),
                    MinDays = table.Column<int>(type: "integer", nullable: false),
                    MaxDays = table.Column<int>(type: "integer", nullable: false),
                    FromDays = table.Column<int>(type: "integer", nullable: false),
                    ToDays = table.Column<int>(type: "integer", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    Count = table.Column<int>(type: "integer", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AgeingBucket", x => new { x.FacilityAgeingLiquidityFacilityId, x.Id });
                    table.ForeignKey(
                        name: "FK_AgeingBucket_LiquidityFacilities_FacilityAgeingLiquidityFac~",
                        column: x => x.FacilityAgeingLiquidityFacilityId,
                        principalTable: "LiquidityFacilities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "CounterpartyExposures",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uuid", nullable: false),
                    CounterpartyId = table.Column<string>(type: "text", nullable: false),
                    CounterpartyName = table.Column<string>(type: "text", nullable: false),
                    CounterpartyType = table.Column<string>(type: "text", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    CurrentExposure = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    PotentialExposure = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    ExposureLimit = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    UtilizationPercentage = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                    LastUpdatedUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RiskRating = table.Column<string>(type: "text", nullable: true),
                    ConnectedCounterpartyIds = table.Column<List<string>>(type: "text[]", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CounterpartyExposures", x => x.Id);
                    table.ForeignKey(
                        name: "FK_CounterpartyExposures_LiquidityFacilities_FacilityId",
                        column: x => x.FacilityId,
                        principalTable: "LiquidityFacilities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "FacilityDrawdowns",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uuid", nullable: false),
                    DrawdownReference = table.Column<string>(type: "text", nullable: false),
                    BorrowerId = table.Column<string>(type: "text", nullable: false),
                    BorrowerName = table.Column<string>(type: "text", nullable: false),
                    CounterpartyId = table.Column<string>(type: "text", nullable: false),
                    CounterpartyName = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    DrawdownDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RepaymentDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpectedRepaymentDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ActualRepaymentDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LastRepaymentDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    TenorDays = table.Column<int>(type: "integer", nullable: false),
                    InterestRate = table.Column<decimal>(type: "numeric(18,8)", precision: 18, scale: 8, nullable: false),
                    AccruedInterest = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    RepaidAmount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    OutstandingAmount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    IsRepaid = table.Column<bool>(type: "boolean", nullable: false),
                    RepaidAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Purpose = table.Column<string>(type: "text", nullable: false),
                    DrawnBy = table.Column<string>(type: "text", nullable: true),
                    LinkedEntryId = table.Column<Guid>(type: "uuid", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    MaturityDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_FacilityDrawdowns", x => x.Id);
                    table.ForeignKey(
                        name: "FK_FacilityDrawdowns_LiquidityFacilities_FacilityId",
                        column: x => x.FacilityId,
                        principalTable: "LiquidityFacilities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "LiquidityDeposits",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uuid", nullable: false),
                    DepositReference = table.Column<string>(type: "text", nullable: false),
                    DepositorId = table.Column<string>(type: "text", nullable: false),
                    DepositorName = table.Column<string>(type: "text", nullable: false),
                    SourceAccountId = table.Column<string>(type: "text", nullable: false),
                    SourceAccountName = table.Column<string>(type: "text", nullable: false),
                    ExternalReference = table.Column<string>(type: "text", nullable: true),
                    Amount = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    DepositDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValueDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    MaturityDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RecognitionState = table.Column<int>(type: "integer", nullable: false),
                    RecognizedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RecognizedBy = table.Column<string>(type: "text", nullable: true),
                    InterestRate = table.Column<decimal>(type: "numeric(18,8)", precision: 18, scale: 8, nullable: false),
                    AccruedInterest = table.Column<decimal>(type: "numeric(28,8)", precision: 28, scale: 8, nullable: false),
                    IsRollover = table.Column<bool>(type: "boolean", nullable: false),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    PreviousDepositId = table.Column<Guid>(type: "uuid", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LiquidityDeposits", x => x.Id);
                    table.ForeignKey(
                        name: "FK_LiquidityDeposits_LiquidityFacilities_FacilityId",
                        column: x => x.FacilityId,
                        principalTable: "LiquidityFacilities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "AlertEvidence",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AlertId = table.Column<Guid>(type: "uuid", nullable: false),
                    EvidenceType = table.Column<string>(type: "text", nullable: false),
                    EvidenceDescription = table.Column<string>(type: "text", nullable: false),
                    EvidenceData = table.Column<string>(type: "text", nullable: true),
                    EvidenceHash = table.Column<string>(type: "text", nullable: true),
                    FilePath = table.Column<string>(type: "text", nullable: true),
                    FileHash = table.Column<string>(type: "text", nullable: true),
                    CollectedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CollectedBy = table.Column<string>(type: "text", nullable: false),
                    IsPreserved = table.Column<bool>(type: "boolean", nullable: false),
                    PreservedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SentinelAlertId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AlertEvidence", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AlertEvidence_SentinelAlerts_SentinelAlertId",
                        column: x => x.SentinelAlertId,
                        principalTable: "SentinelAlerts",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "SoarActions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    AlertId = table.Column<Guid>(type: "uuid", nullable: false),
                    ActionType = table.Column<int>(type: "integer", nullable: false),
                    ActionName = table.Column<string>(type: "text", nullable: false),
                    ActionDescription = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<int>(type: "integer", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InitiatedBy = table.Column<string>(type: "text", nullable: false),
                    CompletedBy = table.Column<string>(type: "text", nullable: true),
                    ActionResult = table.Column<string>(type: "text", nullable: true),
                    ErrorMessage = table.Column<string>(type: "text", nullable: true),
                    RetryCount = table.Column<int>(type: "integer", nullable: false),
                    MaxRetries = table.Column<int>(type: "integer", nullable: false),
                    PlaybookId = table.Column<string>(type: "text", nullable: true),
                    PlaybookVersion = table.Column<string>(type: "text", nullable: true),
                    InputParameters = table.Column<string>(type: "text", nullable: true),
                    OutputParameters = table.Column<string>(type: "text", nullable: true),
                    SentinelAlertId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SoarActions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SoarActions_SentinelAlerts_SentinelAlertId",
                        column: x => x.SentinelAlertId,
                        principalTable: "SentinelAlerts",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "SignatureRecords",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    SessionId = table.Column<Guid>(type: "uuid", nullable: false),
                    SignatoryId = table.Column<Guid>(type: "uuid", nullable: false),
                    SignatoryUserId = table.Column<string>(type: "text", nullable: false),
                    SignatoryName = table.Column<string>(type: "text", nullable: false),
                    SignatoryRole = table.Column<int>(type: "integer", nullable: false),
                    SignedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    SignatureHash = table.Column<string>(type: "text", nullable: false),
                    Comments = table.Column<string>(type: "text", nullable: true),
                    IpAddress = table.Column<string>(type: "text", nullable: true),
                    DeviceFingerprint = table.Column<string>(type: "text", nullable: true),
                    IsValid = table.Column<bool>(type: "boolean", nullable: false),
                    ValidationError = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SignatureRecords", x => x.Id);
                    table.ForeignKey(
                        name: "FK_SignatureRecords_SigningSessions_SessionId",
                        column: x => x.SessionId,
                        principalTable: "SigningSessions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "AuditEntries",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    BlockId = table.Column<Guid>(type: "uuid", nullable: false),
                    Sequence = table.Column<int>(type: "integer", nullable: false),
                    EntryHash = table.Column<string>(type: "text", nullable: false),
                    PreviousEntryHash = table.Column<string>(type: "text", nullable: true),
                    EventType = table.Column<int>(type: "integer", nullable: false),
                    EntityType = table.Column<string>(type: "text", nullable: false),
                    EntityId = table.Column<Guid>(type: "uuid", nullable: true),
                    KoreId = table.Column<string>(type: "text", nullable: true),
                    ActorId = table.Column<string>(type: "text", nullable: false),
                    ActorName = table.Column<string>(type: "text", nullable: false),
                    ActorRole = table.Column<int>(type: "integer", nullable: false),
                    Action = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    OldValue = table.Column<string>(type: "text", nullable: true),
                    NewValue = table.Column<string>(type: "text", nullable: true),
                    TimestampUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    IpAddress = table.Column<string>(type: "text", nullable: true),
                    UserAgent = table.Column<string>(type: "text", nullable: true),
                    SessionId = table.Column<string>(type: "text", nullable: true),
                    CorrelationId = table.Column<string>(type: "text", nullable: true),
                    Metadata = table.Column<string>(type: "jsonb", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AuditEntries", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AuditEntries_AuditBlocks_BlockId",
                        column: x => x.BlockId,
                        principalTable: "AuditBlocks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "AuditRecord",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EntryId = table.Column<Guid>(type: "uuid", nullable: false),
                    EventType = table.Column<int>(type: "integer", nullable: false),
                    TimestampUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ActorId = table.Column<string>(type: "text", nullable: false),
                    ActorName = table.Column<string>(type: "text", nullable: false),
                    ActorRole = table.Column<int>(type: "integer", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    OldValue = table.Column<string>(type: "text", nullable: true),
                    NewValue = table.Column<string>(type: "text", nullable: true),
                    RecordHash = table.Column<string>(type: "text", nullable: false),
                    PreviousRecordHash = table.Column<string>(type: "text", nullable: true),
                    IpAddress = table.Column<string>(type: "text", nullable: true),
                    UserAgent = table.Column<string>(type: "text", nullable: true),
                    LedgerEntryId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AuditRecord", x => x.Id);
                    table.ForeignKey(
                        name: "FK_AuditRecord_LedgerEntries_LedgerEntryId",
                        column: x => x.LedgerEntryId,
                        principalTable: "LedgerEntries",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "EntryApproval",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EntryId = table.Column<Guid>(type: "uuid", nullable: false),
                    ApproverId = table.Column<string>(type: "text", nullable: false),
                    ApproverName = table.Column<string>(type: "text", nullable: false),
                    ApproverRole = table.Column<int>(type: "integer", nullable: false),
                    ApprovedAtUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Comments = table.Column<string>(type: "text", nullable: true),
                    LickSignature = table.Column<string>(type: "text", nullable: false),
                    IsApproved = table.Column<bool>(type: "boolean", nullable: false),
                    RejectionReason = table.Column<string>(type: "text", nullable: true),
                    LedgerEntryId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EntryApproval", x => x.Id);
                    table.ForeignKey(
                        name: "FK_EntryApproval_LedgerEntries_LedgerEntryId",
                        column: x => x.LedgerEntryId,
                        principalTable: "LedgerEntries",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateTable(
                name: "PromotionHistory",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    EntryId = table.Column<Guid>(type: "uuid", nullable: false),
                    PreviousState = table.Column<int>(type: "integer", nullable: false),
                    NewState = table.Column<int>(type: "integer", nullable: false),
                    FromState = table.Column<int>(type: "integer", nullable: false),
                    ToState = table.Column<int>(type: "integer", nullable: false),
                    TimestampUtc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ActorId = table.Column<string>(type: "text", nullable: false),
                    ActorName = table.Column<string>(type: "text", nullable: false),
                    PerformedBy = table.Column<string>(type: "text", nullable: false),
                    Reason = table.Column<string>(type: "text", nullable: true),
                    Comments = table.Column<string>(type: "text", nullable: true),
                    TransitionHash = table.Column<string>(type: "text", nullable: false),
                    LickSignature = table.Column<string>(type: "text", nullable: true),
                    LedgerEntryId = table.Column<Guid>(type: "uuid", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PromotionHistory", x => x.Id);
                    table.ForeignKey(
                        name: "FK_PromotionHistory_LedgerEntries_LedgerEntryId",
                        column: x => x.LedgerEntryId,
                        principalTable: "LedgerEntries",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_AlertEvidence_AlertId",
                table: "AlertEvidence",
                column: "AlertId");

            migrationBuilder.CreateIndex(
                name: "IX_AlertEvidence_SentinelAlertId",
                table: "AlertEvidence",
                column: "SentinelAlertId");

            migrationBuilder.CreateIndex(
                name: "IX_AuditBlocks_BlockHash",
                table: "AuditBlocks",
                column: "BlockHash");

            migrationBuilder.CreateIndex(
                name: "IX_AuditBlocks_ChainId_BlockNumber",
                table: "AuditBlocks",
                columns: new[] { "ChainId", "BlockNumber" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_AuditEntries_ActorId",
                table: "AuditEntries",
                column: "ActorId");

            migrationBuilder.CreateIndex(
                name: "IX_AuditEntries_BlockId",
                table: "AuditEntries",
                column: "BlockId");

            migrationBuilder.CreateIndex(
                name: "IX_AuditEntries_EntityId",
                table: "AuditEntries",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_AuditEntries_EntryHash",
                table: "AuditEntries",
                column: "EntryHash");

            migrationBuilder.CreateIndex(
                name: "IX_AuditEntries_KoreId",
                table: "AuditEntries",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_AuditEntries_TimestampUtc",
                table: "AuditEntries",
                column: "TimestampUtc");

            migrationBuilder.CreateIndex(
                name: "IX_AuditHashChains_ChainId",
                table: "AuditHashChains",
                column: "ChainId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_AuditHashChains_IsActive",
                table: "AuditHashChains",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_AuditHashChains_Layer",
                table: "AuditHashChains",
                column: "Layer");

            migrationBuilder.CreateIndex(
                name: "IX_AuditRecord_LedgerEntryId",
                table: "AuditRecord",
                column: "LedgerEntryId");

            migrationBuilder.CreateIndex(
                name: "IX_AuthorizedSignatories_InstitutionId_UserId",
                table: "AuthorizedSignatories",
                columns: new[] { "InstitutionId", "UserId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ChainCheckpoints_AuditHashChainId",
                table: "ChainCheckpoints",
                column: "AuditHashChainId");

            migrationBuilder.CreateIndex(
                name: "IX_ChainCheckpoints_ChainId_BlockNumber",
                table: "ChainCheckpoints",
                columns: new[] { "ChainId", "BlockNumber" });

            migrationBuilder.CreateIndex(
                name: "IX_CounterpartyExposures_FacilityId_CounterpartyId",
                table: "CounterpartyExposures",
                columns: new[] { "FacilityId", "CounterpartyId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EntryApproval_LedgerEntryId",
                table: "EntryApproval",
                column: "LedgerEntryId");

            migrationBuilder.CreateIndex(
                name: "IX_FacilityDrawdowns_DrawdownReference",
                table: "FacilityDrawdowns",
                column: "DrawdownReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_FacilityDrawdowns_FacilityId",
                table: "FacilityDrawdowns",
                column: "FacilityId");

            migrationBuilder.CreateIndex(
                name: "IX_FacilityDrawdowns_Status",
                table: "FacilityDrawdowns",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_InstitutionalIdentities_BicCode",
                table: "InstitutionalIdentities",
                column: "BicCode");

            migrationBuilder.CreateIndex(
                name: "IX_InstitutionalIdentities_InstitutionCode",
                table: "InstitutionalIdentities",
                column: "InstitutionCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_InstitutionalIdentities_IsActive",
                table: "InstitutionalIdentities",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_InstitutionalIdentities_Lei",
                table: "InstitutionalIdentities",
                column: "Lei");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_CapitalImpactId",
                table: "LedgerEntries",
                column: "CapitalImpactId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_CorrelationId",
                table: "LedgerEntries",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_CreatedAtUtc",
                table: "LedgerEntries",
                column: "CreatedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_KoreId",
                table: "LedgerEntries",
                column: "KoreId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_Layer",
                table: "LedgerEntries",
                column: "Layer");

            migrationBuilder.CreateIndex(
                name: "IX_LedgerEntries_PromotionState",
                table: "LedgerEntries",
                column: "PromotionState");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityDeposits_DepositReference",
                table: "LiquidityDeposits",
                column: "DepositReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityDeposits_FacilityId",
                table: "LiquidityDeposits",
                column: "FacilityId");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityFacilities_FacilityCode",
                table: "LiquidityFacilities",
                column: "FacilityCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityFacilities_FacilityType",
                table: "LiquidityFacilities",
                column: "FacilityType");

            migrationBuilder.CreateIndex(
                name: "IX_LiquidityFacilities_IsActive",
                table: "LiquidityFacilities",
                column: "IsActive");

            migrationBuilder.CreateIndex(
                name: "IX_PromotionHistory_EntryId",
                table: "PromotionHistory",
                column: "EntryId");

            migrationBuilder.CreateIndex(
                name: "IX_PromotionHistory_LedgerEntryId",
                table: "PromotionHistory",
                column: "LedgerEntryId");

            migrationBuilder.CreateIndex(
                name: "IX_PromotionHistory_TimestampUtc",
                table: "PromotionHistory",
                column: "TimestampUtc");

            migrationBuilder.CreateIndex(
                name: "IX_RoleAssignments_InstitutionId_UserId_Role",
                table: "RoleAssignments",
                columns: new[] { "InstitutionId", "UserId", "Role" });

            migrationBuilder.CreateIndex(
                name: "IX_SentinelAlerts_AlertReference",
                table: "SentinelAlerts",
                column: "AlertReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SentinelAlerts_AlertType",
                table: "SentinelAlerts",
                column: "AlertType");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelAlerts_CreatedAtUtc",
                table: "SentinelAlerts",
                column: "CreatedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelAlerts_Severity",
                table: "SentinelAlerts",
                column: "Severity");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelAlerts_Status",
                table: "SentinelAlerts",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelDetectionRules_IsEnabled",
                table: "SentinelDetectionRules",
                column: "IsEnabled");

            migrationBuilder.CreateIndex(
                name: "IX_SentinelDetectionRules_RuleId",
                table: "SentinelDetectionRules",
                column: "RuleId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SignatureRecords_SessionId",
                table: "SignatureRecords",
                column: "SessionId");

            migrationBuilder.CreateIndex(
                name: "IX_SigningMandates_InstitutionId",
                table: "SigningMandates",
                column: "InstitutionId");

            migrationBuilder.CreateIndex(
                name: "IX_SigningMandates_MandateCode",
                table: "SigningMandates",
                column: "MandateCode",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SigningSessions_MandateId",
                table: "SigningSessions",
                column: "MandateId");

            migrationBuilder.CreateIndex(
                name: "IX_SigningSessions_SessionReference",
                table: "SigningSessions",
                column: "SessionReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SigningSessions_Status",
                table: "SigningSessions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_SoarActions_AlertId",
                table: "SoarActions",
                column: "AlertId");

            migrationBuilder.CreateIndex(
                name: "IX_SoarActions_SentinelAlertId",
                table: "SoarActions",
                column: "SentinelAlertId");

            migrationBuilder.CreateIndex(
                name: "IX_SoarActions_Status",
                table: "SoarActions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_SovereignRepositoryEntries_EntryReference",
                table: "SovereignRepositoryEntries",
                column: "EntryReference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SovereignRepositoryEntries_RepositoryId",
                table: "SovereignRepositoryEntries",
                column: "RepositoryId");

            migrationBuilder.CreateIndex(
                name: "IX_SovereignRepositoryEntries_SourceChainId",
                table: "SovereignRepositoryEntries",
                column: "SourceChainId");

            migrationBuilder.CreateIndex(
                name: "IX_StressTestResult_CapitalImpactId",
                table: "StressTestResult",
                column: "CapitalImpactId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "AgeingBucket");

            migrationBuilder.DropTable(
                name: "AlertEvidence");

            migrationBuilder.DropTable(
                name: "AuditEntries");

            migrationBuilder.DropTable(
                name: "AuditRecord");

            migrationBuilder.DropTable(
                name: "AuthorizedSignatories");

            migrationBuilder.DropTable(
                name: "ChainCheckpoints");

            migrationBuilder.DropTable(
                name: "CounterpartyExposures");

            migrationBuilder.DropTable(
                name: "EntryApproval");

            migrationBuilder.DropTable(
                name: "FacilityDrawdowns");

            migrationBuilder.DropTable(
                name: "LiquidityDeposits");

            migrationBuilder.DropTable(
                name: "PromotionHistory");

            migrationBuilder.DropTable(
                name: "RoleAssignments");

            migrationBuilder.DropTable(
                name: "SentinelDetectionRules");

            migrationBuilder.DropTable(
                name: "SignatureRecords");

            migrationBuilder.DropTable(
                name: "SigningMandates");

            migrationBuilder.DropTable(
                name: "SoarActions");

            migrationBuilder.DropTable(
                name: "SovereignRepositoryEntries");

            migrationBuilder.DropTable(
                name: "StressTestResult");

            migrationBuilder.DropTable(
                name: "AuditBlocks");

            migrationBuilder.DropTable(
                name: "LiquidityFacilities");

            migrationBuilder.DropTable(
                name: "LedgerEntries");

            migrationBuilder.DropTable(
                name: "SigningSessions");

            migrationBuilder.DropTable(
                name: "InstitutionalIdentities");

            migrationBuilder.DropTable(
                name: "SentinelAlerts");

            migrationBuilder.DropTable(
                name: "AuditHashChains");

            migrationBuilder.DropTable(
                name: "CapitalImpact");
        }
    }
}
