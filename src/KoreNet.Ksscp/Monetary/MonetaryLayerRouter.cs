using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Monetary;

/// <summary>Result of a transport send — the receipt that becomes ProofOfDispatch.</summary>
public sealed record TransportReceipt
{
    public required string Transport { get; init; }
    public required string Reference { get; init; }
    public required DateTimeOffset AcceptedAt { get; init; }
}

/// <summary>
/// A transport the monetary layer can dispatch over (spec §23/§24 — send-first
/// interoperability over existing authorised channels). Implementations are bound
/// per environment: Service Bus, API, gRPC, Event Grid, Event Hubs, SignalR, Graph,
/// webhooks, ISO gateway, SFTP.
/// </summary>
public interface IMonetaryTransport
{
    string TransportName { get; }
    Task<TransportReceipt> SendAsync(MonetaryLayerEnvelope envelope, CancellationToken ct = default);
}

/// <summary>
/// Spec §23/§24 — routes a MonetaryLayerEnvelope to the best authorised transport
/// and produces ProofOfDispatch. Dispatch is only ever attempted inside a valid
/// mandate + delegation; a dispatch failure emits KRPT.COMMS.FAILED.
/// </summary>
public interface IMonetaryLayerRouter
{
    Task<ProofOfDispatch> DispatchAsync(
        MonetaryLayerEnvelope envelope,
        IEnumerable<IMonetaryTransport> transports,
        string correlationId,
        CancellationToken ct = default);
}

public sealed class MonetaryLayerRouter : IMonetaryLayerRouter
{
    // Preferred order for send-first interoperability — whichever transport the
    // receiving node declares and a sender transport is bound for.
    private static readonly string[] TransportPreference =
        ["grpc", "servicebus", "api", "eventhub", "signalr", "webhook", "eventgrid", "iso20022", "sftp"];

    private readonly KsscpRegistries _registries;
    private readonly IKsscpEventSink _events;

    public MonetaryLayerRouter(KsscpRegistries registries, IKsscpEventSink events)
    {
        _registries = registries;
        _events = events;
    }

    public async Task<ProofOfDispatch> DispatchAsync(
        MonetaryLayerEnvelope envelope,
        IEnumerable<IMonetaryTransport> transports,
        string correlationId,
        CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;

        // Authority first: mandate + delegation must exist and be effective.
        var mandate = await _registries.Mandate.GetAsync(envelope.MandateId, ct);
        var delegation = await _registries.Delegation.GetAsync(envelope.DelegationId, ct);
        if (mandate is null || !mandate.IsEffective(now) ||
            delegation is null || !delegation.IsEffective(now))
        {
            await FailAsync(envelope, correlationId, "mandate/delegation absent, revoked or expired", ct);
            throw new InvalidOperationException(
                $"Envelope {envelope.EnvelopeId} has no effective mandate+delegation — dispatch denied");
        }
        if (envelope.ExpiresAt is { } exp && exp <= now)
        {
            await FailAsync(envelope, correlationId, "envelope expired", ct);
            throw new InvalidOperationException($"Envelope {envelope.EnvelopeId} expired");
        }

        // Transport selection: receiver node capabilities ∩ bound transports, preferring
        // the fastest authenticated channel.
        var receiver = await _registries.Node.GetAsync(envelope.ReceiverNode, ct);
        var available = transports.ToArray();
        var receiverCaps = receiver?.Capabilities ?? new HashSet<string>();
        var chosen = TransportPreference
            .Select(p => available.FirstOrDefault(t =>
                string.Equals(t.TransportName, p, StringComparison.OrdinalIgnoreCase) &&
                (receiverCaps.Count == 0 || receiverCaps.Contains(p))))
            .FirstOrDefault(t => t is not null);

        if (chosen is null)
        {
            await FailAsync(envelope, correlationId, "no mutually supported transport", ct);
            throw new InvalidOperationException(
                $"No bound transport is supported by receiver {envelope.ReceiverNode}");
        }

        var receipt = await chosen.SendAsync(envelope, ct);
        var dispatch = new ProofOfDispatch
        {
            DispatchId = $"DISPATCH-{envelope.EnvelopeId}",
            EnvelopeId = envelope.EnvelopeId,
            KoreId = envelope.KoreId,
            Transport = chosen.TransportName,
            SenderNode = envelope.SenderNode,
            ReceiverNode = envelope.ReceiverNode,
            PayloadHash = envelope.PayloadHash,
            Signature = envelope.Signature,
            DispatchedAt = receipt.AcceptedAt,
            TransportReceipt = receipt.Reference
        };

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.CommsDispatched,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["envelopeId"] = envelope.EnvelopeId,
                ["transport"] = chosen.TransportName,
                ["koreId"] = envelope.KoreId
            }
        }, ct);

        return dispatch;
    }

    private Task FailAsync(MonetaryLayerEnvelope e, string correlationId, string reason, CancellationToken ct)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.CommsFailed,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["envelopeId"] = e.EnvelopeId, ["koreId"] = e.KoreId, ["reason"] = reason
            }
        }, ct).AsTask();
}
