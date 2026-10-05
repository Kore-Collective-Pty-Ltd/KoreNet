using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.API.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "fabric");

            migrationBuilder.CreateTable(
                name: "bank_deployments",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    InstitutionId = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    InstitutionName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    SwiftBic = table.Column<string>(type: "nvarchar(11)", maxLength: 11, nullable: false),
                    Country = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    Success = table.Column<bool>(type: "bit", nullable: false),
                    AccountsDeployed = table.Column<int>(type: "int", nullable: false),
                    NostrosDeployed = table.Column<int>(type: "int", nullable: false),
                    VostrosDeployed = table.Column<int>(type: "int", nullable: false),
                    SubaccountsDeployed = table.Column<int>(type: "int", nullable: false),
                    CorrespondingAccountsDeployed = table.Column<int>(type: "int", nullable: false),
                    VaultsPaired = table.Column<int>(type: "int", nullable: false),
                    CorridorsDeployed = table.Column<int>(type: "int", nullable: false),
                    TogglesConfigured = table.Column<int>(type: "int", nullable: false),
                    TreasuriesDeployed = table.Column<int>(type: "int", nullable: false),
                    LedgersDeployed = table.Column<int>(type: "int", nullable: false),
                    ParentBranchStructuresDeployed = table.Column<int>(type: "int", nullable: false),
                    FxSettlementAccountsDeployed = table.Column<int>(type: "int", nullable: false),
                    ClearingAccountsDeployed = table.Column<int>(type: "int", nullable: false),
                    SuspenseAccountsDeployed = table.Column<int>(type: "int", nullable: false),
                    PostingQueuesDeployed = table.Column<int>(type: "int", nullable: false),
                    EventBusesDeployed = table.Column<int>(type: "int", nullable: false),
                    ConnectorsDeployed = table.Column<int>(type: "int", nullable: false),
                    CreditLinesDeployed = table.Column<int>(type: "int", nullable: false),
                    LiquidityPoolsDeployed = table.Column<int>(type: "int", nullable: false),
                    PreSettlementLinksDeployed = table.Column<int>(type: "int", nullable: false),
                    UetrRailLinksDeployed = table.Column<int>(type: "int", nullable: false),
                    UvRailLinksDeployed = table.Column<int>(type: "int", nullable: false),
                    LedgerRailLinksDeployed = table.Column<int>(type: "int", nullable: false),
                    RailsActivated = table.Column<int>(type: "int", nullable: false),
                    OverlaysApplied = table.Column<int>(type: "int", nullable: false),
                    ProfileActivated = table.Column<bool>(type: "bit", nullable: false),
                    KycVerified = table.Column<bool>(type: "bit", nullable: false),
                    NormalAccountOpened = table.Column<bool>(type: "bit", nullable: false),
                    PersonalAccountOpened = table.Column<bool>(type: "bit", nullable: false),
                    CardIssued = table.Column<bool>(type: "bit", nullable: false),
                    OnlineAccessProvisioned = table.Column<bool>(type: "bit", nullable: false),
                    InfinityCorridorActive = table.Column<bool>(type: "bit", nullable: false),
                    OmegaCorridorActive = table.Column<bool>(type: "bit", nullable: false),
                    Omega777Active = table.Column<bool>(type: "bit", nullable: false),
                    AllRailsSynced = table.Column<bool>(type: "bit", nullable: false),
                    AllOverlaysApplied = table.Column<bool>(type: "bit", nullable: false),
                    AllValidationsActive = table.Column<bool>(type: "bit", nullable: false),
                    AllMessagingActive = table.Column<bool>(type: "bit", nullable: false),
                    AllComplianceActive = table.Column<bool>(type: "bit", nullable: false),
                    AfraRegistered = table.Column<bool>(type: "bit", nullable: false),
                    AcbRegistered = table.Column<bool>(type: "bit", nullable: false),
                    CentralBankRegistered = table.Column<bool>(type: "bit", nullable: false),
                    KoreNationSovereigntyRegistered = table.Column<bool>(type: "bit", nullable: false),
                    WorldBankRegistered = table.Column<bool>(type: "bit", nullable: false),
                    ImfRegistered = table.Column<bool>(type: "bit", nullable: false),
                    BisRegistered = table.Column<bool>(type: "bit", nullable: false),
                    UnRegistered = table.Column<bool>(type: "bit", nullable: false),
                    VaticanRegistered = table.Column<bool>(type: "bit", nullable: false),
                    NatoRegistered = table.Column<bool>(type: "bit", nullable: false),
                    AfraAidActive = table.Column<bool>(type: "bit", nullable: false),
                    LifeActive = table.Column<bool>(type: "bit", nullable: false),
                    ClearingHouseRegistered = table.Column<bool>(type: "bit", nullable: false),
                    KoreMeshActive = table.Column<bool>(type: "bit", nullable: false),
                    GlobalInfinityMeshActive = table.Column<bool>(type: "bit", nullable: false),
                    SatoshiActive = table.Column<bool>(type: "bit", nullable: false),
                    TelecommunicationsActive = table.Column<bool>(type: "bit", nullable: false),
                    SovereignCloudActive = table.Column<bool>(type: "bit", nullable: false),
                    AllPersonasActive = table.Column<bool>(type: "bit", nullable: false),
                    AllAgentsActive = table.Column<bool>(type: "bit", nullable: false),
                    GbccAutonomousControl = table.Column<bool>(type: "bit", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    DeploymentId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    DeployedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_deployments", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "BankConsents",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    UserId = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    ConsentId = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Provider = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    BankName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    Scope = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: true),
                    Status = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    AuthorizationUrl = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    RedirectState = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    RedirectNonce = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    AccessToken = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    RefreshToken = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    TokenExpiry = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ExpiresAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    AdditionalData = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BankConsents", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "bic_directory",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    InstitutionId = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    InstitutionName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    SwiftBic = table.Column<string>(type: "nvarchar(11)", maxLength: 11, nullable: false),
                    Country = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    Region = table.Column<string>(type: "nvarchar(5)", maxLength: 5, nullable: false),
                    PrimaryCurrency = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    PrimaryConnector = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    Corridors = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Branches = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ConnectorTypes = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AuthorizedRoles = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ProfileStatus = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    RegisteredTo = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    RegistrationNumber = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    KycStatus = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    KycLevel = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    AmlStatus = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    SanctionsScreening = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    PepScreening = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    RiskRating = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    PrincipalSignatoryName = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    PrincipalSignatoryRole = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    PrincipalSignatoryPhone = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    PrincipalSignatoryEmail = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    IsSoleSignatory = table.Column<bool>(type: "bit", nullable: false),
                    NormalAccountNumber = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    PersonalAccountNumber = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    CardNumber = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    CardType = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    CardStatus = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    OnlineAccessStatus = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    OnlineAccessUsername = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    ComplianceLevel = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    ComplianceFrameworks = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SanctionsLists = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BlockedCountries = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RiskClassification = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    EarlyEscalationEnabled = table.Column<bool>(type: "bit", nullable: false),
                    SlaPostingMaxHours = table.Column<int>(type: "int", nullable: false),
                    WeeklyLimit = table.Column<decimal>(type: "decimal(38,18)", nullable: false),
                    DailyLimit = table.Column<decimal>(type: "decimal(38,18)", nullable: false),
                    SingleTransactionLimit = table.Column<decimal>(type: "decimal(38,18)", nullable: false),
                    MultiSigThreshold = table.Column<int>(type: "int", nullable: false),
                    FxSettlementAccount = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    FxBaseCurrency = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    FxSupportedCurrencies = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SettlementWindow = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    CutoffTime = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    Timezone = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    UniversalSettlementEnabled = table.Column<bool>(type: "bit", nullable: false),
                    InfinityCorridorActive = table.Column<bool>(type: "bit", nullable: false),
                    OmegaCorridorActive = table.Column<bool>(type: "bit", nullable: false),
                    Omega777Active = table.Column<bool>(type: "bit", nullable: false),
                    CrossBorderCorridorActive = table.Column<bool>(type: "bit", nullable: false),
                    DomesticCorridorActive = table.Column<bool>(type: "bit", nullable: false),
                    FxCorridorActive = table.Column<bool>(type: "bit", nullable: false),
                    ActiveCorridorIds = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TreasuryDebitSource = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    TreasuryFallbackSource = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    OverdraftLimit = table.Column<decimal>(type: "decimal(38,18)", nullable: false),
                    VaultType = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    CardIssuanceEnabled = table.Column<bool>(type: "bit", nullable: false),
                    CardNetwork = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    CardTier = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    MobileAccessEnabled = table.Column<bool>(type: "bit", nullable: false),
                    ApiAccessEnabled = table.Column<bool>(type: "bit", nullable: false),
                    OpenBankingEnabled = table.Column<bool>(type: "bit", nullable: false),
                    Regulators = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    RegulatoryRoutingMatrix = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsoStandards = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AmlComplianceFramework = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    AmlRequirements = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EnhancedDueDiligence = table.Column<bool>(type: "bit", nullable: false),
                    TransactionMonitoringActive = table.Column<bool>(type: "bit", nullable: false),
                    SuspiciousActivityReportingActive = table.Column<bool>(type: "bit", nullable: false),
                    SwiftGpiEnabled = table.Column<bool>(type: "bit", nullable: false),
                    UetrSearchable = table.Column<bool>(type: "bit", nullable: false),
                    UetrClaimable = table.Column<bool>(type: "bit", nullable: false),
                    GpiTrackerEnabled = table.Column<bool>(type: "bit", nullable: false),
                    UetrFormat = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    OmegaIdentityActive = table.Column<bool>(type: "bit", nullable: false),
                    SovereignIdentityId = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    OmegaMandateActive = table.Column<bool>(type: "bit", nullable: false),
                    MandateVersion = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    MandateAuthority = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    OmegaTrustActive = table.Column<bool>(type: "bit", nullable: false),
                    TrustChainId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    GovernanceLayerActive = table.Column<bool>(type: "bit", nullable: false),
                    ActiveRails = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    PermanentRailSyncEnabled = table.Column<bool>(type: "bit", nullable: false),
                    SupportsSWIFT = table.Column<bool>(type: "bit", nullable: false),
                    SupportsRTGS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsSAMOS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsSASWITCH = table.Column<bool>(type: "bit", nullable: false),
                    SupportsEFT = table.Column<bool>(type: "bit", nullable: false),
                    SupportsSEPA = table.Column<bool>(type: "bit", nullable: false),
                    SupportsCHAPS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsFEDWIRE = table.Column<bool>(type: "bit", nullable: false),
                    SupportsACH = table.Column<bool>(type: "bit", nullable: false),
                    SupportsTARGET2 = table.Column<bool>(type: "bit", nullable: false),
                    SupportsFPS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsPASA = table.Column<bool>(type: "bit", nullable: false),
                    SupportsPIX = table.Column<bool>(type: "bit", nullable: false),
                    SupportsUPI = table.Column<bool>(type: "bit", nullable: false),
                    SupportsFEDNOW = table.Column<bool>(type: "bit", nullable: false),
                    SupportsCHIPS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsBACS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsCASS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsRIX = table.Column<bool>(type: "bit", nullable: false),
                    SupportsBANKGIROT = table.Column<bool>(type: "bit", nullable: false),
                    SupportsKRONOS2 = table.Column<bool>(type: "bit", nullable: false),
                    SupportsSUMCLEARING = table.Column<bool>(type: "bit", nullable: false),
                    SupportsPOPS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsIPCC = table.Column<bool>(type: "bit", nullable: false),
                    SupportsSICOI = table.Column<bool>(type: "bit", nullable: false),
                    SupportsHERMES = table.Column<bool>(type: "bit", nullable: false),
                    SupportsSORBNET2 = table.Column<bool>(type: "bit", nullable: false),
                    SupportsELIXIR = table.Column<bool>(type: "bit", nullable: false),
                    SupportsBLIK = table.Column<bool>(type: "bit", nullable: false),
                    SupportsCERTIS = table.Column<bool>(type: "bit", nullable: false),
                    SupportsVIBER = table.Column<bool>(type: "bit", nullable: false),
                    Toggles = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TogglesConfigured = table.Column<int>(type: "int", nullable: false),
                    AutomationOverrideEnabled = table.Column<bool>(type: "bit", nullable: false),
                    NarrativeSuppressionEnabled = table.Column<bool>(type: "bit", nullable: false),
                    ClearingValidationEnabled = table.Column<bool>(type: "bit", nullable: false),
                    RailValidationEnabled = table.Column<bool>(type: "bit", nullable: false),
                    LedgerValidationEnabled = table.Column<bool>(type: "bit", nullable: false),
                    ReconciliationValidationEnabled = table.Column<bool>(type: "bit", nullable: false),
                    PasaRailCrossingRequired = table.Column<bool>(type: "bit", nullable: false),
                    Iso20022Enabled = table.Column<bool>(type: "bit", nullable: false),
                    SwiftMtEnabled = table.Column<bool>(type: "bit", nullable: false),
                    EventBusEnabled = table.Column<bool>(type: "bit", nullable: false),
                    UllBroadcastEnabled = table.Column<bool>(type: "bit", nullable: false),
                    Mt199NotificationsEnabled = table.Column<bool>(type: "bit", nullable: false),
                    MessagingProtocols = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AfraRegistered = table.Column<bool>(type: "bit", nullable: false),
                    AcbRegistered = table.Column<bool>(type: "bit", nullable: false),
                    CentralBankRegistered = table.Column<bool>(type: "bit", nullable: false),
                    UnitedAfricanKingdomRegistered = table.Column<bool>(type: "bit", nullable: false),
                    KoreNationRegistered = table.Column<bool>(type: "bit", nullable: false),
                    KoreNowActive = table.Column<bool>(type: "bit", nullable: false),
                    LifeActive = table.Column<bool>(type: "bit", nullable: false),
                    ClearingHouseRegistered = table.Column<bool>(type: "bit", nullable: false),
                    WorldBankRegistered = table.Column<bool>(type: "bit", nullable: false),
                    ImfRegistered = table.Column<bool>(type: "bit", nullable: false),
                    BisRegistered = table.Column<bool>(type: "bit", nullable: false),
                    UnRegistered = table.Column<bool>(type: "bit", nullable: false),
                    VaticanRegistered = table.Column<bool>(type: "bit", nullable: false),
                    NatoRegistered = table.Column<bool>(type: "bit", nullable: false),
                    AfraAidActive = table.Column<bool>(type: "bit", nullable: false),
                    EuroclearRegistered = table.Column<bool>(type: "bit", nullable: false),
                    ClearstreamRegistered = table.Column<bool>(type: "bit", nullable: false),
                    BinanceRegistered = table.Column<bool>(type: "bit", nullable: false),
                    EuroclearParticipantId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    ClearstreamParticipantId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    RegulatoryBodiesRegistered = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    IsoRegistrations = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    KoreNationSovereigntyRegistered = table.Column<bool>(type: "bit", nullable: false),
                    SovereigntyJurisdiction = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    KoreMeshActive = table.Column<bool>(type: "bit", nullable: false),
                    GlobalMeshMassActive = table.Column<bool>(type: "bit", nullable: false),
                    KoreSatelliteNetworkActive = table.Column<bool>(type: "bit", nullable: false),
                    GlobalInfinityMeshActive = table.Column<bool>(type: "bit", nullable: false),
                    SaharaActive = table.Column<bool>(type: "bit", nullable: false),
                    SaharaSandsActive = table.Column<bool>(type: "bit", nullable: false),
                    RrrActive = table.Column<bool>(type: "bit", nullable: false),
                    AfriCommodityNexusActive = table.Column<bool>(type: "bit", nullable: false),
                    SatoshiActive = table.Column<bool>(type: "bit", nullable: false),
                    TelecommunicationsNetworkActive = table.Column<bool>(type: "bit", nullable: false),
                    ActiveClusters = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AllRegionalClustersActive = table.Column<bool>(type: "bit", nullable: false),
                    SovereignCloudActive = table.Column<bool>(type: "bit", nullable: false),
                    LaVinciActive = table.Column<bool>(type: "bit", nullable: false),
                    CodexActive = table.Column<bool>(type: "bit", nullable: false),
                    BryanPersonaActive = table.Column<bool>(type: "bit", nullable: false),
                    LaraPersonaActive = table.Column<bool>(type: "bit", nullable: false),
                    AllAgentsActive = table.Column<bool>(type: "bit", nullable: false),
                    AllOpsActive = table.Column<bool>(type: "bit", nullable: false),
                    GbccAutonomousControl = table.Column<bool>(type: "bit", nullable: false),
                    FullyActivated = table.Column<bool>(type: "bit", nullable: false),
                    FullyIntegrated = table.Column<bool>(type: "bit", nullable: false),
                    TopologyHydrated = table.Column<bool>(type: "bit", nullable: false),
                    DeploymentComplete = table.Column<bool>(type: "bit", nullable: false),
                    PreGenesisComplete = table.Column<bool>(type: "bit", nullable: false),
                    GenesisComplete = table.Column<bool>(type: "bit", nullable: false),
                    PostGenesisComplete = table.Column<bool>(type: "bit", nullable: false),
                    RemediationComplete = table.Column<bool>(type: "bit", nullable: false),
                    SweepComplete = table.Column<bool>(type: "bit", nullable: false),
                    GlobalEndStateAchieved = table.Column<bool>(type: "bit", nullable: false),
                    NotificationsSent = table.Column<bool>(type: "bit", nullable: false),
                    ActivatedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    DeployedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    HydratedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    PreGenesisCompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    GenesisCompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    PostGenesisCompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    RemediationCompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SweepCompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    GlobalEndStateAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bic_directory", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "EscrowSettlements",
                schema: "fabric",
                columns: table => new
                {
                    EscrowId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Purpose = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BeneficiaryAccountName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BeneficiaryAccountNumber = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BeneficiaryBankName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BeneficiaryRoutingNumber = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EscrowContractHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TreasuryHoldId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Uetr = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    BankInstructionReference = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ClientPortalRef = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    FinalStatus = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ErrorMessage = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    InitiatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    VaultDebitSucceeded = table.Column<bool>(type: "bit", nullable: false),
                    SwiftDispatchSucceeded = table.Column<bool>(type: "bit", nullable: false),
                    BankCreditConfirmed = table.Column<bool>(type: "bit", nullable: false),
                    TreasurySignerName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TreasurySignature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TreasurySignedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    LegalSignerName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    LegalSignature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    LegalSignedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    ComprehensivePdfPath = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EscrowSettlements", x => x.EscrowId);
                });

            migrationBuilder.CreateTable(
                name: "global_deployment_runs",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    DeploymentId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    TotalBanks = table.Column<int>(type: "int", nullable: false),
                    SuccessfulDeployments = table.Column<int>(type: "int", nullable: false),
                    FailedDeployments = table.Column<int>(type: "int", nullable: false),
                    TotalAccounts = table.Column<int>(type: "int", nullable: false),
                    TotalNostros = table.Column<int>(type: "int", nullable: false),
                    TotalVostros = table.Column<int>(type: "int", nullable: false),
                    TotalSubaccounts = table.Column<int>(type: "int", nullable: false),
                    TotalCorrespondingAccounts = table.Column<int>(type: "int", nullable: false),
                    TotalVaultsPaired = table.Column<int>(type: "int", nullable: false),
                    TotalCorridors = table.Column<int>(type: "int", nullable: false),
                    TotalToggles = table.Column<int>(type: "int", nullable: false),
                    TotalTreasuries = table.Column<int>(type: "int", nullable: false),
                    TotalLedgers = table.Column<int>(type: "int", nullable: false),
                    TotalConnectors = table.Column<int>(type: "int", nullable: false),
                    TotalCreditLines = table.Column<int>(type: "int", nullable: false),
                    TotalLiquidityPools = table.Column<int>(type: "int", nullable: false),
                    TotalUetrRailLinks = table.Column<int>(type: "int", nullable: false),
                    TotalUvRailLinks = table.Column<int>(type: "int", nullable: false),
                    TotalLedgerRailLinks = table.Column<int>(type: "int", nullable: false),
                    TotalBankProfiles = table.Column<int>(type: "int", nullable: false),
                    TotalCardsIssued = table.Column<int>(type: "int", nullable: false),
                    TotalOnlineAccessProvisioned = table.Column<int>(type: "int", nullable: false),
                    TotalKycVerified = table.Column<int>(type: "int", nullable: false),
                    TotalRailsActivated = table.Column<int>(type: "int", nullable: false),
                    TotalOverlaysApplied = table.Column<int>(type: "int", nullable: false),
                    Omega777FullyActive = table.Column<bool>(type: "bit", nullable: false),
                    InfinityFullyActive = table.Column<bool>(type: "bit", nullable: false),
                    OmegaFullyActive = table.Column<bool>(type: "bit", nullable: false),
                    AllInstitutionalRegistrationsComplete = table.Column<bool>(type: "bit", nullable: false),
                    KoreNationSovereigntyGlobal = table.Column<bool>(type: "bit", nullable: false),
                    AfraAidActive = table.Column<bool>(type: "bit", nullable: false),
                    LifeActive = table.Column<bool>(type: "bit", nullable: false),
                    ClearingHouseActive = table.Column<bool>(type: "bit", nullable: false),
                    KoreMeshActive = table.Column<bool>(type: "bit", nullable: false),
                    GlobalInfinityMeshActive = table.Column<bool>(type: "bit", nullable: false),
                    SatoshiActive = table.Column<bool>(type: "bit", nullable: false),
                    TelecommunicationsActive = table.Column<bool>(type: "bit", nullable: false),
                    SovereignCloudActive = table.Column<bool>(type: "bit", nullable: false),
                    AllPersonasActive = table.Column<bool>(type: "bit", nullable: false),
                    AllAgentsActive = table.Column<bool>(type: "bit", nullable: false),
                    GbccAutonomousControl = table.Column<bool>(type: "bit", nullable: false),
                    PreGenesisTriggered = table.Column<bool>(type: "bit", nullable: false),
                    GenesisComplete = table.Column<bool>(type: "bit", nullable: false),
                    PostGenesisComplete = table.Column<bool>(type: "bit", nullable: false),
                    RemediationComplete = table.Column<bool>(type: "bit", nullable: false),
                    SweepComplete = table.Column<bool>(type: "bit", nullable: false),
                    TopologyEndStateAchieved = table.Column<bool>(type: "bit", nullable: false),
                    NotificationsSent = table.Column<bool>(type: "bit", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    DeployedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_global_deployment_runs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "OpenBankingPayments",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    PaymentId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    Status = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    SettlementStatus = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_OpenBankingPayments", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "TransactionErrorLogs",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Context = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    EntityId = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    Operation = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    StatusCode = table.Column<int>(type: "int", nullable: true),
                    ErrorCode = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    ErrorMessage = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    PayloadHash = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    CorrelationId = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    UserEmail = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    Timestamp = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AdditionalData = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TransactionErrorLogs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "LinkedBankAccounts",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ConsentId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ProviderAccountId = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    Provider = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    Name = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    AccountNumber = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    SortCode = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    Iban = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    Currency = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: true),
                    AccountType = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    AvailableBalance = table.Column<decimal>(type: "decimal(18,2)", nullable: true),
                    BookedBalance = table.Column<decimal>(type: "decimal(18,2)", nullable: true),
                    LastRefreshedAt = table.Column<DateTime>(type: "datetime2", nullable: true),
                    SnapshotData = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LinkedBankAccounts", x => x.Id);
                    table.ForeignKey(
                        name: "FK_LinkedBankAccounts_BankConsents_ConsentId",
                        column: x => x.ConsentId,
                        principalSchema: "fabric",
                        principalTable: "BankConsents",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_Country",
                schema: "fabric",
                table: "bank_deployments",
                column: "Country");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_DeployedAt",
                schema: "fabric",
                table: "bank_deployments",
                column: "DeployedAt");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_DeploymentId",
                schema: "fabric",
                table: "bank_deployments",
                column: "DeploymentId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_InstitutionId",
                schema: "fabric",
                table: "bank_deployments",
                column: "InstitutionId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_deployments_SwiftBic",
                schema: "fabric",
                table: "bank_deployments",
                column: "SwiftBic");

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_ConsentId",
                schema: "fabric",
                table: "BankConsents",
                column: "ConsentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_Provider_Status",
                schema: "fabric",
                table: "BankConsents",
                columns: new[] { "Provider", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_RedirectState",
                schema: "fabric",
                table: "BankConsents",
                column: "RedirectState");

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_Status",
                schema: "fabric",
                table: "BankConsents",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_UserId",
                schema: "fabric",
                table: "BankConsents",
                column: "UserId");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_Country",
                schema: "fabric",
                table: "bic_directory",
                column: "Country");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_Country_Region",
                schema: "fabric",
                table: "bic_directory",
                columns: new[] { "Country", "Region" });

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_DeploymentComplete",
                schema: "fabric",
                table: "bic_directory",
                column: "DeploymentComplete");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_FullyActivated",
                schema: "fabric",
                table: "bic_directory",
                column: "FullyActivated");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_InstitutionId",
                schema: "fabric",
                table: "bic_directory",
                column: "InstitutionId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_PrimaryCurrency",
                schema: "fabric",
                table: "bic_directory",
                column: "PrimaryCurrency");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_Region",
                schema: "fabric",
                table: "bic_directory",
                column: "Region");

            migrationBuilder.CreateIndex(
                name: "IX_bic_directory_SwiftBic",
                schema: "fabric",
                table: "bic_directory",
                column: "SwiftBic",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_BankInstructionReference",
                schema: "fabric",
                table: "EscrowSettlements",
                column: "BankInstructionReference");

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_FinalStatus",
                schema: "fabric",
                table: "EscrowSettlements",
                column: "FinalStatus");

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_InitiatedAt",
                schema: "fabric",
                table: "EscrowSettlements",
                column: "InitiatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_EscrowSettlements_Uetr",
                schema: "fabric",
                table: "EscrowSettlements",
                column: "Uetr");

            migrationBuilder.CreateIndex(
                name: "IX_global_deployment_runs_DeployedAt",
                schema: "fabric",
                table: "global_deployment_runs",
                column: "DeployedAt");

            migrationBuilder.CreateIndex(
                name: "IX_global_deployment_runs_DeploymentId",
                schema: "fabric",
                table: "global_deployment_runs",
                column: "DeploymentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_LinkedBankAccounts_ConsentId",
                schema: "fabric",
                table: "LinkedBankAccounts",
                column: "ConsentId");

            migrationBuilder.CreateIndex(
                name: "IX_LinkedBankAccounts_ProviderAccountId_Provider",
                schema: "fabric",
                table: "LinkedBankAccounts",
                columns: new[] { "ProviderAccountId", "Provider" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_CreatedAt",
                schema: "fabric",
                table: "OpenBankingPayments",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_PaymentId",
                schema: "fabric",
                table: "OpenBankingPayments",
                column: "PaymentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_SettlementStatus",
                schema: "fabric",
                table: "OpenBankingPayments",
                column: "SettlementStatus");

            migrationBuilder.CreateIndex(
                name: "IX_OpenBankingPayments_Status",
                schema: "fabric",
                table: "OpenBankingPayments",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_Context_EntityId",
                schema: "fabric",
                table: "TransactionErrorLogs",
                columns: new[] { "Context", "EntityId" });

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_CorrelationId",
                schema: "fabric",
                table: "TransactionErrorLogs",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_Timestamp",
                schema: "fabric",
                table: "TransactionErrorLogs",
                column: "Timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_UserEmail",
                schema: "fabric",
                table: "TransactionErrorLogs",
                column: "UserEmail");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "bank_deployments",
                schema: "fabric");

            migrationBuilder.DropTable(
                name: "bic_directory",
                schema: "fabric");

            migrationBuilder.DropTable(
                name: "EscrowSettlements",
                schema: "fabric");

            migrationBuilder.DropTable(
                name: "global_deployment_runs",
                schema: "fabric");

            migrationBuilder.DropTable(
                name: "LinkedBankAccounts",
                schema: "fabric");

            migrationBuilder.DropTable(
                name: "OpenBankingPayments",
                schema: "fabric");

            migrationBuilder.DropTable(
                name: "TransactionErrorLogs",
                schema: "fabric");

            migrationBuilder.DropTable(
                name: "BankConsents",
                schema: "fabric");
        }
    }
}
