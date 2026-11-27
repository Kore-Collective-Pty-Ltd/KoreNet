namespace KoreNet.TransactionGate.Holds;

/// <summary>
/// Hold types on a Kore-originated transfer, per KORE-TRANSFER-HOLD-MANAGEMENT-V2.
/// Internal operational holds may auto-clear once their underlying condition resolves;
/// protected holds never auto-clear and require cause resolution plus a recorded approval.
/// </summary>
public enum TransferHoldType
{
    // --- Internal operational holds (automatic_clear: true) ---

    /// <summary>Stale processing state left behind by an interrupted pipeline run.</summary>
    StaleProcessingHold = 0,

    /// <summary>Ledger reconciliation still pending.</summary>
    ReconciliationPending = 1,

    /// <summary>Payment route selection or availability still pending.</summary>
    RoutingPending = 2,

    /// <summary>Beneficiary/recipient detail correction still pending.</summary>
    RecipientCorrectionPending = 3,

    /// <summary>Designated account approval still pending.</summary>
    DesignatedAccountApprovalPending = 4,

    /// <summary>Funding confirmation still pending.</summary>
    FundingConfirmationPending = 5,

    /// <summary>Transient provider-side error.</summary>
    TemporaryProviderError = 6,

    /// <summary>Scheduled retry after a recoverable failure.</summary>
    RetryPending = 7,

    /// <summary>Waiting on an expected provider webhook.</summary>
    WebhookPending = 8,

    // --- Protected holds (automatic_clear: false) ---

    /// <summary>Sanctions screening hit or review.</summary>
    SanctionsHold = 100,

    /// <summary>AML review.</summary>
    AmlHold = 101,

    /// <summary>Fraud review.</summary>
    FraudHold = 102,

    /// <summary>Court order / legal instruction.</summary>
    LegalHold = 103,

    /// <summary>Account ownership dispute or verification.</summary>
    AccountOwnershipHold = 104,

    /// <summary>Beneficiary has not been verified.</summary>
    UnverifiedBeneficiary = 105,

    /// <summary>Designated account has not been approved.</summary>
    UnapprovedDesignatedAccount = 106,

    /// <summary>Insufficient available funds.</summary>
    InsufficientFunds = 107,

    /// <summary>Duplicate payment detected.</summary>
    DuplicatePayment = 108,

    /// <summary>Account frozen.</summary>
    FrozenAccount = 109
}

/// <summary>Classification of a hold per the hold-management policy.</summary>
public enum TransferHoldClassification
{
    /// <summary>Internal operational hold — auto-clears once its condition resolves.</summary>
    InternalOperational = 0,

    /// <summary>Protected hold — never auto-clears; requires cause resolution and recorded approval.</summary>
    Protected = 1
}

/// <summary>Lifecycle state of a transfer hold.</summary>
public enum TransferHoldState
{
    /// <summary>Hold is active and blocking the transfer.</summary>
    Active = 0,

    /// <summary>Internal operational hold cleared and the transfer resumed.</summary>
    Cleared = 1,

    /// <summary>Protected hold released after cause resolution and recorded approval.</summary>
    Released = 2,

    /// <summary>Transfer stopped — e.g. destination changed after approval; approval invalidated.</summary>
    Stopped = 3
}

public static class TransferHoldTypeExtensions
{
    /// <summary>Classify a hold type per the policy's internal_operational_holds / protected_holds lists.</summary>
    public static TransferHoldClassification Classify(this TransferHoldType type) => type switch
    {
        TransferHoldType.StaleProcessingHold or
        TransferHoldType.ReconciliationPending or
        TransferHoldType.RoutingPending or
        TransferHoldType.RecipientCorrectionPending or
        TransferHoldType.DesignatedAccountApprovalPending or
        TransferHoldType.FundingConfirmationPending or
        TransferHoldType.TemporaryProviderError or
        TransferHoldType.RetryPending or
        TransferHoldType.WebhookPending => TransferHoldClassification.InternalOperational,
        _ => TransferHoldClassification.Protected
    };

    /// <summary>True when the hold type is in protected_holds and must never auto-clear.</summary>
    public static bool IsProtected(this TransferHoldType type) =>
        type.Classify() == TransferHoldClassification.Protected;
}
