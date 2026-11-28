namespace KoreNet.TransactionGate.Holds;

/// <summary>
/// Options for the transfer hold manager. Defaults implement
/// KORE-TRANSFER-HOLD-MANAGEMENT-V2 (config/governance/transfer-hold-management.v2.json);
/// hosts may bind overrides from configuration.
/// </summary>
public sealed class TransferHoldManagementOptions
{
    /// <summary>Configuration section name for binding.</summary>
    public const string SectionName = "KoreTransferHoldManagement";

    /// <summary>Policy identifier, stamped on audit records.</summary>
    public string PolicyId { get; set; } = "KORE-TRANSFER-HOLD-MANAGEMENT-V2";

    /// <summary>
    /// internal_operational_holds.automatic_clear — resolved internal operational
    /// holds clear automatically. Hard rule: RESOLVED_OPERATIONAL_HOLDS_AUTO_CLEAR.
    /// </summary>
    public bool AutoClearInternalHolds { get; set; } = true;

    /// <summary>stale_hold_cleanup.enabled — periodic revalidation sweep is enabled.</summary>
    public bool StaleHoldCleanupEnabled { get; set; } = true;

    /// <summary>Interval between stale-hold revalidation sweeps (seconds).</summary>
    public int SweepIntervalSeconds { get; set; } = 300;

    /// <summary>
    /// stale_hold_cleanup.never_clear_without_revalidation — a hold may never be
    /// cleared on stored state alone. Kept as an option for policy visibility; the
    /// manager always revalidates before clearing regardless of this value.
    /// </summary>
    public bool NeverClearWithoutRevalidation { get; set; } = true;

    /// <summary>posting_rule.beneficial_account_holder_match_required.</summary>
    public bool BeneficialAccountHolderMatchRequired { get; set; } = true;

    /// <summary>posting_rule.fallback_account — fallback accounts are prohibited.</summary>
    public bool FallbackAccountProhibited { get; set; } = true;

    /// <summary>
    /// Account identifiers configured as fallback/nostro accounts. A transfer whose
    /// current destination is in this list is a fallback posting (prohibited).
    /// Bind via configuration, e.g. "KoreTransferHoldManagement:FallbackAccounts".
    /// </summary>
    public List<string> FallbackAccounts { get; set; } = new();

    /// <summary>reconciliation.required_before_close.</summary>
    public bool ReconciliationRequiredBeforeClose { get; set; } = true;

    /// <summary>error_routing.payment_topic.</summary>
    public string PaymentErrorTopic { get; set; } = "korenet-payment-errors";

    /// <summary>error_routing.payment_channel.</summary>
    public string PaymentChannel { get; set; } = "Payment Errors";

    /// <summary>error_routing.settlement_channel.</summary>
    public string SettlementChannel { get; set; } = "Settlement Errors";

    /// <summary>error_routing.compliance_channel.</summary>
    public string ComplianceChannel { get; set; } = "Compliance Errors";

    /// <summary>
    /// error_routing.silent_failure — when false, failures are always published to
    /// the error bus and logged; nothing is swallowed silently.
    /// </summary>
    public bool SilentFailure { get; set; }
}
