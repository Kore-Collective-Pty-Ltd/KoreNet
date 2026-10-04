using System.Text.Json;
using KoreNet.Ksscp.Transports;

namespace KoreNet.Ksscp.Events;

/// <summary>
/// Production event sink — publishes every KSSCP event onto a Service Bus topic
/// (the ksscp-events topic the finality-monitor Logic App and Sentinel consume).
/// Serialises the full event envelope; event type and correlation travel as
/// application properties so subscribers can filter without deserialising.
/// </summary>
public sealed class ServiceBusKsscpEventSink : IKsscpEventSink
{
    private readonly IServiceBusMessageSender _sender;

    public ServiceBusKsscpEventSink(IServiceBusMessageSender sender) => _sender = sender;

    public async ValueTask EmitAsync(KsscpEvent e, CancellationToken ct = default)
    {
        var payload = JsonSerializer.Serialize(e);
        var props = new Dictionary<string, object>
        {
            ["eventType"] = e.EventType,
            ["correlationId"] = e.CorrelationId
        };
        if (e.CausationId is not null)
            props["causationId"] = e.CausationId;
        await _sender.SendAsync(payload, props, ct);
    }
}
