using System.Collections.Concurrent;
using KoreCorridors.Core.Models;
using Microsoft.Extensions.Logging;

namespace KoreCorridors.Core.Services;

/// <summary>Manages corridor lifecycle: create, authorize, enable, freeze, thaw.</summary>
public sealed class CorridorService : IDisposable
{
    private readonly ConcurrentDictionary<string, Corridor> _corridors = new();
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _corridorLocks = new();
    private readonly ILogger<CorridorService> _logger;

    public CorridorService(ILogger<CorridorService> logger) => _logger = logger;

    public Corridor Create(string sourceInstitution, string destInstitution,
        string sourceCountry, string destCountry, string sourceCurrency, string destCurrency, string railType)
    {
        var corridor = new Corridor
        {
            CorridorId = $"{sourceCountry}-{destCountry}-{railType}-{Guid.NewGuid().ToString("N")[..8]}",
            SourceInstitutionId = sourceInstitution,
            DestinationInstitutionId = destInstitution,
            SourceCountry = sourceCountry,
            DestinationCountry = destCountry,
            SourceCurrency = sourceCurrency,
            DestinationCurrency = destCurrency,
            RailType = railType,
            Status = "Created",
            IsAuthorized = false,
            IsEnabled = false
        };
        _corridors[corridor.CorridorId] = corridor;
        _logger.LogInformation("Corridor {CorridorId} created: {Source} -> {Dest} via {Rail}",
            corridor.CorridorId, sourceCountry, destCountry, railType);
        return corridor;
    }

    public Corridor? Authorize(string corridorId)
    {
        var sem = _corridorLocks.GetOrAdd(corridorId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_corridors.TryGetValue(corridorId, out var corridor)) return null;
            var updated = corridor with { IsAuthorized = true, Status = "Authorized" };
            _corridors[corridorId] = updated;
            _logger.LogInformation("Corridor {CorridorId} authorized", corridorId);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public Corridor? Enable(string corridorId)
    {
        var sem = _corridorLocks.GetOrAdd(corridorId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_corridors.TryGetValue(corridorId, out var corridor)) return null;
            if (!corridor.IsAuthorized)
                throw new InvalidOperationException($"Corridor {corridorId} must be authorized before enabling.");
            var updated = corridor with { IsEnabled = true, Status = "Active" };
            _corridors[corridorId] = updated;
            _logger.LogInformation("Corridor {CorridorId} enabled", corridorId);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public Corridor? Freeze(string corridorId, string reason)
    {
        var sem = _corridorLocks.GetOrAdd(corridorId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_corridors.TryGetValue(corridorId, out var corridor)) return null;
            var updated = corridor with { IsFrozen = true, IsEnabled = false, Status = "Frozen", FreezeReason = reason };
            _corridors[corridorId] = updated;
            _logger.LogWarning("Corridor {CorridorId} FROZEN: {Reason}", corridorId, reason);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public Corridor? Thaw(string corridorId)
    {
        var sem = _corridorLocks.GetOrAdd(corridorId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_corridors.TryGetValue(corridorId, out var corridor)) return null;
            if (!corridor.IsFrozen) return corridor;
            // Thaw only unfreezes — does NOT auto-enable. Caller must explicitly call Enable() to re-activate.
            var restoredStatus = corridor.IsAuthorized ? "Authorized" : "Created";
            var updated = corridor with { IsFrozen = false, IsEnabled = false, Status = restoredStatus, FreezeReason = null };
            _corridors[corridorId] = updated;
            _logger.LogInformation("Corridor {CorridorId} thawed. Status: {Status}, Enabled: {IsEnabled}", corridorId, updated.Status, updated.IsEnabled);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public Corridor? UpdateDrift(string corridorId, decimal driftScore, int consecutiveFailures, int freezeThreshold)
    {
        var sem = _corridorLocks.GetOrAdd(corridorId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_corridors.TryGetValue(corridorId, out var corridor)) return null;
            var shouldFreeze = consecutiveFailures >= freezeThreshold;
            var updated = corridor with
            {
                DriftScore = driftScore,
                ConsecutiveFailures = consecutiveFailures,
                IsFrozen = shouldFreeze || corridor.IsFrozen,
                IsEnabled = shouldFreeze ? false : corridor.IsEnabled,
                Status = shouldFreeze ? "AutoFrozen" : corridor.Status,
                FreezeReason = shouldFreeze ? $"Auto-frozen: {consecutiveFailures} consecutive failures" : corridor.FreezeReason
            };
            _corridors[corridorId] = updated;
            if (shouldFreeze)
                _logger.LogWarning("Corridor {CorridorId} auto-frozen after {Failures} consecutive failures", corridorId, consecutiveFailures);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public Corridor? Get(string corridorId)
    {
        _corridors.TryGetValue(corridorId, out var corridor);
        return corridor;
    }

    public IReadOnlyList<Corridor> GetAll() => _corridors.Values.ToList();
    public IReadOnlyList<Corridor> GetActive() => _corridors.Values.Where(c => c.IsEnabled && !c.IsFrozen).ToList();
    public IReadOnlyList<Corridor> GetFrozen() => _corridors.Values.Where(c => c.IsFrozen).ToList();

    public void Dispose()
    {
        foreach (var sem in _corridorLocks.Values)
            sem.Dispose();
        _corridorLocks.Clear();
    }
}
