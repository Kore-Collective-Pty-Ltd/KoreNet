namespace KoreNet.PreGenesisReadiness.Core.Enums;

/// <summary>
/// Overall readiness classification for a domain or the entire system.
/// </summary>
public enum ReadinessClassification
{
    NotReady = 0,
    ReadyWithMajorExceptions = 1,
    ReadyWithControlledExceptions = 2,
    ReadyForGenesis = 3
}

/// <summary>
/// Individual check result status.
/// </summary>
public enum CheckStatus
{
    Passed = 0,
    Warning = 1,
    Failed = 2,
    Skipped = 3,
    Error = 4
}

/// <summary>
/// Severity of a remediation item.
/// </summary>
public enum RemediationSeverity
{
    Info = 0,
    Low = 1,
    Medium = 2,
    High = 3,
    Critical = 4
}

/// <summary>
/// All 22 readiness domains.
/// </summary>
public enum ReadinessDomain
{
    InstitutionOnboarding = 1,
    SignatoryAuthority = 2,
    AccountIssuance = 3,
    AccountNumberRegistration = 4,
    TreasuryTopology = 5,
    VaultTopology = 6,
    VaultHydration = 7,
    CorridorReadiness = 8,
    CorrespondentLinkage = 9,
    ToggleDependency = 10,
    LedgerIntegrity = 11,
    LedgerMergePrecondition = 12,
    ReconciliationReadiness = 13,
    PaymentRemediation = 14,
    ApiReadiness = 15,
    BackgroundWorkerReadiness = 16,
    PostgreSqlReadiness = 17,
    AzureInfrastructure = 18,
    KeyVaultSecretReadiness = 19,
    TelemetryObservability = 20,
    SecurityAccessControl = 21,
    GoLiveControl = 22
}

/// <summary>
/// Vault readiness state.
/// </summary>
public enum VaultReadinessState
{
    Ready = 0,
    ReadyWithWarnings = 1,
    Blocked = 2,
    NotConfigured = 3
}

/// <summary>
/// Account number registration status.
/// </summary>
public enum AccountNumberStatus
{
    ReadyIssued = 0,
    ReadyPendingIssuance = 1,
    NotReadyNoRetrievalPath = 2,
    BlockedValidationIncomplete = 3
}

/// <summary>
/// Ledger readiness state.
/// </summary>
public enum LedgerReadinessState
{
    ReadyForMerge = 0,
    ReadyWithRemediation = 1,
    BlockedBySchema = 2,
    BlockedByOwnership = 3,
    BlockedByBalanceIntegrity = 4
}

/// <summary>
/// Account class types required for Stanlib.
/// </summary>
public enum AccountClass
{
    MasterOperating = 0,
    TreasuryControl = 1,
    ReserveLiquidity = 2,
    Settlement = 3,
    CorrespondentClearing = 4,
    VaultMirror = 5,
    Escrow = 6,
    Suspense = 7,
    Fee = 8,
    LiquidityStaging = 9,
    BridgeAccount = 10,
    ReconciliationHolding = 11
}

/// <summary>
/// Treasury desk types.
/// </summary>
public enum TreasuryDesk
{
    Liquidity = 0,
    Settlement = 1,
    Reserve = 2,
    Investment = 3
}

/// <summary>
/// Required vault identifiers.
/// </summary>
public enum StanlibVault
{
    ReserveVault = 0,
    TreasuryVault = 1,
    SettlementVault = 2,
    CryptoVault = 3,
    EscrowVault = 4
}

/// <summary>
/// Correspondent institutions for corridors.
/// </summary>
public enum CorrespondentInstitution
{
    FNB = 0,
    ABSA = 1,
    StandardBank = 2,
    DeutscheBank = 3,
    Barclays = 4,
    HSBC = 5
}

/// <summary>
/// Payment rail types for corridor validation.
/// </summary>
public enum PaymentRailType
{
    SwiftMT103 = 0,
    SwiftMT910 = 1,
    ISO20022Pacs008 = 2,
    RTGS = 3
}

/// <summary>
/// Report type identifiers.
/// </summary>
public enum ReadinessReportType
{
    ExecutiveSummary = 0,
    TechnicalReadiness = 1,
    StanlibOnboarding = 2,
    TreasuryAndVault = 3,
    CorridorAndCorrespondent = 4,
    LedgerMergePrecondition = 5,
    PostgreSqlAndAzure = 6,
    RemediationRegister = 7,
    GenesisGoNoGo = 8
}

/// <summary>
/// Toggle scope environment.
/// </summary>
public enum ToggleEnvironmentScope
{
    Development = 0,
    Staging = 1,
    Production = 2,
    All = 3
}
