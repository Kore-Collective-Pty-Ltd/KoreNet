namespace KoreNet.Ksscp.Domain;

/// <summary>
/// Spec §27 — message classification. Ops and treasury channels are hard-isolated;
/// classification is mandatory, never inferred.
/// </summary>
public enum MessageClass
{
    Ops,
    Treasury,
    Payment,
    Settlement,
    Ledger,
    Reconciliation,
    Security,
    Compliance,
    Investigation,
    Technical,
    Governance,
    Mandate
}

public enum ConfidentialityClass { Public, Internal, Confidential, Restricted }

/// <summary>
/// Spec §23 — the neutral financial communication envelope. It is a communication
/// abstraction, not a monetary instrument: nothing in this envelope confers currency
/// status, settlement authority, or legal tender designation on its payload.
/// </summary>
public sealed record MonetaryLayerEnvelope
{
    public required string EnvelopeId { get; init; }
    public required string KoreId { get; init; }
    public string? Uetr { get; init; }
    public string? CorrelationId { get; init; }
    public string? ExternalReference { get; init; }
    public required string MandateId { get; init; }
    public required string DelegationId { get; init; }
    public required string SenderInstitution { get; init; }
    public required string ReceiverInstitution { get; init; }
    public required string SenderNode { get; init; }
    public required string ReceiverNode { get; init; }
    public required string SenderTenant { get; init; }
    public required string ReceiverTenant { get; init; }
    public required string Jurisdiction { get; init; }
    public required MessageClass MessageClass { get; init; }
    public required string InstructionType { get; init; }
    public required string PayloadHash { get; init; }
    public required string Signature { get; init; }
    public required string CertificateThumbprint { get; init; }
    public required string TrustAnchorId { get; init; }
    public string? DeliveryPolicy { get; init; }
    public string? AcknowledgementPolicy { get; init; }
    public ConfidentialityClass Confidentiality { get; init; } = ConfidentialityClass.Confidential;
    public string? IdempotencyKey { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ExpiresAt { get; init; }
}
