<<<<<<< HEAD
namespace KoreIdBankSettlement.Module.Models;

/// <summary>
/// Inbound request to force a real production resettle + resync + PACS.028 nudge +
/// bank-acknowledgement capture + payment-confirmation reconciliation for a KoreID,
/// performed ONLY in response to an authorised bank request.
/// </summary>
public sealed class ForceBankSettlementRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string BankRequestReference { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string SettlementRail { get; set; } = string.Empty;
    public string? AccountIdentifier { get; set; }
    public string OperatorNotes { get; set; } = string.Empty;

    public bool ForceResettle { get; set; }
    public bool ForceResync { get; set; }
    public bool SyncToLinkedBankAccount { get; set; }
    public bool Pacs028NudgeRequired { get; set; }
    public bool PaymentConfirmationReconciliationRequired { get; set; }

    public string RequestedBy { get; set; } = string.Empty;
    public string? RequestedAtUtc { get; set; }
    public string IdempotencyKey { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// Omega777 master quantum-sovereign superadmin override request. Identity/authority
    /// posture only — audited, and it NEVER bypasses the fail-closed downstream gates
    /// nor permits fabricating a result. When true, allows an authorised re-pull /
    /// re-execution even if a prior idempotency record exists.
    /// </summary>
    public bool SovereignOverride { get; set; }
}

/// <summary>Request to retrieve a real bank-issued confirmation / slip for a settlement.</summary>
public sealed class RetrieveBankConfirmationRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string BankRequestReference { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string? SettlementReference { get; set; }
    public string? Uetr { get; set; }
    public string RequestedBy { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public bool SovereignOverride { get; set; }
}
=======
namespace KoreIdBankSettlement.Module.Models;

/// <summary>
/// Inbound request to force a real production resettle + resync + PACS.028 nudge +
/// bank-acknowledgement capture + payment-confirmation reconciliation for a KoreID,
/// performed ONLY in response to an authorised bank request.
/// </summary>
public sealed class ForceBankSettlementRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string BankRequestReference { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string SettlementRail { get; set; } = string.Empty;
    public string? AccountIdentifier { get; set; }
    public string OperatorNotes { get; set; } = string.Empty;

    public bool ForceResettle { get; set; }
    public bool ForceResync { get; set; }
    public bool SyncToLinkedBankAccount { get; set; }
    public bool Pacs028NudgeRequired { get; set; }
    public bool PaymentConfirmationReconciliationRequired { get; set; }

    public string RequestedBy { get; set; } = string.Empty;
    public string? RequestedAtUtc { get; set; }
    public string IdempotencyKey { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// Omega777 master quantum-sovereign superadmin override request. Identity/authority
    /// posture only — audited, and it NEVER bypasses the fail-closed downstream gates
    /// nor permits fabricating a result. When true, allows an authorised re-pull /
    /// re-execution even if a prior idempotency record exists.
    /// </summary>
    public bool SovereignOverride { get; set; }
}

/// <summary>Request to retrieve a real bank-issued confirmation / slip for a settlement.</summary>
public sealed class RetrieveBankConfirmationRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string BankRequestReference { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string? SettlementReference { get; set; }
    public string? Uetr { get; set; }
    public string RequestedBy { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public bool SovereignOverride { get; set; }
}
>>>>>>> origin/main
