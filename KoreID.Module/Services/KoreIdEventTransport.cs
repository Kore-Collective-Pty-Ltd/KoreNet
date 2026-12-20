using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace KoreID.Module.Services;

public interface IKoreIdEventTransport
{
    Task SendAsync(KoreIdEventEnvelope<JsonElement> envelope, CancellationToken ct);
}

public sealed class KoreIdEventTransport : IKoreIdEventTransport, IAsyncDisposable
{
    private readonly ServiceBusClient _client;
    private readonly ServiceBusSender _sender;
    private readonly IEncryptionService _encryption;

    public KoreIdEventTransport(ServiceBusClient client, string topic, IEncryptionService encryption)
    {
        if (string.IsNullOrWhiteSpace(topic)) throw new ArgumentException("KoreID events topic is required", nameof(topic));
        _client = client;
        _sender = client.CreateSender(topic);
        _encryption = encryption;
    }

    public async Task SendAsync(KoreIdEventEnvelope<JsonElement> envelope, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var payload = await _encryption.EncryptAsync(JsonSerializer.Serialize(envelope));
        var message = new ServiceBusMessage(payload)
        {
            MessageId = envelope.KoreId,
            CorrelationId = envelope.CorrelationId,
            Subject = _sender.EntityPath,
            ContentType = "application/json",
        };
        message.ApplicationProperties["eventType"] = envelope.EventType;
        message.ApplicationProperties["senderKoreId"] = envelope.SenderKoreId;
        global::Common.Fabric.Messaging.EventEnvelopeStamping.Apply(message, envelope, "service:koreid");
        await _sender.SendMessageAsync(message, ct);
    }

    public async ValueTask DisposeAsync()
    {
        await _sender.DisposeAsync();
        await _client.DisposeAsync();
    }
}
