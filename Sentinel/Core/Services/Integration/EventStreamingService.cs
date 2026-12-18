using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Integration;

public class EventStreamingService : IEventStreamingService
{
    private readonly ILogger<EventStreamingService> _logger;
    private readonly Dictionary<string, List<StreamEvent>> _streams = new();

    public EventStreamingService(ILogger<EventStreamingService> logger)
    {
        _logger = logger;
    }

    public Task PublishEventAsync<T>(Event<T> @event, CancellationToken cancellationToken = default)
    {
        if (!_streams.ContainsKey(@event.StreamName))
        {
            _streams[@event.StreamName] = new List<StreamEvent>();
        }

        var streamEvent = new StreamEvent
        {
            EventId = @event.EventId,
            EventType = @event.EventType,
            StreamName = @event.StreamName,
            StreamPosition = _streams[@event.StreamName].Count,
            Data = @event.Data!,
            Metadata = @event.Metadata,
            OccurredAt = @event.OccurredAt,
            AggregateId = @event.AggregateId
        };

        _streams[@event.StreamName].Add(streamEvent);
        _logger.LogDebug("Published event {EventId} to stream {StreamName}", @event.EventId, @event.StreamName);
        return Task.CompletedTask;
    }

    public Task PublishEventsAsync<T>(IEnumerable<Event<T>> events, CancellationToken cancellationToken = default)
    {
        foreach (var @event in events)
        {
            PublishEventAsync(@event, cancellationToken).Wait();
        }
        return Task.CompletedTask;
    }

    public Task<IEventStream> SubscribeToStreamAsync(string streamName, EventStreamOptions options, Func<StreamEvent, Task> handler, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Subscribed to stream {StreamName}", streamName);
        return Task.FromResult<IEventStream>(new EventStream(streamName));
    }

    public Task<IEnumerable<StreamEvent>> ReadEventsAsync(string streamName, StreamPosition position, int count = 100, CancellationToken cancellationToken = default)
    {
        if (!_streams.ContainsKey(streamName))
        {
            return Task.FromResult(Enumerable.Empty<StreamEvent>());
        }

        var events = _streams[streamName]
            .Where(e => e.StreamPosition >= position.Position)
            .Take(count);
        
        return Task.FromResult(events); // Production: sync result wrapped
    }

    public Task<StreamPosition> GetStreamPositionAsync(string streamName, CancellationToken cancellationToken = default)
    {
        var position = _streams.ContainsKey(streamName) 
            ? _streams[streamName].Count 
            : 0;
        
        return Task.FromResult(new StreamPosition
        {
            Position = position,
            Timestamp = DateTime.UtcNow
        }); // Production: sync result wrapped
    }

    public Task CreateStreamAsync(StreamDefinition stream, CancellationToken cancellationToken = default)
    {
        _streams[stream.StreamName] = new List<StreamEvent>();
        return Task.CompletedTask;
    }

    public Task<StreamInfo> GetStreamInfoAsync(string streamName, CancellationToken cancellationToken = default)
    {
        var eventCount = _streams.ContainsKey(streamName) ? _streams[streamName].Count : 0;
        
        return Task.FromResult(new StreamInfo
        {
            StreamName = streamName,
            EventCount = eventCount,
            CreatedAt = DateTime.UtcNow,
            LastUpdated = DateTime.UtcNow
        }); // Production: sync result wrapped
    }

    public Task<ReplayResult> ReplayEventsAsync(string streamName, StreamPosition from, StreamPosition to, Func<StreamEvent, Task> handler, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new ReplayResult
        {
            StreamName = streamName,
            FromPosition = from,
            ToPosition = to,
            Completed = true
        }); // Production: sync result wrapped
    }

    private class EventStream : IEventStream
    {
        public EventStream(string streamName)
        {
            StreamName = streamName;
            CurrentPosition = new StreamPosition();
        }

        public string StreamName { get; }
        public StreamPosition CurrentPosition { get; }

        public Task StopAsync(CancellationToken cancellationToken = default)
        {
            return Task.CompletedTask;
        }

        public ValueTask DisposeAsync()
        {
            return ValueTask.CompletedTask; // Production: value task completed
        }
    }
}
