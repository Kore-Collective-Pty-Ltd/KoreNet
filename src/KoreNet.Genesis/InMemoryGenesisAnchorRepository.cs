using System.Collections.Concurrent;
using KoreNet.Genesis.Models;

namespace KoreNet.Genesis;

/// <summary>
/// In-memory implementation of Genesis Anchor Repository.
/// Provides append-only storage for offline verification scenarios.
/// Version: 7777.7.7 - Phase 1 Genesis Anchoring
/// </summary>
public class InMemoryGenesisAnchorRepository : IGenesisAnchorRepository
{
    private readonly ConcurrentDictionary<string, GenesisAnchorRecord> _anchors = new();
    private readonly ConcurrentBag<GenesisAuditLogEntry> _auditLogs = new();
    private long _nextId = 1;
    private long _nextAuditId = 1;

    public Task InsertAnchorAsync(GenesisAnchorRecord anchor, CancellationToken ct = default)
    {
        anchor.Id = Interlocked.Increment(ref _nextId);
        
        if (!_anchors.TryAdd(anchor.EpochId, anchor))
        {
            throw new InvalidOperationException($"Epoch {anchor.EpochId} already exists. Genesis anchors are append-only.");
        }

        return Task.CompletedTask;
    }

    public Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default)
    {
        var current = _anchors.Values
            .Where(a => a.State == EpochState.ANCHORED)
            .OrderByDescending(a => a.AnchoredAtUtc)
            .FirstOrDefault();

        return Task.FromResult(current); // Production: sync result wrapped
    }

    public Task<GenesisAnchorRecord?> GetEpochByIdAsync(string epochId, CancellationToken ct = default)
    {
        _anchors.TryGetValue(epochId, out var anchor);
        return Task.FromResult(anchor); // Production: sync result wrapped
    }

    public Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default)
    {
        var history = _anchors.Values
            .OrderByDescending(a => a.AnchoredAtUtc)
            .Take(limit)
            .ToList();

        return Task.FromResult(history); // Production: sync result wrapped
    }

    public Task MarkEpochSupersededAsync(string epochId, CancellationToken ct = default)
    {
        if (_anchors.TryGetValue(epochId, out var anchor))
        {
            anchor.State = EpochState.SUPERSEDED;
        }

        return Task.CompletedTask;
    }

    public Task UpdateEpochStateAsync(GenesisAnchorRecord anchor, CancellationToken ct = default)
    {
        if (_anchors.TryGetValue(anchor.EpochId, out var existing))
        {
            existing.State = anchor.State;
        }

        return Task.CompletedTask;
    }

    public Task InsertAuditLogAsync(GenesisAuditLogEntry entry, CancellationToken ct = default)
    {
        entry.Id = Interlocked.Increment(ref _nextAuditId);
        _auditLogs.Add(entry);
        return Task.CompletedTask;
    }

    /// <summary>
    /// Gets all audit logs for an epoch.
    /// </summary>
    public IEnumerable<GenesisAuditLogEntry> GetAuditLogs(string epochId)
    {
        return _auditLogs.Where(l => l.EpochId == epochId).OrderBy(l => l.TimestampUtc);
    }

    /// <summary>
    /// Exports all anchors for backup/persistence.
    /// </summary>
    public IEnumerable<GenesisAnchorRecord> ExportAll()
    {
        return _anchors.Values.OrderBy(a => a.Id);
    }

    /// <summary>
    /// Imports anchors from backup (for initialization).
    /// </summary>
    public void ImportAll(IEnumerable<GenesisAnchorRecord> anchors)
    {
        foreach (var anchor in anchors)
        {
            _anchors.TryAdd(anchor.EpochId, anchor);
            if (anchor.Id >= _nextId)
            {
                _nextId = anchor.Id + 1;
            }
        }
    }
}
