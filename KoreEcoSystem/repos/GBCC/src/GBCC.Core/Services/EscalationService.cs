using System.Collections.Concurrent;
using GBCC.Core.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.Core.Services;

/// <summary>Escalation ladder: track, assign, resolve operational incidents.</summary>
public sealed class EscalationService : IDisposable
{
    private readonly ConcurrentDictionary<string, EscalationEntry> _escalations = new();
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _escalationLocks = new();
    private readonly ILogger<EscalationService> _logger;

    public EscalationService(ILogger<EscalationService> logger) => _logger = logger;

    public EscalationEntry Escalate(string source, string severity, string description, string assignedTo)
    {
        var entry = new EscalationEntry
        {
            EscalationId = Guid.NewGuid().ToString("N"),
            Source = source,
            Severity = severity,
            Description = description,
            Status = "Open",
            AssignedTo = assignedTo
        };
        _escalations[entry.EscalationId] = entry;
        _logger.LogWarning("ESCALATION {Id} [{Severity}] from {Source}: {Description} -> {AssignedTo}",
            entry.EscalationId, severity, source, description, assignedTo);
        return entry;
    }

    public EscalationEntry? Resolve(string escalationId, string resolvedBy)
    {
        var sem = _escalationLocks.GetOrAdd(escalationId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_escalations.TryGetValue(escalationId, out var entry)) return null;
            if (entry.Status != "Open")
                throw new InvalidOperationException($"Escalation {escalationId} is not open");
            var updated = entry with { Status = "Resolved" };
            _escalations[escalationId] = updated;
            _logger.LogInformation("Escalation {Id} resolved by {ResolvedBy}", escalationId, resolvedBy);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public IReadOnlyList<EscalationEntry> GetOpen() => _escalations.Values.Where(e => e.Status == "Open").ToList();

    public void Dispose()
    {
        foreach (var sem in _escalationLocks.Values)
            sem.Dispose();
        _escalationLocks.Clear();
    }
}
