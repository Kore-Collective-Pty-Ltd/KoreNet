using KoreNet.Common.Eventing;
using Microsoft.Extensions.Logging;

namespace KoreNet.Monetary.V2.Evidence.Services;

/// <summary>
/// Fallback publisher for local/dev runs without a Service Bus connection.
/// Read evidence endpoints still work; events are logged, never silently dropped.
/// </summary>
public sealed class NoOpEventPublisher(ILogger<NoOpEventPublisher> log) : IEventPublisher
{
    public Task PublishAsync(EventEnvelope envelope, string topicName, CancellationToken ct = default)
    {
        log.LogInformation("[NoOpEventPublisher] {Type} -> {Topic} (ServiceBus not configured)", envelope.Type, topicName);
        return Task.CompletedTask;
    }

    public Task PublishErrorAsync(ErrorEvent error, string topicName, CancellationToken ct = default)
    {
        log.LogWarning("[NoOpEventPublisher] ERROR {Code}: {Message} -> {Topic}", error.ErrorCode, error.Message, topicName);
        return Task.CompletedTask;
    }
}
