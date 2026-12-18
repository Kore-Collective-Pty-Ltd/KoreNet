using System.Text.Json;

namespace KoreNet.API.Models;

/// <summary>
/// Registration-only request for railsync.canonical_payment. The finality and
/// posting state is fixed by the server to INSTRUCTION_RECORDED with every
/// posting flag false; callers cannot request settlement through this contract.
/// </summary>
public sealed class RegisterCanonicalPaymentRequest
{
    /// <summary>ISO 20022 UETR. Required and is the idempotency key.</summary>
    public string? Uetr { get; set; }

    /// <summary>Canonical KoreID for the payment.</summary>
    public string? KoreId { get; set; }

    /// <summary>Must be true. This endpoint only records instructions already dispatched elsewhere.</summary>
    public bool AlreadyDispatched { get; set; }

    /// <summary>Mandatory provenance for the registration, for example the reconciliation service/runbook that found the omission.</summary>
    public string? ReconciliationSource { get; set; }

    /// <summary>Optional system that originally dispatched the instruction.</summary>
    public string? OriginService { get; set; }

    /// <summary>Optional reference to dispatch evidence (bank reference, message id, runbook evidence URI/hash).</summary>
    public string? DispatchEvidenceRef { get; set; }

    /// <summary>Optional UTC timestamp at which dispatch is asserted to have occurred.</summary>
    public DateTime? DispatchedAtUtc { get; set; }

    /// <summary>Required: "outbound" or "inbound"; never inferred.</summary>
    public string? Direction { get; set; }
    public string? Corridor { get; set; }
    public decimal ExpectedGrossAmount { get; set; }

    /// <summary>Required because net amount is a financial truth and is never inferred from gross.</summary>
    public decimal? ExpectedNetAmount { get; set; }
    public string? Currency { get; set; }

    public string? PayerIdentifier { get; set; }
    public string? PayerName { get; set; }
    public string? PayerAccount { get; set; }
    public string? PayerBic { get; set; }
    public string? PayeeIdentifier { get; set; }
    public string? PayeeName { get; set; }
    public string? PayeeAccount { get; set; }
    public string? PayeeBic { get; set; }
    public string? SendingAccount { get; set; }
    public string? ReceivingAccount { get; set; }

    /// <summary>Expected value date in yyyy-MM-dd form. Null when unknown; never inferred from registration time.</summary>
    public string? ValueDateExpected { get; set; }

    /// <summary>Instruction classification. Defaults to EXTERNAL_DISPATCH_REGISTRATION.</summary>
    public string? Classification { get; set; }

    /// <summary>Risk flags stored in the legacy array-literal-compatible representation.</summary>
    public List<string>? RiskFlags { get; set; }

    /// <summary>Rail that carried the already-dispatched instruction.</summary>
    public string? SourceRail { get; set; }

    /// <summary>Optional nostro account identifier when one is genuinely known; never inferred.</summary>
    public string? NostroAccountId { get; set; }

    /// <summary>Optional operator/runbook metadata. Registration provenance is merged into this object.</summary>
    public Dictionary<string, JsonElement>? Metadata { get; set; }

    public string? RecordedBy { get; set; }
}

public sealed class CanonicalPaymentRegistrationResult
{
    public bool Succeeded { get; set; }
    public bool AlreadyExisted { get; set; }
    public bool AuditRecorded { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
    public string? Uetr { get; set; }
    public string? ReconciliationSource { get; set; }
    public string? OriginService { get; set; }
    public Dictionary<string, object?>? Payment { get; set; }

    /// <summary>Server-enforced write policy for newly registered rows. Existing rows are returned unchanged in payment.</summary>
    public CanonicalRegistrationWritePolicy WritePolicy { get; set; } = new();

    /// <summary>Always false: this path never dispatches a payment instruction.</summary>
    public bool DispatchTriggered { get; set; }
}

public sealed class CanonicalRegistrationWritePolicy
{
    public string FinalityState { get; set; } = "INSTRUCTION_RECORDED";
    public bool NostroPosted { get; set; }
    public bool GlPosted { get; set; }
    public bool SubledgerPosted { get; set; }
    public bool EconomicFinality { get; set; }
    public bool ExistingRowsAreMutated { get; set; }
}
