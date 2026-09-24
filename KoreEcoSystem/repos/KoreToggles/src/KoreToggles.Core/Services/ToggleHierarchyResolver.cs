using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;
using Microsoft.Extensions.Logging;

namespace KoreToggles.Core.Services;

public sealed class ToggleHierarchyResolver
{
    private readonly IToggleStore _store;
    private readonly ILogger<ToggleHierarchyResolver> _logger;

    public ToggleHierarchyResolver(IToggleStore store, ILogger<ToggleHierarchyResolver> logger)
    {
        _store = store;
        _logger = logger;
    }

    public async Task<Toggle?> ResolveAsync(ResolveRequest req, CancellationToken ct = default)
    {
        // Resolution order: Currency > Core > Rail > Corridor > Institution > Global
        // Most specific scope wins
        var scopes = BuildScopeHierarchy(req);

        foreach (var scope in scopes)
        {
            var toggle = await _store.GetAsync(req.ToggleName, scope, ct);
            if (toggle is not null)
            {
                _logger.LogDebug("Toggle {Name} resolved at scope {Scope}", req.ToggleName, scope);
                return toggle;
            }
        }

        _logger.LogWarning("Toggle {Name} not found at any scope - defaulting to disabled (fail closed)", req.ToggleName);
        return new Toggle
        {
            Name = req.ToggleName,
            Scope = "Global",
            Enabled = false // Fail closed: unknown toggles are disabled
        };
    }

    private static List<string> BuildScopeHierarchy(ResolveRequest req)
    {
        var scopes = new List<string>();

        if (!string.IsNullOrEmpty(req.CurrencyCode))
            scopes.Add($"Currency:{req.CurrencyCode}");
        if (!string.IsNullOrEmpty(req.KoreId))
            scopes.Add($"KoreID:{req.KoreId}");
        if (!string.IsNullOrEmpty(req.RailId))
            scopes.Add($"Rail:{req.RailId}");
        if (!string.IsNullOrEmpty(req.CorridorId))
            scopes.Add($"Corridor:{req.CorridorId}");
        if (!string.IsNullOrEmpty(req.InstitutionId))
            scopes.Add($"Institution:{req.InstitutionId}");

        scopes.Add("Global");
        return scopes;
    }
}
