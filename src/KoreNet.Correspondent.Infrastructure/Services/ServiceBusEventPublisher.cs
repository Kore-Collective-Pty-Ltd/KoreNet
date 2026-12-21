namespace KoreNet.Correspondent.Infrastructure.Services;

using Azure.Identity;
using Azure.Messaging.ServiceBus;
using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using System.Text.Json;

public sealed class ServiceBusEventPublisher : IEventPublisher, IAsyncDisposable
{
    private static readonly JsonSerializerOptions SerializerOptions = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private readonly ServiceBusSender _sender;
    private readonly ServiceBusClient _client;

    public ServiceBusEventPublisher(string fullyQualifiedNamespace, string topicName)
    {
        _client = new ServiceBusClient(fullyQualifiedNamespace, new DefaultAzureCredential());
        _sender = _client.CreateSender(topicName);
    }

    public async Task PublishAsync(KoreNetEvent evt, CancellationToken ct = default)
    {
        var body = JsonSerializer.Serialize(evt.Payload, SerializerOptions);
        var message = new ServiceBusMessage(body)
        {
            Subject = evt.EventType,
            MessageId = evt.EventId.ToString(),
            ContentType = "application/json"
        };
        message.ApplicationProperties["eventType"] = evt.EventType;
        message.ApplicationProperties["timestamp"] = evt.Timestamp.ToString("O");
        await _sender.SendMessageAsync(message, ct);
    }

    public async ValueTask DisposeAsync()
    {
        await _sender.DisposeAsync();
        await _client.DisposeAsync();
    }
}
