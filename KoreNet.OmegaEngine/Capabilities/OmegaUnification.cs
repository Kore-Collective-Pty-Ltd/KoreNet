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

    /// <summary>The unified view: undisputed ids, safe alias targets, and conflicts.</summary>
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
        var claims = registrations.OrderBy(r => r.Scope, StringComparer.Ordinal)
            .ThenBy(r => r.CapabilityId, StringComparer.Ordinal)
            .ThenBy(r => r.Alias, StringComparer.Ordinal).ToArray();
        var conflicts = new SortedSet<string>(StringComparer.Ordinal);
        var valid = claims.Where(r => !string.IsNullOrWhiteSpace(r.CapabilityId)).ToArray();
        foreach (var claim in claims.Where(r => string.IsNullOrWhiteSpace(r.CapabilityId)))
            conflicts.Add($"{claim.Scope}: empty capability id");

        var groups = valid.GroupBy(r => r.CapabilityId, StringComparer.Ordinal).ToArray();
        var claimedIds = groups.Select(g => g.Key).ToHashSet(StringComparer.Ordinal);
        var ids = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var group in groups)
        {
            if (group.Count() == 1)
                ids.Add(group.Key);
            else
                conflicts.Add($"duplicate capability id '{group.Key}' claimed by {string.Join(", ", group.Select(r => r.Scope))}");
        }

        var aliases = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var group in valid.Where(r => !string.IsNullOrWhiteSpace(r.Alias))
                     .GroupBy(r => r.Alias!, StringComparer.Ordinal))
        {
            var alias = group.Key;
            var targets = group.Select(r => r.CapabilityId).Distinct(StringComparer.Ordinal)
                .Order(StringComparer.Ordinal).ToArray();
            if (targets.Length > 1)
                conflicts.Add($"alias '{alias}' claimed by multiple capabilities: {string.Join(", ", targets)}");
            if (claimedIds.Contains(alias))
                conflicts.Add($"alias '{alias}' collides with a registered capability id");
            // Never route an ambiguous alias or any alias to a disputed identity.
            if (targets.Length == 1 && !claimedIds.Contains(alias) && ids.Contains(targets[0]))
                aliases.Add(alias, targets[0]);
        }

        return new UnifiedView(ids.ToList(), aliases, conflicts.ToList());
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

        var operational = view.CapabilityIds.Count == 3
                          && view.Conflicts.Count == 2
                          && view.Aliases.Count == 1 && view.Aliases.ContainsKey("unification");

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
