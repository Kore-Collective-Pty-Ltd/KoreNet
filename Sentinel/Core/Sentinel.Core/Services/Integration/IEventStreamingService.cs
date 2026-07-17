using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Integration;

public interface IEventStreamingService
{
    Task PublishEventAsync<T>(Event<T> @event, CancellationToken cancellationToken = default);
    Task PublishEventsAsync<T>(IEnumerable<Event<T>> events, CancellationToken cancellationToken = default);
    Task<IEventStream> SubscribeToStreamAsync(string streamName, EventStreamOptions options, Func<StreamEvent, Task> handler, CancellationToken cancellationToken = default);
    Task<IEnumerable<StreamEvent>> ReadEventsAsync(string streamName, Models.StreamPosition position, int count = 100, CancellationToken cancellationToken = default);
    Task<Models.StreamPosition> GetStreamPositionAsync(string streamName, CancellationToken cancellationToken = default);
    Task CreateStreamAsync(StreamDefinition stream, CancellationToken cancellationToken = default);
    Task<StreamInfo> GetStreamInfoAsync(string streamName, CancellationToken cancellationToken = default);
    Task<ReplayResult> ReplayEventsAsync(string streamName, Models.StreamPosition from, Models.StreamPosition to, Func<StreamEvent, Task> handler, CancellationToken cancellationToken = default);
}

public class Event<T>
{
    public string EventId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string StreamName { get; set; } = string.Empty;
    public T? Data { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
    public DateTime OccurredAt { get; set; }
    public string AggregateId { get; set; } = string.Empty;
}

public class StreamEvent
{
    public string EventId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string StreamName { get; set; } = string.Empty;
    public long StreamPosition { get; set; }
    public object Data { get; set; } = new();
    public Dictionary<string, string> Metadata { get; set; } = new();
    public DateTime OccurredAt { get; set; }
    public string AggregateId { get; set; } = string.Empty;
}

public class EventStreamOptions
{
    public long StartPosition { get; set; }
    public bool IncludeHistory { get; set; }
}

public interface IEventStream : IAsyncDisposable
{
    string StreamName { get; }
    Models.StreamPosition CurrentPosition { get; }
    Task StopAsync(CancellationToken cancellationToken = default);
}

public class StreamDefinition
{
    public string StreamName { get; set; } = string.Empty;
    public int PartitionCount { get; set; } = 1;
}

public class StreamInfo
{
    public string StreamName { get; set; } = string.Empty;
    public long EventCount { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime LastUpdated { get; set; }
}

public class ReplayResult
{
    public string StreamName { get; set; } = string.Empty;
    public Models.StreamPosition FromPosition { get; set; } = new();
    public Models.StreamPosition ToPosition { get; set; } = new();
    public bool Completed { get; set; }
}
