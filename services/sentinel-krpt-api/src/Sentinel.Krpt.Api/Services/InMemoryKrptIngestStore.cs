using Sentinel.Krpt.Api.Models;

namespace Sentinel.Krpt.Api.Services;

/// <summary>
/// In-memory implementation of KRPT event storage.
/// Thread-safe using a simple lock. Events are ephemeral and lost on pod restart.
/// </summary>
public sealed class InMemoryKrptIngestStore : IKrptIngestStore
{
    private readonly object _sync = new();
    private readonly List<KrptEvent> _events = new();
    private const int MaxEvents = 10000;

    public Task AddAsync(KrptEvent evt, CancellationToken ct = default)
    {
        lock (_sync)
        {
            _events.Add(evt);
            
            // Trim old events if we exceed max capacity
            if (_events.Count > MaxEvents)
            {
                var toRemove = _events.Count - MaxEvents;
                _events.RemoveRange(0, toRemove);
            }
        }
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take, CancellationToken ct = default)
    {
        List<KrptEvent> snapshot;
        lock (_sync)
        {
            snapshot = _events
                .OrderByDescending(e => e.RaisedAtUtc)
                .Take(take <= 0 ? 100 : take)
                .ToList();
        }

        return Task.FromResult<IReadOnlyList<KrptEvent>>(snapshot);
    }
}
