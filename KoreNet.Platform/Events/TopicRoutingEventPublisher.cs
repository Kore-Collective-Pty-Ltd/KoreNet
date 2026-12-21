using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Events;

/// <summary>
/// <see cref="IEventPublisher"/> that fans an event out to both an inner in-process publisher
/// (so digital-twin/projection subscribers and the event snapshot keep working) and a bus
/// <see cref="IPlatformEventTransport"/>, routing each event to its topic per
/// <see cref="EventRoutingOptions"/>. This is how the platform becomes truly event-driven on a
/// real broker without any call site knowing a topic name.
/// </summary>
public sealed class TopicRoutingEventPublisher : IEventPublisher
{
    private static readonly JsonSerializerOptions SerializerOptions = new(JsonSerializerDefaults.Web);

    private readonly IEventPublisher _inner;
    private readonly IPlatformEventTransport _transport;
    private readonly IOptionsMonitor<EventRoutingOptions> _options;
    private readonly ILogger<TopicRoutingEventPublisher> _logger;

    public TopicRoutingEventPublisher(
        IEventPublisher inner,
        IPlatformEventTransport transport,
        IOptionsMonitor<EventRoutingOptions> options,
        ILogger<TopicRoutingEventPublisher> logger)
    {
        _inner = inner;
        _transport = transport;
        _options = options;
        _logger = logger;
    }

    /// <inheritdoc />
    public async ValueTask PublishAsync(PlatformEvent @event, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(@event);

        // Keep in-process fan-out (subscribers, snapshot, structured log) intact.
        await _inner.PublishAsync(@event, cancellationToken).ConfigureAwait(false);

        var opts = _options.CurrentValue;
        var topic = opts.ResolveTopic(@event.EventType);
        var message = new TransportMessage
        {
            Topic = topic,
            EventType = @event.EventType,
            CorrelationId = @event.CorrelationId,
            CausationId = @event.CausationId,
            TenantId = @event.TenantId,
            BodyJson = JsonSerializer.Serialize(@event, @event.GetType(), SerializerOptions),
        };

        try
        {
            await _transport.SendAsync(message, cancellationToken).ConfigureAwait(false);
        }
        catch (Exception ex) when (opts.ContinueOnTransportError && ex is not OperationCanceledException)
        {
            // Observable, never silent: log at Error and continue so a bus outage does not
            // fail tool execution. Set ContinueOnTransportError=false to propagate instead.
            _logger.LogError(ex,
                "platform.event.transport.failed eventType={EventType} topic={Topic} correlationId={CorrelationId}",
                @event.EventType, topic, @event.CorrelationId);
        }
    }
}
