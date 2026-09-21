namespace KoreNet.API.Models.TrueLayer;

/// <summary>
/// Proof that a human authorised this specific payment. The payment service refuses to
/// transmit without one — an agent, a scheduler, or a retry loop cannot manufacture it.
/// This is carried, not evaluated: the authorising gate (runbook executor) issues it.
/// </summary>
public sealed record TrueLayerPaymentAuthorization
{
    /// <summary>Reference issued by the approval gate that cleared this payment.</summary>
    public required string AuthorizationReference { get; init; }

    /// <summary>Runbook under which the approval was granted.</summary>
    public required string RunbookId { get; init; }

    /// <summary>Identity of the human approver, for the audit trail.</summary>
    public required string ApprovedBy { get; init; }

    public required string CorrelationId { get; init; }
}

/// <summary>
/// A payment instruction. Amounts are integer minor units end to end — a floating-point
/// amount cannot represent money exactly and must never reach a payment rail.
/// </summary>
public sealed record TrueLayerPaymentRequest
{
    public required long AmountInMinor { get; init; }

    public required string Currency { get; init; }

    public required string BeneficiaryName { get; init; }

    public required string BeneficiaryAccountNumber { get; init; }

    public required string BeneficiarySortCode { get; init; }

    public required string Reference { get; init; }

    /// <summary>
    /// Idempotency key. TrueLayer collapses repeats of the same key, which is the only
    /// thing preventing a retry from becoming a second payment. Caller-supplied so it
    /// survives a process restart; generating it here would defeat the purpose.
    /// </summary>
    public required string IdempotencyKey { get; init; }
}

/// <summary>Outcome as reported by TrueLayer. Never synthesised locally.</summary>
public sealed record TrueLayerPaymentResult
{
    public required string PaymentId { get; init; }

    public required string Status { get; init; }

    /// <summary>Verbatim response body, retained as the counterparty's own record.</summary>
    public required string RawResponse { get; init; }

    public required string CorrelationId { get; init; }

    public required DateTimeOffset ReceivedAtUtc { get; init; }
}
