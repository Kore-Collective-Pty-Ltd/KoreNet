using System.Collections.Concurrent;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

/// <summary>
/// Thread-safe in-memory implementation of IKrptEventStore.
/// Maintains a bounded list of KRPT events (max 1000) with automatic eviction of oldest events.
/// This implementation is suitable for development and single-instance deployments.
/// For production multi-instance deployments, consider implementing a database-backed store.
/// </summary>
public sealed class InMemoryKrptEventStore : IKrptEventStore
{
    private const int MaxEvents = 1000;
    private readonly ConcurrentQueue<KrptEvent> _events = new();
    private readonly object _trimLock = new();
    private int _count;

    public Task<KrptEvent> AddAsync(KrptEvent evt, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        evt.Id = evt.Id == Guid.Empty ? Guid.NewGuid() : evt.Id;
        evt.IngestedAtUtc = DateTime.UtcNow;

        _events.Enqueue(evt);
        Interlocked.Increment(ref _count);

        TrimIfNeeded();

        return Task.FromResult(evt);
    }

    public Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take = 100, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        take = Math.Clamp(take, 1, MaxEvents);

        var result = _events
            .ToArray()
            .OrderByDescending(e => e.RaisedAtUtc)
            .ThenByDescending(e => e.IngestedAtUtc)
            .Take(take)
            .ToList();

        return Task.FromResult<IReadOnlyList<KrptEvent>>(result);
    }

    public Task<int> GetCountAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        return Task.FromResult(Volatile.Read(ref _count));
    }

    private void TrimIfNeeded()
    {
        if (Volatile.Read(ref _count) <= MaxEvents)
            return;

        lock (_trimLock)
        {
            while (_events.Count > MaxEvents && _events.TryDequeue(out _))
            {
                Interlocked.Decrement(ref _count);
            }
        }
    }
}
