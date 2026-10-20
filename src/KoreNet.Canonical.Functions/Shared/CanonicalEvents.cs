using System.Collections.Concurrent;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Logging;

namespace KoreNet.Canonical.Functions.Shared;

/// <summary>Where a canonical function reports its outcome. Never silent.</summary>
public interface ICanonicalEventSink
{
    Task PublishAsync(string eventType, object payload, CancellationToken ct);
}

public sealed record CanonicalEventMessage(
    string EventType, string CorrelationId, string CausationId, DateTimeOffset TimestampUtc,
    object Payload);

/// <summary>Dev/local sink: keeps the last 256 events in memory and logs every one.</summary>
public sealed class InMemoryCanonicalEventSink : ICanonicalEventSink
{
    private readonly ConcurrentQueue<CanonicalEventMessage> _recent = new();
    private readonly ILogger<InMemoryCanonicalEventSink>? _log;

    public InMemoryCanonicalEventSink(ILogger<InMemoryCanonicalEventSink>? log = null)
    {
        _log = log;
    }

    public IReadOnlyCollection<CanonicalEventMessage> Recent => _recent.ToArray();

    public Task PublishAsync(string eventType, object payload, CancellationToken ct)
    {
        var message = new CanonicalEventMessage(
            eventType, Extract(payload, "correlationId"), Extract(payload, "causationId"),
            DateTimeOffset.UtcNow, payload);
        _recent.Enqueue(message);
        while (_recent.Count > 256 && _recent.TryDequeue(out _))
        {
        }

        _log?.LogInformation("canonical event {EventType} correlation {CorrelationId}", eventType, message.CorrelationId);
        return Task.CompletedTask;
    }

    private static string Extract(object payload, string name) =>
        payload.GetType().GetProperty(name)?.GetValue(payload) as string ?? string.Empty;
}

/// <summary>Service Bus sink: events become messages with deterministic ids.</summary>
public sealed class ServiceBusCanonicalEventSink(ServiceBusSender sender) : ICanonicalEventSink, IAsyncDisposable
{
    public async Task PublishAsync(string eventType, object payload, CancellationToken ct)
    {
        var correlationId = payload.GetType().GetProperty("correlationId")?.GetValue(payload) as string ?? Guid.NewGuid().ToString();
        var message = new ServiceBusMessage(System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(payload))
        {
            MessageId = $"{eventType}:{correlationId}",
            CorrelationId = correlationId,
            Subject = eventType,
            ContentType = "application/json",
        };
        await sender.SendMessageAsync(message, ct).WaitAsync(ct);
    }

    public async ValueTask DisposeAsync() => await sender.DisposeAsync();
}
