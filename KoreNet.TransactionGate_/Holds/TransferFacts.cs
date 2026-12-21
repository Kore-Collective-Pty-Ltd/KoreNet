namespace KoreNet.TransactionGate.Holds;

/// <summary>
/// Reconciliation checks required before a released transfer may be closed,
/// per the policy's reconciliation.checks list.
/// </summary>
public enum ReconciliationCheck
{
    KorePaymentIdMatched = 0,
    CorrelationIdMatched = 1,
    BeneficiaryMatched = 2,
    DesignatedAccountMatched = 3,
    AuthorizedAmountMatched = 4,
    CurrencyMatched = 5,
    ProviderReferenceCaptured = 6,
    KoreLedgerPostingMatched = 7
}

/// <summary>
/// Point-in-time fact snapshot about a held transfer, supplied by the host via
/// <see cref="ITransferFactsProvider"/>. The hold manager evaluates the policy's
/// clear_when, resume_rule and posting_rule conditions against these facts —
/// it never trusts stored state without revalidation.
/// </summary>
public sealed class TransferFacts
{
    /// <summary>Kore payment/transfer identifier.</summary>
    public string TransferId { get; set; } = string.Empty;

    /// <summary>Distributed tracing correlation identifier.</summary>
    public string CorrelationId { get; set; } = string.Empty;

    // --- clear_when facts ---

    /// <summary>The condition that caused the hold no longer holds.</summary>
    public bool UnderlyingConditionResolved { get; set; }

    /// <summary>Beneficiary is verified.</summary>
    public bool BeneficiaryVerified { get; set; }

    /// <summary>The designated destination account is approved.</summary>
    public bool DesignatedAccountApproved { get; set; }

    /// <summary>Available funds confirmed (SUFFICIENT_AVAILABLE_FUNDS / AVAILABLE_FUNDS_CONFIRMED).</summary>
    public bool AvailableFundsConfirmed { get; set; }

    /// <summary>Ledger is reconciled for this transfer.</summary>
    public bool LedgerReconciled { get; set; }

    /// <summary>A payment route is available for this transfer.</summary>
    public bool PaymentRouteAvailable { get; set; }

    /// <summary>No duplicate payment exists for this transfer.</summary>
    public bool NoDuplicatePayment { get; set; }

    /// <summary>Provider state allows processing (for provider-error/retry/webhook holds).</summary>
    public bool ProviderStateAllowsProcessing { get; set; }

    // --- resume_rule-only facts ---

    /// <summary>
    /// Destination is locked to the approved designated account — the current
    /// destination has not changed since approval.
    /// </summary>
    public bool DestinationLocked { get; set; }

    /// <summary>All approvals required for the transfer are complete.</summary>
    public bool RequiredApprovalsComplete { get; set; }

    /// <summary>
    /// Protected hold types still active on this transfer (excluding the hold
    /// currently being revalidated). Non-empty means NO_PROTECTED_HOLD fails.
    /// </summary>
    public IReadOnlyCollection<TransferHoldType> OtherActiveProtectedHoldTypes { get; set; } =
        Array.Empty<TransferHoldType>();

    // --- protected-hold release facts ---

    /// <summary>The cause of the protected hold has been resolved.</summary>
    public bool ProtectedHoldCauseResolved { get; set; }

    /// <summary>
    /// Recorded approval identifier for releasing a protected hold
    /// (release_rule: RESOLVE_CAUSE_AND_RECORD_REQUIRED_APPROVAL). Null/empty = not recorded.
    /// </summary>
    public string? ProtectedHoldReleaseApprovalId { get; set; }

    // --- posting_rule facts ---

    /// <summary>The account the transfer would currently post to.</summary>
    public string? CurrentDestinationAccountId { get; set; }

    /// <summary>The beneficial account holder for the current destination.</summary>
    public string? CurrentBeneficialHolderId { get; set; }

    /// <summary>True when the current posting target is a fallback account (prohibited).</summary>
    public bool UsingFallbackAccount { get; set; }

    // --- reconciliation facts ---

    /// <summary>Reconciliation checks already completed for this transfer.</summary>
    public IReadOnlyCollection<ReconciliationCheck> CompletedReconciliationChecks { get; set; } =
        Array.Empty<ReconciliationCheck>();
}
