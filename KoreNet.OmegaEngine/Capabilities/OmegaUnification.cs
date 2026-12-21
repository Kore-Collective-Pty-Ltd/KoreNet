namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω06 OmegaUnification — ecosystem interoperability.
/// </summary>
/// <remarks>
/// Unifies capability registrations drawn from multiple scopes into a single
/// registry view: identity uniqueness is verified, scope-prefixed aliases are
/// resolved, and any registration claiming an id another entry owns is a
/// finding — two components claiming the same identity is exactly the
/// interoperability failure this capability exists to prevent.
/// </remarks>
public sealed class OmegaUnificationService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-06", "OmegaUnification",
        "Ecosystem interoperability — unified capability registry view",
        ["korenet-certification-registry"], new Dictionary<string, string>
        {
            ["registry.v1"] = "capability-identity",
        });

    /// <summary>The unified view: distinct ids, alias targets, and conflicts.</summary>
    public sealed record UnifiedView(
        IReadOnlyList<string> CapabilityIds,
        IReadOnlyDictionary<string, string> Aliases,
        IReadOnlyList<string> Conflicts);

    /// <summary>
    /// Merge registrations into one identity map. A duplicate id across scopes
    /// is a conflict, never silently last-writer-wins.
    /// </summary>
    public UnifiedView Unify(IEnumerable<(string Scope, string CapabilityId, string? Alias)> registrations)
    {
        var ids = new SortedSet<string>(StringComparer.Ordinal);
        var aliases = new SortedDictionary<string, string>(StringComparer.Ordinal);
        var conflicts = new List<string>();

        foreach (var (scope, id, alias) in registrations)
        {
            if (string.IsNullOrWhiteSpace(id))
            {
                conflicts.Add($"{scope}: empty capability id");
                continue;
            }
            if (!ids.Add(id))
            {
                conflicts.Add($"{scope}: duplicate capability id '{id}'");
            }
            if (!string.IsNullOrWhiteSpace(alias))
            {
                if (aliases.TryGetValue(alias, out var existing) && existing != id)
                {
                    conflicts.Add($"{scope}: alias '{alias}' claimed by both '{existing}' and '{id}'");
                }
                else
                {
                    aliases[alias] = id;
                }
            }
        }

        foreach (var alias in aliases.Keys)
        {
            if (ids.Contains(alias))
                conflicts.Add($"alias '{alias}' collides with a registered capability id");
        }

        return new UnifiedView(ids.ToList(), aliases, conflicts);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        // Self-verification over a deterministic corpus: the unifier must catch
        // the planted duplicate and the planted alias conflict.
        var view = Unify(
        [
            ("OMEGA", "OMEGA-01", "transcendental"),
            ("OMEGA", "OMEGA-06", "unification"),
            ("ABIF", "ABIF-FNB-001", "fnb"),
            ("SERVICE", "OMEGA-01", null),                 // planted duplicate id
            ("SERVICE", "svc-x", "fnb"),                    // planted alias conflict
        ]);

        var operational = view.CapabilityIds.Count == 4
                          && view.Conflicts.Count == 2
                          && view.Aliases.Count == 3;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: {view.Conflicts.Count} conflicts, {view.CapabilityIds.Count} ids" };

        var dataPoints = new Dictionary<string, string>
        {
            ["ids"] = view.CapabilityIds.Count.ToString(),
            ["aliases"] = view.Aliases.Count.ToString(),
            ["conflictsDetected"] = view.Conflicts.Count.ToString(),
        };
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational, dataPoints, findings,
            OmegaProbeDigest.Of(view.CapabilityIds.Concat(view.Conflicts))));
    }
}
