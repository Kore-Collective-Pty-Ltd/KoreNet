using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Events;

/// <summary>
/// Publishes platform domain events. The default in-process implementation keeps the
/// platform self-contained; production hosts swap in a Service Bus / Event Grid / Event
/// Hub adapter by registering their own <see cref="IEventPublisher"/> — no other code
/// changes are required (event-driven, API-first).
/// </summary>
public interface IEventPublisher
{
    ValueTask PublishAsync(PlatformEvent @event, CancellationToken cancellationToken = default);
}

/// <summary>Subscriber hook for in-process consumers (digital twin, projections, tests).</summary>
public interface IEventSubscriber
{
    IReadOnlyList<PlatformEvent> Snapshot { get; }
    event Action<PlatformEvent>? OnEvent;
}

/// <summary>
/// In-memory event publisher/subscriber. Records every event (bounded ring buffer) and
/// fans out to in-process subscribers. Also emits a structured log line per event so the
/// correlation chain is observable even without an external bus.
/// </summary>
public sealed class InMemoryEventPublisher : IEventPublisher, IEventSubscriber
{
    private readonly ILogger<InMemoryEventPublisher> _logger;
    private readonly ConcurrentQueue<PlatformEvent> _events = new();
    private readonly int _capacity;

    public InMemoryEventPublisher(ILogger<InMemoryEventPublisher> logger, int capacity = 5000)
    {
        _logger = logger;
        _capacity = capacity;
    }

    /// <inheritdoc />
    public event Action<PlatformEvent>? OnEvent;

    /// <inheritdoc />
    public IReadOnlyList<PlatformEvent> Snapshot => _events.ToArray();

    /// <inheritdoc />
    public ValueTask PublishAsync(PlatformEvent @event, CancellationToken cancellationToken = default)
    {
        _events.Enqueue(@event);
        while (_events.Count > _capacity && _events.TryDequeue(out _)) { }

        _logger.LogInformation(
            "platform.event {EventType} correlationId={CorrelationId} causationId={CausationId} tenant={TenantId}",
            @event.EventType, @event.CorrelationId, @event.CausationId, @event.TenantId);

        OnEvent?.Invoke(@event);
        return ValueTask.CompletedTask;
    }
}
