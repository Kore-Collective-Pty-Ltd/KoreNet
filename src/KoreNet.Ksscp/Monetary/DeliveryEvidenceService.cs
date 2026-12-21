using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Monetary;

/// <summary>
/// Spec §25/§26 — delivery and consumption evidence. Delivery never equals posting;
/// viewing is only ever recorded with authorised-user evidence.
/// </summary>
public interface IDeliveryEvidenceService
{
    Task<ProofOfDelivery> RecordDeliveryAsync(
        string envelopeId, string koreId,
        DeliveryEvidenceSource source, string evidenceReference,
        string signature, string? signerIdentity,
        string correlationId, CancellationToken ct = default);

    /// <summary>
    /// Records consumption. <see cref="ConsumptionLevel.ViewedByAuthorisedUser"/>
    /// requires a verifiable evidence reference — it is rejected without one.
    /// </summary>
    Task<ConsumptionEvidence> RecordConsumptionAsync(
        string envelopeId, ConsumptionLevel level, string? evidenceReference,
        string? actorIdentity, string correlationId, CancellationToken ct = default);
}

public sealed class DeliveryEvidenceService : IDeliveryEvidenceService
{
    private readonly List<ProofOfDelivery> _deliveries = new();
    private readonly List<ConsumptionEvidence> _consumptions = new();
    private readonly IKsscpEventSink _events;
    private readonly object _gate = new();

    public IReadOnlyList<ProofOfDelivery> Deliveries
    {
        get { lock (_gate) return _deliveries.ToArray(); }
    }
    public IReadOnlyList<ConsumptionEvidence> Consumptions
    {
        get { lock (_gate) return _consumptions.ToArray(); }
    }

    public DeliveryEvidenceService(IKsscpEventSink events) => _events = events;

    public async Task<ProofOfDelivery> RecordDeliveryAsync(
        string envelopeId, string koreId, DeliveryEvidenceSource source,
        string evidenceReference, string signature, string? signerIdentity,
        string correlationId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(evidenceReference))
            throw new ArgumentException("Delivery requires a verifiable evidence reference", nameof(evidenceReference));
        if (string.IsNullOrWhiteSpace(signature))
            throw new ArgumentException("Delivery evidence must be signed", nameof(signature));

        var proof = new ProofOfDelivery
        {
            DeliveryId = $"DLV-{envelopeId}-{source}",
            EnvelopeId = envelopeId,
            KoreId = koreId,
            Source = source,
            EvidenceReference = evidenceReference,
            DeliveredAt = DateTimeOffset.UtcNow,
            Signature = signature,
            SignerIdentity = signerIdentity
        };
        lock (_gate) _deliveries.Add(proof);

        await EmitAsync(KrptEvents.CommsDelivered, correlationId,
            ("envelopeId", envelopeId), ("koreId", koreId), ("source", source.ToString()), ct);
        return proof;
    }

    public async Task<ConsumptionEvidence> RecordConsumptionAsync(
        string envelopeId, ConsumptionLevel level, string? evidenceReference,
        string? actorIdentity, string correlationId, CancellationToken ct = default)
    {
        // §26 — VIEWED_BY_AUTHORISED_USER is never fabricated.
        if (level == ConsumptionLevel.ViewedByAuthorisedUser &&
            (string.IsNullOrWhiteSpace(evidenceReference) || string.IsNullOrWhiteSpace(actorIdentity)))
        {
            await EmitAsync(KrptEvents.CommsFailed, correlationId,
                ("envelopeId", envelopeId), ("reason", "viewed-without-evidence"), ct);
            throw new InvalidOperationException(
                "VIEWED_BY_AUTHORISED_USER requires a verifiable evidence reference and actor identity — viewing evidence is never fabricated");
        }

        var evidence = new ConsumptionEvidence
        {
            ConsumptionId = $"CONS-{envelopeId}-{level}",
            EnvelopeId = envelopeId,
            Level = level,
            EvidenceReference = evidenceReference,
            ActorIdentity = actorIdentity,
            OccurredAt = DateTimeOffset.UtcNow
        };
        lock (_gate) _consumptions.Add(evidence);

        var evt = level switch
        {
            ConsumptionLevel.ConsumedBySystem => KrptEvents.CommsConsumed,
            ConsumptionLevel.ViewedByAuthorisedUser => KrptEvents.CommsViewed,
            ConsumptionLevel.Accepted or ConsumptionLevel.Actioned => KrptEvents.CommsAcknowledged,
            _ => KrptEvents.CommsDelivered
        };
        await EmitAsync(evt, correlationId,
            ("envelopeId", envelopeId), ("level", level.ToString()), ct);
        return evidence;
    }

    private Task EmitAsync(string eventType, string correlationId,
        (string, string) a1, (string, string) a2, CancellationToken ct)
        => EmitAsync(eventType, correlationId, a1, a2, ("_", ""), ct);

    private Task EmitAsync(string eventType, string correlationId,
        (string, string) a1, (string, string) a2, (string, string) a3, CancellationToken ct)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = eventType,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new[] { a1, a2, a3 }
                .Where(a => !string.IsNullOrEmpty(a.Item2))
                .ToDictionary(a => a.Item1, a => a.Item2)
        }, ct).AsTask();
}
