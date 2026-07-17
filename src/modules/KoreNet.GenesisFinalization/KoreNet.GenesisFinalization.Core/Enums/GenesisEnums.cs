namespace KoreNet.GenesisFinalization.Core.Enums;

/// <summary>
/// Overall Genesis execution status.
/// </summary>
public enum GenesisExecutionStatus
{
    NotStarted = 0,
    InProgress = 1,
    CompletedSuccess = 2,
    CompletedWithExceptions = 3,
    Failed = 4,
    RolledBack = 5
}

/// <summary>
/// Individual section execution status.
/// </summary>
public enum SectionStatus
{
    Pending = 0,
    InProgress = 1,
    Completed = 2,
    Failed = 3,
    Skipped = 4,
    RolledBack = 5
}

/// <summary>
/// Genesis sections (1-18).
/// </summary>
public enum GenesisSection
{
    InstitutionRegistration = 1,
    SignatoryAuthority = 2,
    AccountStructureProvisioning = 3,
    TreasuryStructureCreation = 4,
    VaultTopology = 5,
    CorrespondentCorridorCreation = 6,
    ToggleControlSystem = 7,
    VaultHydration = 8,
    TreasuryLiquidityRouting = 9,
    CorridorActivation = 10,
    GlobalVaultTopologyUpdate = 11,
    PaymentRemediation = 12,
    GenesisLedgerReconciliation = 13,
    GlobalLedgerMerge = 14,
    PermanentLedgerSync = 15,
    GlobalTopologyGraphUpdate = 16,
    ReadinessValidation = 17,
    FinalReport = 18
}

/// <summary>
/// Institution type classification.
/// </summary>
public enum InstitutionType
{
    AssetManager = 0,
    InvestmentInstitution = 1,
    Bank = 2,
    Correspondent = 3,
    CustodianBank = 4
}

/// <summary>
/// Account class types for Stanlib topology.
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
    LiquidityStaging = 9
}

/// <summary>
/// Supported currencies.
/// </summary>
public enum CurrencyCode
{
    ZAR = 0,
    USD = 1,
    EUR = 2,
    USDT = 3,
    ETH = 4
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
/// Vault identifiers for Stanlib.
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
/// Vault capability types.
/// </summary>
public enum VaultCapability
{
    HierarchicalStructure = 0,
    MultiCurrencySupport = 1,
    AccountPairing = 2,
    LiquidityRouting = 3,
    TreasuryIntegration = 4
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
/// Payment rail types.
/// </summary>
public enum PaymentRailType
{
    SwiftMT103 = 0,
    SwiftMT910 = 1,
    ISO20022Pacs008 = 2,
    RTGS = 3
}

/// <summary>
/// Toggle identifiers for Stanlib operations.
/// </summary>
public enum StanlibToggle
{
    OnboardingActive = 0,
    AccountCreation = 1,
    TreasuryActive = 2,
    VaultActive = 3,
    CorridorsActive = 4,
    SettlementEnabled = 5,
    LiquidityRouting = 6,
    ReconEnabled = 7,
    GoLive = 8
}

/// <summary>
/// Liquidity route direction.
/// </summary>
public enum LiquidityRouteDirection
{
    TreasuryToVault = 0,
    VaultToCorridor = 1,
    CorridorToSettlement = 2,
    SettlementToTreasury = 3
}

/// <summary>
/// Ledger type for merge operations.
/// </summary>
public enum LedgerType
{
    Treasury = 0,
    Vault = 1,
    Settlement = 2,
    Correspondent = 3,
    Liquidity = 4,
    Suspense = 5
}

/// <summary>
/// Ledger merge status.
/// </summary>
public enum LedgerMergeStatus
{
    Pending = 0,
    DetectingDuplicates = 1,
    NormalizingNames = 2,
    MergingHierarchies = 3,
    ReconcilingBalances = 4,
    Committing = 5,
    Completed = 6,
    Failed = 7,
    RolledBack = 8
}

/// <summary>
/// Ledger sync status.
/// </summary>
public enum LedgerSyncStatus
{
    Pending = 0,
    UpdatingIndex = 1,
    PropagatingState = 2,
    ValidatingChecksum = 3,
    ConfirmingParity = 4,
    Completed = 5,
    Failed = 6
}

/// <summary>
/// Topology graph types.
/// </summary>
public enum TopologyGraphType
{
    Bank = 0,
    Vault = 1,
    Treasury = 2,
    Corridor = 3,
    Liquidity = 4,
    Account = 5
}

/// <summary>
/// Readiness state for final validation.
/// </summary>
public enum FinalReadinessState
{
    NotReady = 0,
    ReadyWithExceptions = 1,
    FullyReady = 2
}

/// <summary>
/// Authority scope for signatories.
/// </summary>
public enum AuthorityScope
{
    TreasuryOperations = 0,
    VaultAuthorization = 1,
    CorridorActivation = 2,
    SettlementApproval = 3,
    LiquidityRouting = 4
}

/// <summary>
/// Remediation task status for payment remediation.
/// </summary>
public enum RemediationTaskStatus
{
    Detected = 0,
    Queued = 1,
    InProgress = 2,
    Resolved = 3,
    Escalated = 4
}

/// <summary>
/// Payment anomaly type.
/// </summary>
public enum PaymentAnomalyType
{
    StuckPayment = 0,
    MirrorLedgerEntry = 1,
    UnmatchedSettlement = 2,
    ForcedReconciliation = 3
}
