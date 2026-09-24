using System.Threading.Channels;
using Google.Protobuf;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.Messaging;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// ALIE event plane. Publishes each CloudEvent to its topic on Azure Event Hubs (which speaks the
/// Kafka protocol, so a topic is an Event Hub) and fans the same event out to in-process Subscribe
/// callers.
///
/// Partition key is objective_id, giving the per-objective ordering alie-spec/kafka/conventions.md
/// requires. An event whose type maps to no topic goes to alie.dlq rather than being dropped or
/// published somewhere arbitrary.
/// </summary>
public sealed class AlieEventService : IAlieEventService, IDisposable
{
    private const int SubscriberQueueDepth = 1024;

    private readonly ILogger<AlieEventService> _logger;
    private readonly IKoreEventHubPublisher _publisher;
    private readonly List<Channel<CloudEventEnvelope>> _subscribers = new();
    private readonly object _gate = new();

    public AlieEventService(ILogger<AlieEventService> logger, IKoreEventHubPublisher publisher)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _publisher = publisher ?? throw new ArgumentNullException(nameof(publisher));
    }

    /// <summary>False when no Event Hubs namespace is configured; events are then in-process only.</summary>
    public bool IsDurable => _publisher.IsEnabled;

    public async Task PublishAsync(CloudEventEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);

        var topic = AlieEventTopics.ForEventType(envelope.Type);
        if (topic is null)
        {
            _logger.LogError("ALIE event {EventId} has unrouted type '{EventType}'; sending to {Dlq}.",
                envelope.Id, envelope.Type, AlieEventTopics.DeadLetter);
            topic = AlieEventTopics.DeadLetter;
        }

        if (!_publisher.IsEnabled)
        {
            // Say so rather than letting callers assume the spec's durable, ordered record exists.
            _logger.LogWarning(
                "ALIE event {EventId} of type {EventType} not persisted to {Topic}: Event Hubs is not configured. " +
                "In-process subscribers only; this event is not replayable.",
                envelope.Id, envelope.Type, topic);
        }
        else
        {
            var partitionKey = string.IsNullOrWhiteSpace(envelope.Partitionkey) ? envelope.Subject : envelope.Partitionkey;
            await _publisher.SendAsync(topic, partitionKey ?? string.Empty, JsonFormatter.Default.Format(envelope), ct);
        }

        FanOutInProcess(envelope);
    }

    private void FanOutInProcess(CloudEventEnvelope envelope)
    {
        Channel<CloudEventEnvelope>[] targets;
        lock (_gate) targets = _subscribers.ToArray();

        foreach (var channel in targets)
        {
            // A slow subscriber loses this event rather than blocking the publisher. The durable
            // copy is on the topic; the loss is logged so it is not silent.
            if (!channel.Writer.TryWrite(envelope))
                _logger.LogWarning("ALIE event {EventId} of type {EventType} dropped for a subscriber: queue full.",
                    envelope.Id, envelope.Type);
        }
    }

    public async IAsyncEnumerable<CloudEventEnvelope> SubscribeAsync(
        EventSubscribeRequest request,
        [System.Runtime.CompilerServices.EnumeratorCancellation] CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        var channel = Channel.CreateBounded<CloudEventEnvelope>(new BoundedChannelOptions(SubscriberQueueDepth)
        {
            FullMode = BoundedChannelFullMode.DropWrite,
            SingleReader = true
        });

        lock (_gate) _subscribers.Add(channel);
        var wanted = request.EventTypes.Count == 0 ? null : new HashSet<string>(request.EventTypes, StringComparer.Ordinal);

        try
        {
            await foreach (var envelope in channel.Reader.ReadAllAsync(ct))
            {
                if (wanted is null || wanted.Contains(envelope.Type))
                    yield return envelope;
            }
        }
        finally
        {
            lock (_gate) _subscribers.Remove(channel);
            channel.Writer.TryComplete();
        }
    }

    public void Dispose()
    {
        lock (_gate)
        {
            foreach (var channel in _subscribers) channel.Writer.TryComplete();
            _subscribers.Clear();
        }
    }
}
