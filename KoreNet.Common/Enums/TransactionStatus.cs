namespace KoreNet.Common.Enums;

/// <summary>
/// Transaction status states following the APO (Available, Pending, Outstanding) visibility pipeline
/// </summary>
public enum TransactionStatus
{
    Initiated = 0,
    Pending = 1,
    Processing = 2,
    Visible = 3,
    Dependable = 4,
    Available = 5,
    Spendable = 6,
    Posted = 7,
    SyncPending = 8,
    VisibleToCustomer = 9,
    Completed = 10,
    Failed = 11,
    Cancelled = 12,
    Reversed = 13,
    Exception = 14,
    OnHold = 15,
    FraudPending = 16,
    AmlHold = 17,
    InternalReview = 18,
    SettlementOnly = 19,
    LedgerPremerge = 20,
    TreasuryRestriction = 21
}

/// <summary>
/// Vault status states
/// </summary>
public enum VaultStatus
{
    Active = 0,
    Inactive = 1,
    Suspended = 2,
    Frozen = 3,
    PendingActivation = 4,
    PendingClosure = 5,
    Closed = 6,
    UnderReview = 7
}

/// <summary>
/// Rail types for payment processing
/// </summary>
public enum RailType
{
    SWIFT = 0,
    SEPA = 1,
    ACH = 2,
    RTGS = 3,
    Internal = 4,
    Blockchain = 5,
    Wire = 6,
    InstantPayment = 7,
    CardNetwork = 8
}

/// <summary>
/// User roles in the KoreNet ecosystem
/// </summary>
public enum KoreNetRole
{
    Admin = 0,
    Regulator = 1,
    BankOps = 2,
    Sovereign = 3,
    Operator = 4,
    Auditor = 5,
    Viewer = 6,
    SystemService = 7
}

/// <summary>
/// Jurisdiction types for regulatory compliance
/// </summary>
public enum JurisdictionType
{
    SARB = 0,
    Ithala = 1,
    Barclays = 2,
    International = 3,
    UAE = 4,
    Philippines = 5,
    HongKong = 6,
    Oman = 7,
    Singapore = 8,
    UK = 9,
    EU = 10,
    USA = 11
}

/// <summary>
/// Compliance status for regulatory checks
/// </summary>
public enum ComplianceStatus
{
    Pending = 0,
    Approved = 1,
    Rejected = 2,
    RequiresReview = 3,
    Escalated = 4,
    Expired = 5
}

/// <summary>
/// Blockchain network types
/// </summary>
public enum BlockchainNetwork
{
    Ethereum = 0,
    Bitcoin = 1,
    Polygon = 2,
    Tron = 3,
    BSC = 4,
    Avalanche = 5,
    Arbitrum = 6,
    Solana = 7,
    Ripple = 8
}
