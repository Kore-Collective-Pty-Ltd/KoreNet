using System.Text.Json;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Monetary;

namespace KoreNet.Ksscp.Transports;

/// <summary>
/// Minimal sender surface so the transport is testable; the production binding is
/// <see cref="AzureServiceBusSender"/> over Azure.Messaging.ServiceBus.
/// </summary>
public interface IServiceBusMessageSender
{
    /// <summary>Returns the broker-assigned sequence/receipt for the accepted message.</summary>
    Task<string> SendAsync(
        string payloadJson, IDictionary<string, object> applicationProperties,
        CancellationToken ct = default);
}

/// <summary>
/// Spec §23/§24 — dispatches a MonetaryLayerEnvelope onto an Azure Service Bus
/// queue/topic. The envelope JSON travels intact; authority fields and the payload
/// hash travel as application properties so the receiver can pre-filter without
/// deserialising.
/// </summary>
public sealed class ServiceBusMonetaryTransport : IMonetaryTransport
{
    public string TransportName => "servicebus";

    private readonly IServiceBusMessageSender _sender;

    public ServiceBusMonetaryTransport(IServiceBusMessageSender sender) => _sender = sender;

    public async Task<TransportReceipt> SendAsync(MonetaryLayerEnvelope envelope, CancellationToken ct = default)
    {
        var payload = JsonSerializer.Serialize(envelope);
        var props = new Dictionary<string, object>
        {
            ["koreId"] = envelope.KoreId,
            ["envelopeId"] = envelope.EnvelopeId,
            ["mandateId"] = envelope.MandateId,
            ["delegationId"] = envelope.DelegationId,
            ["messageClass"] = envelope.MessageClass.ToString(),
            ["payloadHash"] = envelope.PayloadHash,
            ["senderNode"] = envelope.SenderNode,
            ["receiverNode"] = envelope.ReceiverNode
        };
        var receipt = await _sender.SendAsync(payload, props, ct);
        return new TransportReceipt
        {
            Transport = TransportName,
            Reference = receipt,
            AcceptedAt = DateTimeOffset.UtcNow
        };
    }
}
