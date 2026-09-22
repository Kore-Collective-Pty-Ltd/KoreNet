using System.Threading.Channels;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Event plane fan-out for the Subscribe rpc.
///
/// alie-spec/kafka defines six Kafka topics as the durable transport. No Kafka producer is wired,
/// so this serves in-process subscribers only: an event published here reaches live subscribers and
/// is not replayable. Nothing may treat it as the immutable ordered record the spec describes until
/// the Kafka transport exists.
/// </summary>
public sealed class AlieEventService : IAlieEventService, IDisposable
{
    private const int SubscriberQueueDepth = 1024;

    private readonly ILogger<AlieEventService> _logger;
    private readonly List<Channel<CloudEventEnvelope>> _subscribers = new();
    private readonly object _gate = new();

    public AlieEventService(ILogger<AlieEventService> logger) =>
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));

    public Task PublishAsync(CloudEventEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);

        Channel<CloudEventEnvelope>[] targets;
        lock (_gate) targets = _subscribers.ToArray();

        foreach (var channel in targets)
        {
            // A subscriber that cannot keep up is dropped for that event rather than blocking the
            // publisher; the loss is logged because at-least-once is not being honoured here.
            if (!channel.Writer.TryWrite(envelope))
                _logger.LogWarning("ALIE event {EventId} of type {EventType} dropped: subscriber queue full.",
                    envelope.Id, envelope.Type);
        }

        return Task.CompletedTask;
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
