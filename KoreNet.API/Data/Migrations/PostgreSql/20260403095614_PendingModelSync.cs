using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace KoreNet.API.Data.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class PendingModelSync : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "bank_deployments",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    InstitutionId = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    InstitutionName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    SwiftBic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    Country = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Success = table.Column<bool>(type: "boolean", nullable: false),
                    AccountsDeployed = table.Column<int>(type: "integer", nullable: false),
                    NostrosDeployed = table.Column<int>(type: "integer", nullable: false),
                    VostrosDeployed = table.Column<int>(type: "integer", nullable: false),
                    SubaccountsDeployed = table.Column<int>(type: "integer", nullable: false),
                    CorrespondingAccountsDeployed = table.Column<int>(type: "integer", nullable: false),
                    VaultsPaired = table.Column<int>(type: "integer", nullable: false),
                    CorridorsDeployed = table.Column<int>(type: "integer", nullable: false),
                    TogglesConfigured = table.Column<int>(type: "integer", nullable: false),
                    TreasuriesDeployed = table.Column<int>(type: "integer", nullable: false),
                    LedgersDeployed = table.Column<int>(type: "integer", nullable: false),
                    ParentBranchStructuresDeployed = table.Column<int>(type: "integer", nullable: false),
                    FxSettlementAccountsDeployed = table.Column<int>(type: "integer", nullable: false),
                    ClearingAccountsDeployed = table.Column<int>(type: "integer", nullable: false),
                    SuspenseAccountsDeployed = table.Column<int>(type: "integer", nullable: false),
                    PostingQueuesDeployed = table.Column<int>(type: "integer", nullable: false),
                    EventBusesDeployed = table.Column<int>(type: "integer", nullable: false),
                    ConnectorsDeployed = table.Column<int>(type: "integer", nullable: false),
                    CreditLinesDeployed = table.Column<int>(type: "integer", nullable: false),
                    LiquidityPoolsDeployed = table.Column<int>(type: "integer", nullable: false),
                    PreSettlementLinksDeployed = table.Column<int>(type: "integer", nullable: false),
                    UetrRailLinksDeployed = table.Column<int>(type: "integer", nullable: false),
                    UvRailLinksDeployed = table.Column<int>(type: "integer", nullable: false),
                    LedgerRailLinksDeployed = table.Column<int>(type: "integer", nullable: false),
                    RailsActivated = table.Column<int>(type: "integer", nullable: false),
                    OverlaysApplied = table.Column<int>(type: "integer", nullable: false),
                    ProfileActivated = table.Column<bool>(type: "boolean", nullable: false),
                    KycVerified = table.Column<bool>(type: "boolean", nullable: false),
                    NormalAccountOpened = table.Column<bool>(type: "boolean", nullable: false),
                    PersonalAccountOpened = table.Column<bool>(type: "boolean", nullable: false),
                    CardIssued = table.Column<bool>(type: "boolean", nullable: false),
                    OnlineAccessProvisioned = table.Column<bool>(type: "boolean", nullable: false),
                    InfinityCorridorActive = table.Column<bool>(type: "boolean", nullable: false),
                    OmegaCorridorActive = table.Column<bool>(type: "boolean", nullable: false),
                    Omega777Active = table.Column<bool>(type: "boolean", nullable: false),
                    AllRailsSynced = table.Column<bool>(type: "boolean", nullable: false),
                    AllOverlaysApplied = table.Column<bool>(type: "boolean", nullable: false),
                    AllValidationsActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllMessagingActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllComplianceActive = table.Column<bool>(type: "boolean", nullable: false),
                    AfraRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    AcbRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    CentralBankRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    KoreNationSovereigntyRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    WorldBankRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    ImfRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    BisRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    UnRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    VaticanRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    NatoRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    AfraAidActive = table.Column<bool>(type: "boolean", nullable: false),
                    LifeActive = table.Column<bool>(type: "boolean", nullable: false),
                    ClearingHouseRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    KoreMeshActive = table.Column<bool>(type: "boolean", nullable: false),
                    GlobalInfinityMeshActive = table.Column<bool>(type: "boolean", nullable: false),
                    SatoshiActive = table.Column<bool>(type: "boolean", nullable: false),
                    TelecommunicationsActive = table.Column<bool>(type: "boolean", nullable: false),
                    SovereignCloudActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllPersonasActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllAgentsActive = table.Column<bool>(type: "boolean", nullable: false),
                    GbccAutonomousControl = table.Column<bool>(type: "boolean", nullable: false),
                    LickSignature = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    DeploymentId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    DeployedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_deployments", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "bic_directory",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    InstitutionId = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    InstitutionName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    SwiftBic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    Country = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Region = table.Column<string>(type: "character varying(5)", maxLength: 5, nullable: false),
                    PrimaryCurrency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    PrimaryConnector = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Corridors = table.Column<string>(type: "jsonb", nullable: false),
                    Branches = table.Column<string>(type: "jsonb", nullable: false),
                    ConnectorTypes = table.Column<string>(type: "jsonb", nullable: false),
                    AuthorizedRoles = table.Column<string>(type: "jsonb", nullable: false),
                    ProfileStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    RegisteredTo = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    RegistrationNumber = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    KycStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    KycLevel = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AmlStatus = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    SanctionsScreening = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    PepScreening = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    RiskRating = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    PrincipalSignatoryName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    PrincipalSignatoryRole = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    PrincipalSignatoryPhone = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    PrincipalSignatoryEmail = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    IsSoleSignatory = table.Column<bool>(type: "boolean", nullable: false),
                    NormalAccountNumber = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    PersonalAccountNumber = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    CardNumber = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    CardType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    CardStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    OnlineAccessStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    OnlineAccessUsername = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ComplianceLevel = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    ComplianceFrameworks = table.Column<string>(type: "jsonb", nullable: false),
                    SanctionsLists = table.Column<string>(type: "jsonb", nullable: false),
                    BlockedCountries = table.Column<string>(type: "jsonb", nullable: false),
                    RiskClassification = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    EarlyEscalationEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    SlaPostingMaxHours = table.Column<int>(type: "integer", nullable: false),
                    WeeklyLimit = table.Column<decimal>(type: "numeric", nullable: false),
                    DailyLimit = table.Column<decimal>(type: "numeric", nullable: false),
                    SingleTransactionLimit = table.Column<decimal>(type: "numeric", nullable: false),
                    MultiSigThreshold = table.Column<int>(type: "integer", nullable: false),
                    FxSettlementAccount = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    FxBaseCurrency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    FxSupportedCurrencies = table.Column<string>(type: "jsonb", nullable: false),
                    SettlementWindow = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    CutoffTime = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    Timezone = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    UniversalSettlementEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    InfinityCorridorActive = table.Column<bool>(type: "boolean", nullable: false),
                    OmegaCorridorActive = table.Column<bool>(type: "boolean", nullable: false),
                    Omega777Active = table.Column<bool>(type: "boolean", nullable: false),
                    CrossBorderCorridorActive = table.Column<bool>(type: "boolean", nullable: false),
                    DomesticCorridorActive = table.Column<bool>(type: "boolean", nullable: false),
                    FxCorridorActive = table.Column<bool>(type: "boolean", nullable: false),
                    ActiveCorridorIds = table.Column<string>(type: "jsonb", nullable: false),
                    TreasuryDebitSource = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TreasuryFallbackSource = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    OverdraftLimit = table.Column<decimal>(type: "numeric", nullable: false),
                    VaultType = table.Column<string>(type: "character varying(30)", maxLength: 30, nullable: false),
                    CardIssuanceEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    CardNetwork = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    CardTier = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    MobileAccessEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    ApiAccessEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    OpenBankingEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    Regulators = table.Column<string>(type: "jsonb", nullable: false),
                    RegulatoryRoutingMatrix = table.Column<string>(type: "jsonb", nullable: false),
                    IsoStandards = table.Column<string>(type: "jsonb", nullable: false),
                    AmlComplianceFramework = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AmlRequirements = table.Column<string>(type: "jsonb", nullable: false),
                    EnhancedDueDiligence = table.Column<bool>(type: "boolean", nullable: false),
                    TransactionMonitoringActive = table.Column<bool>(type: "boolean", nullable: false),
                    SuspiciousActivityReportingActive = table.Column<bool>(type: "boolean", nullable: false),
                    SwiftGpiEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    UetrSearchable = table.Column<bool>(type: "boolean", nullable: false),
                    UetrClaimable = table.Column<bool>(type: "boolean", nullable: false),
                    GpiTrackerEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    UetrFormat = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    OmegaIdentityActive = table.Column<bool>(type: "boolean", nullable: false),
                    SovereignIdentityId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    OmegaMandateActive = table.Column<bool>(type: "boolean", nullable: false),
                    MandateVersion = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    MandateAuthority = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    OmegaTrustActive = table.Column<bool>(type: "boolean", nullable: false),
                    TrustChainId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    GovernanceLayerActive = table.Column<bool>(type: "boolean", nullable: false),
                    ActiveRails = table.Column<string>(type: "jsonb", nullable: false),
                    PermanentRailSyncEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsSWIFT = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsRTGS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsSAMOS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsSASWITCH = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsEFT = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsSEPA = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsCHAPS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsFEDWIRE = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsACH = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsTARGET2 = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsFPS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsPASA = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsPIX = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsUPI = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsFEDNOW = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsCHIPS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsBACS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsCASS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsRIX = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsBANKGIROT = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsKRONOS2 = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsSUMCLEARING = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsPOPS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsIPCC = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsSICOI = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsHERMES = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsSORBNET2 = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsELIXIR = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsBLIK = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsCERTIS = table.Column<bool>(type: "boolean", nullable: false),
                    SupportsVIBER = table.Column<bool>(type: "boolean", nullable: false),
                    Toggles = table.Column<string>(type: "jsonb", nullable: false),
                    TogglesConfigured = table.Column<int>(type: "integer", nullable: false),
                    AutomationOverrideEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    NarrativeSuppressionEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    ClearingValidationEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    RailValidationEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    LedgerValidationEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    ReconciliationValidationEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    PasaRailCrossingRequired = table.Column<bool>(type: "boolean", nullable: false),
                    Iso20022Enabled = table.Column<bool>(type: "boolean", nullable: false),
                    SwiftMtEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    EventBusEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    UllBroadcastEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    Mt199NotificationsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    MessagingProtocols = table.Column<string>(type: "jsonb", nullable: false),
                    AfraRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    AcbRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    CentralBankRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    UnitedAfricanKingdomRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    KoreNationRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    KoreNowActive = table.Column<bool>(type: "boolean", nullable: false),
                    LifeActive = table.Column<bool>(type: "boolean", nullable: false),
                    ClearingHouseRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    WorldBankRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    ImfRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    BisRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    UnRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    VaticanRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    NatoRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    AfraAidActive = table.Column<bool>(type: "boolean", nullable: false),
                    EuroclearRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    ClearstreamRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    BinanceRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    EuroclearParticipantId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    ClearstreamParticipantId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    RegulatoryBodiesRegistered = table.Column<string>(type: "jsonb", nullable: false),
                    IsoRegistrations = table.Column<string>(type: "jsonb", nullable: false),
                    KoreNationSovereigntyRegistered = table.Column<bool>(type: "boolean", nullable: false),
                    SovereigntyJurisdiction = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    KoreMeshActive = table.Column<bool>(type: "boolean", nullable: false),
                    GlobalMeshMassActive = table.Column<bool>(type: "boolean", nullable: false),
                    KoreSatelliteNetworkActive = table.Column<bool>(type: "boolean", nullable: false),
                    GlobalInfinityMeshActive = table.Column<bool>(type: "boolean", nullable: false),
                    SaharaActive = table.Column<bool>(type: "boolean", nullable: false),
                    SaharaSandsActive = table.Column<bool>(type: "boolean", nullable: false),
                    RrrActive = table.Column<bool>(type: "boolean", nullable: false),
                    AfriCommodityNexusActive = table.Column<bool>(type: "boolean", nullable: false),
                    SatoshiActive = table.Column<bool>(type: "boolean", nullable: false),
                    TelecommunicationsNetworkActive = table.Column<bool>(type: "boolean", nullable: false),
                    ActiveClusters = table.Column<string>(type: "jsonb", nullable: false),
                    AllRegionalClustersActive = table.Column<bool>(type: "boolean", nullable: false),
                    SovereignCloudActive = table.Column<bool>(type: "boolean", nullable: false),
                    LaVinciActive = table.Column<bool>(type: "boolean", nullable: false),
                    CodexActive = table.Column<bool>(type: "boolean", nullable: false),
                    BryanPersonaActive = table.Column<bool>(type: "boolean", nullable: false),
                    LaraPersonaActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllAgentsActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllOpsActive = table.Column<bool>(type: "boolean", nullable: false),
                    GbccAutonomousControl = table.Column<bool>(type: "boolean", nullable: false),
                    FullyActivated = table.Column<bool>(type: "boolean", nullable: false),
                    FullyIntegrated = table.Column<bool>(type: "boolean", nullable: false),
                    TopologyHydrated = table.Column<bool>(type: "boolean", nullable: false),
                    DeploymentComplete = table.Column<bool>(type: "boolean", nullable: false),
                    PreGenesisComplete = table.Column<bool>(type: "boolean", nullable: false),
                    GenesisComplete = table.Column<bool>(type: "boolean", nullable: false),
                    PostGenesisComplete = table.Column<bool>(type: "boolean", nullable: false),
                    RemediationComplete = table.Column<bool>(type: "boolean", nullable: false),
                    SweepComplete = table.Column<bool>(type: "boolean", nullable: false),
                    GlobalEndStateAchieved = table.Column<bool>(type: "boolean", nullable: false),
                    NotificationsSent = table.Column<bool>(type: "boolean", nullable: false),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DeployedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    HydratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PreGenesisCompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    GenesisCompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    PostGenesisCompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RemediationCompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SweepCompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    GlobalEndStateAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bic_directory", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "global_deployment_runs",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    DeploymentId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    TotalBanks = table.Column<int>(type: "integer", nullable: false),
                    SuccessfulDeployments = table.Column<int>(type: "integer", nullable: false),
                    FailedDeployments = table.Column<int>(type: "integer", nullable: false),
                    TotalAccounts = table.Column<int>(type: "integer", nullable: false),
                    TotalNostros = table.Column<int>(type: "integer", nullable: false),
                    TotalVostros = table.Column<int>(type: "integer", nullable: false),
                    TotalSubaccounts = table.Column<int>(type: "integer", nullable: false),
                    TotalCorrespondingAccounts = table.Column<int>(type: "integer", nullable: false),
                    TotalVaultsPaired = table.Column<int>(type: "integer", nullable: false),
                    TotalCorridors = table.Column<int>(type: "integer", nullable: false),
                    TotalToggles = table.Column<int>(type: "integer", nullable: false),
                    TotalTreasuries = table.Column<int>(type: "integer", nullable: false),
                    TotalLedgers = table.Column<int>(type: "integer", nullable: false),
                    TotalConnectors = table.Column<int>(type: "integer", nullable: false),
                    TotalCreditLines = table.Column<int>(type: "integer", nullable: false),
                    TotalLiquidityPools = table.Column<int>(type: "integer", nullable: false),
                    TotalUetrRailLinks = table.Column<int>(type: "integer", nullable: false),
                    TotalUvRailLinks = table.Column<int>(type: "integer", nullable: false),
                    TotalLedgerRailLinks = table.Column<int>(type: "integer", nullable: false),
                    TotalBankProfiles = table.Column<int>(type: "integer", nullable: false),
                    TotalCardsIssued = table.Column<int>(type: "integer", nullable: false),
                    TotalOnlineAccessProvisioned = table.Column<int>(type: "integer", nullable: false),
                    TotalKycVerified = table.Column<int>(type: "integer", nullable: false),
                    TotalRailsActivated = table.Column<int>(type: "integer", nullable: false),
                    TotalOverlaysApplied = table.Column<int>(type: "integer", nullable: false),
                    Omega777FullyActive = table.Column<bool>(type: "boolean", nullable: false),
                    InfinityFullyActive = table.Column<bool>(type: "boolean", nullable: false),
                    OmegaFullyActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllInstitutionalRegistrationsComplete = table.Column<bool>(type: "boolean", nullable: false),
                    KoreNationSovereigntyGlobal = table.Column<bool>(type: "boolean", nullable: false),
                    AfraAidActive = table.Column<bool>(type: "boolean", nullable: false),
                    LifeActive = table.Column<bool>(type: "boolean", nullable: false),
                    ClearingHouseActive = table.Column<bool>(type: "boolean", nullable: false),
                    KoreMeshActive = table.Column<bool>(type: "boolean", nullable: false),
                    GlobalInfinityMeshActive = table.Column<bool>(type: "boolean", nullable: false),
                    SatoshiActive = table.Column<bool>(type: "boolean", nullable: false),
                    TelecommunicationsActive = table.Column<bool>(type: "boolean", nullable: false),
                    SovereignCloudActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllPersonasActive = table.Column<bool>(type: "boolean", nullable: false),
                    AllAgentsActive = table.Column<bool>(type: "boolean", nullable: false),
                    GbccAutonomousControl = table.Column<bool>(type: "boolean", nullable: false),
                    PreGenesisTriggered = table.Column<bool>(type: "boolean", nullable: false),
                    GenesisComplete = table.Column<bool>(type: "boolean", nullable: false),
                    PostGenesisComplete = table.Column<bool>(type: "boolean", nullable: false),
                    RemediationComplete = table.Column<bool>(type: "boolean", nullable: false),
                    SweepComplete = table.Column<bool>(type: "boolean", nullable: false),
                    TopologyEndStateAchieved = table.Column<bool>(type: "boolean", nullable: false),
                    NotificationsSent = table.Column<bool>(type: "boolean", nullable: false),
                    LickSignature = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    DeployedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_global_deployment_runs", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_Country",
                table: "bank_deployments",
                column: "Country");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_DeployedAt",
                table: "bank_deployments",
                column: "DeployedAt");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_DeploymentId",
                table: "bank_deployments",
                column: "DeploymentId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_InstitutionId",
                table: "bank_deployments",
                column: "InstitutionId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_SwiftBic",
                table: "bank_deployments",
                column: "SwiftBic");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_Country",
                table: "bic_directory",
                column: "Country");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_Country_Region",
                table: "bic_directory",
                columns: new[] { "Country", "Region" });

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_DeploymentComplete",
                table: "bic_directory",
                column: "DeploymentComplete");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_FullyActivated",
                table: "bic_directory",
                column: "FullyActivated");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_InstitutionId",
                table: "bic_directory",
                column: "InstitutionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_PrimaryCurrency",
                table: "bic_directory",
                column: "PrimaryCurrency");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_Region",
                table: "bic_directory",
                column: "Region");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_SwiftBic",
                table: "bic_directory",
                column: "SwiftBic",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_global_deployment_runs_DeployedAt",
                table: "global_deployment_runs",
                column: "DeployedAt");

            migrationBuilder.CreateIndex(
                name: "IX_global_deployment_runs_DeploymentId",
                table: "global_deployment_runs",
                column: "DeploymentId",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "bank_deployments");

            migrationBuilder.DropTable(
                name: "bic_directory");

            migrationBuilder.DropTable(
                name: "global_deployment_runs");
        }
    }
}
