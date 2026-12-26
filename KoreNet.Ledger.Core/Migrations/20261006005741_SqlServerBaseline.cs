using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Ledger.Core.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "AuditHashChains",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ChainId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ChainName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Layer = table.Column<int>(type: "int", nullable: false),
                    GenesisHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    HeadHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    MerkleRoot = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BlockCount = table.Column<long>(type: "bigint", nullable: false),
                    LastBlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    IsSealed = table.Column<bool>(type: "bit", nullable: false),
                    SealedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SealedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SealSignature = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SealReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastBlockAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    HashAlgorithm = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AuditHashChains", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CapitalImpact",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    EntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    RwaAmount = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    RiskWeight = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ImpactClass = table.Column<int>(type: "int", nullable: false),
                    LiquidityUsage = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    LcrImpact = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    NsfrImpact = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ExposureAmount = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ExposureAtDefault = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ProbabilityOfDefault = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    LossGivenDefault = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ExpectedLoss = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    UnexpectedLoss = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    AssessedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AssessedBy = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CapitalImpact", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "InstitutionalIdentities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    InstitutionCode = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    InstitutionName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    InstitutionType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Lei = table.Column<string>(type: "nvarchar(450)", nullable: true),
                    BicCode = table.Column<string>(type: "nvarchar(450)", nullable: true),
                    Jurisdiction = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RegulatoryStatus = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    IsSuspended = table.Column<bool>(type: "bit", nullable: false),
                    SuspensionReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SuspendedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SuspendedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Country = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ModifiedBy = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_InstitutionalIdentities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "LiquidityFacilities",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    FacilityCode = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Name = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    FacilityType = table.Column<int>(type: "int", nullable: false),
                    PrincipalInstitutionId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PrincipalInstitutionName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TotalLimit = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    UtilizedAmount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    SingleCounterpartyLimit = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    ConnectedCounterpartyLimit = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    DailyDrawdownLimit = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    CurrentDailyDrawdown = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    Pricing_BaseRate = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Pricing_BaseRateValue = table.Column<decimal>(type: "decimal(18,8)", precision: 18, scale: 8, nullable: false),
                    Pricing_SpreadBps = table.Column<decimal>(type: "decimal(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_CommitmentFeeBps = table.Column<decimal>(type: "decimal(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_UtilizationFeeBps = table.Column<decimal>(type: "decimal(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_UtilizationFeeThreshold = table.Column<decimal>(type: "decimal(18,4)", precision: 18, scale: 4, nullable: false),
                    Pricing_ArrangementFee = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    Pricing_AnnualFacilityFee = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    Pricing_DayCountConvention = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Pricing_InterestFrequency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Ageing_MaxTenorDays = table.Column<int>(type: "int", nullable: false),
                    Ageing_GracePeriodDays = table.Column<int>(type: "int", nullable: false),
                    Ageing_OverduePenaltyBps = table.Column<decimal>(type: "decimal(18,4)", precision: 18, scale: 4, nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    IsFrozen = table.Column<bool>(type: "bit", nullable: false),
                    FreezeReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    FrozenAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    FrozenBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EffectiveDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ExpiryDate = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ModifiedBy = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LiquidityFacilities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SentinelAlerts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    AlertReference = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    AlertType = table.Column<int>(type: "int", nullable: false),
                    Severity = table.Column<int>(type: "int", nullable: false),
                    Title = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Description = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: true),
                    AffectedKoreIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Tags = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RelatedEntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    RelatedKoreId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RelatedFacilityId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    RelatedInstitutionId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    ActorId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ActorName = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ActorIpAddress = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Status = table.Column<int>(type: "int", nullable: false),
                    IsAcknowledged = table.Column<bool>(type: "bit", nullable: false),
                    AcknowledgedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AcknowledgedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    IsResolved = table.Column<bool>(type: "bit", nullable: false),
                    ResolvedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ResolvedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ResolutionNotes = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IsFalsePositive = table.Column<bool>(type: "bit", nullable: false),
                    FalsePositiveReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    FalsePositiveMarkedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    FalsePositiveMarkedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    AssignedTo = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AssignedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AssignedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    EscalationTier = table.Column<int>(type: "int", nullable: false),
                    EscalatedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EscalatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    EscalationReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Resolution = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ClosedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ClosedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CloseReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    DetectionRule = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DetectionRuleVersion = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AlertHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Metadata = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SentinelAlerts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SentinelDetectionRules",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    RuleId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    RuleName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RuleDescription = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RuleVersion = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AlertType = table.Column<int>(type: "int", nullable: false),
                    DefaultSeverity = table.Column<int>(type: "int", nullable: false),
                    DetectionLogic = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    QueryLanguage = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Query = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ThresholdCount = table.Column<int>(type: "int", nullable: false),
                    ThresholdWindowMinutes = table.Column<int>(type: "int", nullable: false),
                    IsEnabled = table.Column<bool>(type: "bit", nullable: false),
                    RequiresApproval = table.Column<bool>(type: "bit", nullable: false),
                    AutomatedActions = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    NotificationChannels = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ModifiedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EnabledBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EnabledAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    DisabledBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    DisabledAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    DisabledReason = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SentinelDetectionRules", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SigningSessions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    MandateId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    EntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SessionReference = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Status = table.Column<int>(type: "int", nullable: false),
                    RequiredSignatures = table.Column<int>(type: "int", nullable: false),
                    CollectedSignatures = table.Column<int>(type: "int", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ExpiresAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    InitiatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RejectionReason = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SigningSessions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "SovereignRepositoryEntries",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    RepositoryId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    EntryReference = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    EntryType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SourceChainId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    SourceBlockNumber = table.Column<long>(type: "bigint", nullable: true),
                    SourceBlockHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ContentHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ContentSummary = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PublishedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    PublishedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsPublic = table.Column<bool>(type: "bit", nullable: false),
                    AccessRestrictions = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ExternalUrl = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IpfsHash = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    BlockchainAnchor = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Tags = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_SovereignRepositoryEntries", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "AuditBlocks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ChainId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    BlockHash = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    PreviousBlockHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    MerkleRoot = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    EntryCount = table.Column<int>(type: "int", nullable: false),
                    BlockSizeBytes = table.Column<long>(type: "bigint", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Nonce = table.Column<long>(type: "bigint", nullable: false),
                    IsVerified = table.Column<bool>(type: "bit", nullable: false),
                    LastVerifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    VerificationResult = table.Column<string>(type: "nvarchar(max)", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ChainId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    BlockHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    MerkleRoot = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CheckpointAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CheckpointedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ExternalAnchor = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ExternalAnchorType = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ExternalAnchorTxHash = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IsVerified = table.Column<bool>(type: "bit", nullable: false),
                    VerifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    VerifiedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AuditHashChainId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    KoreId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ParentEntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    CorrelationId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Uetr = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Layer = table.Column<int>(type: "int", nullable: false),
                    LegalStatus = table.Column<int>(type: "int", nullable: false),
                    PromotionState = table.Column<int>(type: "int", nullable: false),
                    RecognitionState = table.Column<int>(type: "int", nullable: false),
                    EntryType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    OriginalAmount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: true),
                    ExchangeRate = table.Column<decimal>(type: "decimal(18,8)", precision: 18, scale: 8, nullable: true),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SourceAccountId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TargetAccountId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ValueDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    BookingDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    Narrative = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ExternalReference = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    InternalReference = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    RecognizedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    PromotedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SettledAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ImmutableAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ModifiedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EntryHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PreviousEntryHash = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    MerkleRoot = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SequenceNumber = table.Column<long>(type: "bigint", nullable: false),
                    Version = table.Column<int>(type: "int", nullable: false),
                    Metadata = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SourceVaultId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    DestinationVaultId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IsDeleted = table.Column<bool>(type: "bit", nullable: false),
                    DeletedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    DeletedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    DeletionReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CapitalImpactId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ScenarioType = table.Column<int>(type: "int", nullable: false),
                    ScenarioName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    StressedRwa = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    StressedExposure = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    StressedLoss = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    CapitalShortfall = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    LiquidityShortfall = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    PassesThreshold = table.Column<bool>(type: "bit", nullable: false),
                    Notes = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CalculatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CapitalImpactId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    UserId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    UserName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Email = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Title = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Role = table.Column<int>(type: "int", nullable: false),
                    SigningAuthority = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SigningLimit = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: true),
                    SigningLimitCurrency = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    IsSuspended = table.Column<bool>(type: "bit", nullable: false),
                    SuspensionReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SuspendedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SuspendedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EffectiveFrom = table.Column<DateTime>(type: "datetime2", nullable: false),
                    EffectiveTo = table.Column<DateTime>(type: "datetime2", nullable: true),
                    PublicKeyFingerprint = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickPublicKey = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ModifiedBy = table.Column<string>(type: "nvarchar(max)", nullable: false)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    UserId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    UserName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Role = table.Column<int>(type: "int", nullable: false),
                    Permissions = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    EffectiveFrom = table.Column<DateTime>(type: "datetime2", nullable: false),
                    EffectiveTo = table.Column<DateTime>(type: "datetime2", nullable: true),
                    AssignedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AssignedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RevokedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RevokedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RevocationReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    InstitutionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    MandateCode = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    MandateName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    OperationType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ThresholdType = table.Column<int>(type: "int", nullable: false),
                    RequiredSignatures = table.Column<int>(type: "int", nullable: false),
                    TotalSignatories = table.Column<int>(type: "int", nullable: false),
                    AmountThreshold = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: true),
                    AmountThresholdCurrency = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RequiredRoles = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RequiresDualControl = table.Column<bool>(type: "bit", nullable: false),
                    RequiresSegregationOfDuties = table.Column<bool>(type: "bit", nullable: false),
                    TimeoutMinutes = table.Column<int>(type: "int", nullable: true),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    EffectiveFrom = table.Column<DateTime>(type: "datetime2", nullable: false),
                    EffectiveTo = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ModifiedBy = table.Column<string>(type: "nvarchar(max)", nullable: false)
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
                    FacilityAgeingLiquidityFacilityId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Name = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BucketName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    MinDays = table.Column<int>(type: "int", nullable: false),
                    MaxDays = table.Column<int>(type: "int", nullable: false),
                    FromDays = table.Column<int>(type: "int", nullable: false),
                    ToDays = table.Column<int>(type: "int", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    Count = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_AgeingBucket", x => new { x.FacilityAgeingLiquidityFacilityId, x.Id });
                    table.ForeignKey(
                        name: "FK_AgeingBucket_LiquidityFacilities_FacilityAgeingLiquidityFacilityId",
                        column: x => x.FacilityAgeingLiquidityFacilityId,
                        principalTable: "LiquidityFacilities",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "CounterpartyExposures",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    CounterpartyId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    CounterpartyName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CounterpartyType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CurrentExposure = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    PotentialExposure = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    ExposureLimit = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    UtilizationPercentage = table.Column<decimal>(type: "decimal(18,4)", precision: 18, scale: 4, nullable: false),
                    LastUpdatedUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    RiskRating = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ConnectedCounterpartyIds = table.Column<string>(type: "nvarchar(max)", nullable: false)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    DrawdownReference = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    BorrowerId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BorrowerName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CounterpartyId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CounterpartyName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DrawdownDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    RepaymentDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ExpectedRepaymentDate = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ActualRepaymentDate = table.Column<DateTime>(type: "datetime2", nullable: true),
                    LastRepaymentDate = table.Column<DateTime>(type: "datetime2", nullable: true),
                    TenorDays = table.Column<int>(type: "int", nullable: false),
                    InterestRate = table.Column<decimal>(type: "decimal(18,8)", precision: 18, scale: 8, nullable: false),
                    AccruedInterest = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    RepaidAmount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    OutstandingAmount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    Status = table.Column<int>(type: "int", nullable: false),
                    IsRepaid = table.Column<bool>(type: "bit", nullable: false),
                    RepaidAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    Purpose = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DrawnBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LinkedEntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    MaturityDate = table.Column<DateTime>(type: "datetime2", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    FacilityId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    DepositReference = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    DepositorId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DepositorName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SourceAccountId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SourceAccountName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ExternalReference = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Amount = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DepositDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ValueDate = table.Column<DateTime>(type: "datetime2", nullable: true),
                    MaturityDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    RecognitionState = table.Column<int>(type: "int", nullable: false),
                    RecognizedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RecognizedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    InterestRate = table.Column<decimal>(type: "decimal(18,8)", precision: 18, scale: 8, nullable: false),
                    AccruedInterest = table.Column<decimal>(type: "decimal(28,8)", precision: 28, scale: 8, nullable: false),
                    IsRollover = table.Column<bool>(type: "bit", nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    PreviousDepositId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ModifiedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    AlertId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    EvidenceType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EvidenceDescription = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EvidenceData = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EvidenceHash = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    FilePath = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    FileHash = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CollectedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CollectedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsPreserved = table.Column<bool>(type: "bit", nullable: false),
                    PreservedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SentinelAlertId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    AlertId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ActionType = table.Column<int>(type: "int", nullable: false),
                    ActionName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ActionDescription = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Status = table.Column<int>(type: "int", nullable: false),
                    InitiatedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CompletedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: true),
                    InitiatedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CompletedBy = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ActionResult = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ErrorMessage = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RetryCount = table.Column<int>(type: "int", nullable: false),
                    MaxRetries = table.Column<int>(type: "int", nullable: false),
                    PlaybookId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PlaybookVersion = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    InputParameters = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    OutputParameters = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SentinelAlertId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SessionId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SignatoryId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SignatoryUserId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SignatoryName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SignatoryRole = table.Column<int>(type: "int", nullable: false),
                    SignedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SignatureHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Comments = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IpAddress = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    DeviceFingerprint = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IsValid = table.Column<bool>(type: "bit", nullable: false),
                    ValidationError = table.Column<string>(type: "nvarchar(max)", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    BlockId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Sequence = table.Column<int>(type: "int", nullable: false),
                    EntryHash = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    PreviousEntryHash = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EventType = table.Column<int>(type: "int", nullable: false),
                    EntityType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EntityId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    KoreId = table.Column<string>(type: "nvarchar(450)", nullable: true),
                    ActorId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ActorName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ActorRole = table.Column<int>(type: "int", nullable: false),
                    Action = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Description = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    OldValue = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    NewValue = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    TimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IpAddress = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    UserAgent = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SessionId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CorrelationId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Metadata = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    EntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    EventType = table.Column<int>(type: "int", nullable: false),
                    TimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ActorId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ActorName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ActorRole = table.Column<int>(type: "int", nullable: false),
                    Description = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    OldValue = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    NewValue = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RecordHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PreviousRecordHash = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IpAddress = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    UserAgent = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LedgerEntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    EntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ApproverId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ApproverName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ApproverRole = table.Column<int>(type: "int", nullable: false),
                    ApprovedAtUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    Comments = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsApproved = table.Column<bool>(type: "bit", nullable: false),
                    RejectionReason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LedgerEntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    EntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    PreviousState = table.Column<int>(type: "int", nullable: false),
                    NewState = table.Column<int>(type: "int", nullable: false),
                    FromState = table.Column<int>(type: "int", nullable: false),
                    ToState = table.Column<int>(type: "int", nullable: false),
                    TimestampUtc = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ActorId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ActorName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PerformedBy = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Reason = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Comments = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    TransitionHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    LedgerEntryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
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
