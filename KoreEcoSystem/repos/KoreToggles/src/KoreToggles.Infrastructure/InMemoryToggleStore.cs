using System.Collections.Concurrent;
using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;

namespace KoreToggles.Infrastructure;

public sealed class InMemoryToggleStore : IToggleStore
{
    private readonly ConcurrentDictionary<string, Toggle> _toggles = new();
    private readonly ConcurrentDictionary<string, ToggleChangeRecord> _changes = new();

    public InMemoryToggleStore()
    {
        // Seed default toggles
        var defaults = new[]
        {
            "RailEnabled", "CoreEnabled", "LiquidityEnabled", "RegulatorReportingEnabled",
            "SentinelOverrideAllowed", "DriftToleranceThreshold", "InfinityMode",
            "OmegaMode", "SovereignAuditMode", "QuantumMode", "CelestialMode"
        };
        foreach (var name in defaults)
        {
            var key = $"{name}:Global";
            _toggles[key] = new Toggle { Name = name, Scope = "Global", Enabled = false };
        }
    }

    public Task<Toggle?> GetAsync(string name, string scope, CancellationToken ct = default)
    {
        _toggles.TryGetValue($"{name}:{scope}", out var toggle);
        return Task.FromResult(toggle);
    }

    public Task SetAsync(Toggle toggle, CancellationToken ct = default)
    {
        _toggles[$"{toggle.Name}:{toggle.Scope}"] = toggle;
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<Toggle>> GetAllForScopeAsync(string scope, CancellationToken ct = default)
    {
        var result = _toggles.Values.Where(t => t.Scope == scope).ToList();
        return Task.FromResult<IReadOnlyList<Toggle>>(result);
    }

    public Task<ToggleChangeRecord?> GetChangeAsync(string changeId, CancellationToken ct = default)
    {
        _changes.TryGetValue(changeId, out var change);
        return Task.FromResult(change);
    }

    public Task SaveChangeAsync(ToggleChangeRecord change, CancellationToken ct = default)
    {
        _changes[change.ChangeId] = change;
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<ToggleChangeRecord>> GetHistoryAsync(string toggleName, int limit = 50, CancellationToken ct = default)
    {
        var result = _changes.Values.Where(c => c.ToggleName == toggleName).OrderByDescending(c => c.RequestedAt).Take(limit).ToList();
        return Task.FromResult<IReadOnlyList<ToggleChangeRecord>>(result);
    }
}
