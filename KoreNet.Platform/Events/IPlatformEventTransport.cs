using System.Collections.Concurrent;

namespace KoreNet.Platform.Events;

/// <summary>
/// A serialized platform event ready to be sent to a bus topic. Carries the correlation
/// standard as first-class fields so brokers and consumers can trace without deserializing.
/// </summary>
public sealed record TransportMessage
{
    public required string Topic { get; init; }
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public string? CausationId { get; init; }
    public string? TenantId { get; init; }
    public required string BodyJson { get; init; }
    public DateTimeOffset EnqueuedUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Transport that actually delivers a <see cref="TransportMessage"/> to a broker topic. The
/// platform ships an in-memory transport; a production host provides an Azure Service Bus /
/// Event Grid / Event Hub / Kafka adapter by registering its own implementation — no other
/// platform code changes (event-driven, API-first).
/// </summary>
public interface IPlatformEventTransport
{
    ValueTask SendAsync(TransportMessage message, CancellationToken cancellationToken = default);
}

/// <summary>In-memory transport that records everything it is asked to send (bounded ring buffer).</summary>
public sealed class InMemoryEventTransport : IPlatformEventTransport
{
    private readonly ConcurrentQueue<TransportMessage> _sent = new();
    private readonly int _capacity;

    public InMemoryEventTransport(int capacity = 5000) => _capacity = capacity;

    /// <summary>All messages sent, oldest first.</summary>
    public IReadOnlyList<TransportMessage> Sent => _sent.ToArray();

    /// <summary>Messages sent to a specific topic.</summary>
    public IReadOnlyList<TransportMessage> ForTopic(string topic) =>
        _sent.Where(m => string.Equals(m.Topic, topic, StringComparison.OrdinalIgnoreCase)).ToArray();

    /// <inheritdoc />
    public ValueTask SendAsync(TransportMessage message, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(message);
        _sent.Enqueue(message);
        while (_sent.Count > _capacity && _sent.TryDequeue(out _)) { }
        return ValueTask.CompletedTask;
    }
}
