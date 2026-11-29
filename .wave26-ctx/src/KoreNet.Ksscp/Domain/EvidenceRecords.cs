namespace KoreNet.Ksscp.Domain;

/// <summary>Spec §24 — every dispatched instruction creates a ProofOfDispatch.</summary>
public sealed record ProofOfDispatch
{
    public required string DispatchId { get; init; }
    public required string EnvelopeId { get; init; }
    public required string KoreId { get; init; }
    public required string Transport { get; init; }
    public required string SenderNode { get; init; }
    public required string ReceiverNode { get; init; }
    public required string PayloadHash { get; init; }
    public required string Signature { get; init; }
    public required DateTimeOffset DispatchedAt { get; init; }
    public string? TransportReceipt { get; init; }
}

/// <summary>Spec §25 — evidence kinds that can prove delivery. Never posting.</summary>
public enum DeliveryEvidenceSource
{
    ServiceBusAcceptance,
    QueueSequence,
    Dequeue,
    EventGridDelivery,
    EventHubOffset,
    ApiGatewayReceipt,
    HttpResponse,
    GrpcAck,
    SignalrAck,
    WebhookCallback,
    IsoAck,
    SwiftTransportAck,
    BankEdgeReceipt,
    BankAgentNodeReceipt
}

/// <summary>Spec §25 — ProofOfDelivery. Delivery NEVER equals posting.</summary>
public sealed record ProofOfDelivery
{
    public required string DeliveryId { get; init; }
    public required string EnvelopeId { get; init; }
    public required string KoreId { get; init; }
    public required DeliveryEvidenceSource Source { get; init; }
    public required string EvidenceReference { get; init; }
    public required DateTimeOffset DeliveredAt { get; init; }
    public required string Signature { get; init; }
    public string? SignerIdentity { get; init; }
}

/// <summary>
/// Spec §26 — consumption levels, distinct from delivery. VIEWED may only be recorded
/// with authorised-user evidence; it is never fabricated.
/// </summary>
public enum ConsumptionLevel
{
    Delivered,
    ConsumedBySystem,
    OpenedByApplication,
    ViewedByAuthorisedUser,
    Accepted,
    Actioned
}

public sealed record ConsumptionEvidence
{
    public required string ConsumptionId { get; init; }
    public required string EnvelopeId { get; init; }
    public required ConsumptionLevel Level { get; init; }
    /// <summary>
    /// For <see cref="ConsumptionLevel.ViewedByAuthorisedUser"/> this MUST be a
    /// verifiable reference (session/audit id) — the service rejects the level without it.
    /// </summary>
    public string? EvidenceReference { get; init; }
    public string? ActorIdentity { get; init; }
    public required DateTimeOffset OccurredAt { get; init; }
}
