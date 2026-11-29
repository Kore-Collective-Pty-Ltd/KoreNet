namespace KoreNet.API.Models;

/// <summary>
/// Registration-only representation of a payment instruction that was already
/// dispatched outside this API process. This contract deliberately has no
/// dispatch, publish, or settlement trigger fields.
/// </summary>
public sealed class RegisterPaymentInstructionRequest
{
    /// <summary>ISO 20022 UETR for the already-dispatched instruction. Primary idempotency key.</summary>
    public string? Uetr { get; set; }

    /// <summary>Canonical KoreID. Used as the fallback idempotency key when no UETR is available.</summary>
    public string? KoreId { get; set; }

    /// <summary>Optional caller-supplied idempotency key. Defaults to UETR, then KoreID.</summary>
    public string? IdempotencyKey { get; set; }

    /// <summary>Must be true. The endpoint registers only instructions already dispatched elsewhere.</summary>
    public bool AlreadyDispatched { get; set; }

    /// <summary>Instruction state at registration time. Only DISPATCHED or INSTRUCTION_ACCEPTED are accepted.</summary>
    public string? Status { get; set; } = "DISPATCHED";

    public string? InstructionType { get; set; } = "CREDIT_TRANSFER";
    public string? Tier { get; set; } = "UNCLASSIFIED";
    public decimal Amount { get; set; }
    public string? Currency { get; set; }
    public string? ChargeBearer { get; set; } = "SHA";
    public string? DebtorAccount { get; set; }
    public string? CreditorAccount { get; set; }
    public string? CreditorName { get; set; }
    public string? CreditorBic { get; set; }
    public string? ClearingRail { get; set; }
    public string? CorrelationId { get; set; }
    public string? EndToEndId { get; set; }
    public string? InstructionId { get; set; }

    /// <summary>Mandatory provenance for the registration, for example the reconciliation service/runbook that found the omission.</summary>
    public string? ReconciliationSource { get; set; }

    /// <summary>Optional system that originally dispatched the instruction.</summary>
    public string? OriginService { get; set; }

    /// <summary>Optional reference to dispatch evidence (bank reference, message id, runbook evidence URI/hash).</summary>
    public string? DispatchEvidenceRef { get; set; }

    /// <summary>Optional rail/provider reference already assigned by the external rail.</summary>
    public string? ProviderReference { get; set; }

    public string? RemittanceInformation { get; set; }
    public string? RecordedBy { get; set; }
}

public sealed class PaymentInstructionIdempotencyConflictException : Exception
{
    public PaymentInstructionIdempotencyConflictException(string idempotencyKey)
        : base("The supplied idempotency key belongs to a different payment instruction.")
    {
        IdempotencyKey = idempotencyKey;
    }

    public string IdempotencyKey { get; }
}

public sealed class PaymentInstructionRegistrationResult
{
    public bool Succeeded { get; set; }
    public bool AlreadyExisted { get; set; }
    public bool AuditRecorded { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
    public string? RegistrationKey { get; set; }
    public string? KeyedBy { get; set; }
    public string? ReconciliationSource { get; set; }
    public string? OriginService { get; set; }
    public Dictionary<string, object?>? Instruction { get; set; }

    /// <summary>Always false: this path never publishes to a bus.</summary>
    public bool BusPublishTriggered { get; set; }

    /// <summary>Always false: this path never dispatches a payment instruction.</summary>
    public bool DispatchTriggered { get; set; }

    /// <summary>Always false: idempotent replay returns an existing row without mutating it.</summary>
    public bool ExistingRowMutated { get; set; }
}
