using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KoreNet.Common.Eventing;

/// <summary>
/// Publishes events to Azure Service Bus. Never swallows errors — logs + re-throws on publish failure.
/// </summary>
public sealed class ServiceBusEventPublisher : IEventPublisher, IAsyncDisposable
{
    private readonly ServiceBusClient _client;
    private readonly ITeamsNotifier _teams;
    private readonly ILogger<ServiceBusEventPublisher> _log;
    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    public ServiceBusEventPublisher(
        ServiceBusClient client,
        ITeamsNotifier teams,
        ILogger<ServiceBusEventPublisher> log)
    {
        _client = client;
        _teams  = teams;
        _log    = log;
    }

    public async Task PublishAsync(EventEnvelope envelope, string topicName, CancellationToken ct = default)
    {
        var sender = _client.CreateSender(topicName);
        await using (sender)
        {
            var body   = JsonSerializer.Serialize(envelope, _json);
            var msg    = new ServiceBusMessage(body)
            {
                MessageId        = envelope.Id.ToString(),
                CorrelationId    = envelope.CorrelationId,
                Subject          = envelope.Type,
                ContentType      = "application/json"
            };
            msg.ApplicationProperties["schemaVersion"] = envelope.SchemaVersion;
            msg.ApplicationProperties["tenantId"]      = envelope.TenantId ?? string.Empty;

            try
            {
                await sender.SendMessageAsync(msg, ct);
                _log.LogInformation(
                    "Published event {EventType} id={EventId} to {Topic}",
                    envelope.Type, envelope.Id, topicName);
            }
            catch (Exception ex)
            {
                _log.LogCritical(ex,
                    "FAILED to publish event {EventType} to {Topic}. CorrelationId={CorrelationId}",
                    envelope.Type, topicName, envelope.CorrelationId);
                throw; // never swallow
            }
        }
    }

    public async Task PublishErrorAsync(ErrorEvent error, string topicName, CancellationToken ct = default)
    {
        var envelope = EventEnvelope.Create(
            $"error.{error.ErrorCode.ToLowerInvariant()}",
            error,
            correlationId: error.CorrelationId);

        await PublishAsync(envelope, topicName, ct);

        // Fire-and-forget Teams notification — failure must not block the caller
        _ = _teams.NotifyAsync(error, ct);
    }

    public async ValueTask DisposeAsync()
    {
        await _client.DisposeAsync();
    }
}
