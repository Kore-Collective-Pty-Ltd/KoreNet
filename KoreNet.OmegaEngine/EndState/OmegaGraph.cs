namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// One node of the Omega integration/dependency graph — a catalogue entry
/// paired with its evaluated end-state report. Optional read surface:
/// derived entirely from evidence and feeds nothing back into the ladder.
/// </summary>
public sealed record OmegaGraphNode(
    string CatalogueId,
    string Name,
    OmegaTier Tier,
    OmegaEndState State,
    OmegaEndState InternalAttainment,
    string? ImplementedBy,
    IReadOnlyList<string> UnmetCriteria,
    IReadOnlyList<string> ExternalBlockers);

/// <summary>
/// A declared dependency edge: <see cref="DependsOn"/> must hold for
/// <see cref="Entry"/>. <see cref="DependencyState"/> is the dependency's own
/// evaluated state (null when unregistered) — the edge reports the dep's real
/// position, not the dependent's claim about it.
/// </summary>
public sealed record OmegaGraphEdge(
    string DependsOn,
    string Entry,
    OmegaEndState? DependencyState);

public sealed record OmegaGraph(
    IReadOnlyList<OmegaGraphNode> Nodes,
    IReadOnlyList<OmegaGraphEdge> Edges);

/// <summary>One entry held back by an external blocker, with where its internal work stands.</summary>
public sealed record OmegaBlockerRef(
    string CatalogueId,
    string Name,
    OmegaEndState State,
    OmegaEndState InternalAttainment);

/// <summary>A deduplicated external blocker attributed to every entry it blocks.</summary>
public sealed record OmegaBlockerGroup(
    string Blocker,
    int AffectedCount,
    IReadOnlyList<OmegaBlockerRef> Affected);

/// <summary>
/// Pure projection of the catalogue + evaluated report into the optional
/// graph and external-dependency-tracking surfaces. Read-only by construction
/// — it never writes evidence, never alters evaluation.
/// </summary>
public static class OmegaGraphProjection
{
    public static OmegaGraph Build(
        IReadOnlyList<OmegaCatalogueEntry> catalogue, OmegaConvergenceReport report)
    {
        var states = report.Entries.ToDictionary(e => e.CatalogueId, StringComparer.OrdinalIgnoreCase);
        var nodes = catalogue.Select(c =>
        {
            states.TryGetValue(c.CatalogueId, out var r);
            return new OmegaGraphNode(
                c.CatalogueId, c.Name, c.Tier,
                r?.State ?? OmegaEndState.Discovered,
                r?.InternalAttainment ?? OmegaEndState.Discovered,
                c.ImplementedBy,
                r?.UnmetCriteria ?? [],
                r?.ExternalBlockers ?? []);
        }).ToList();
        var edges = catalogue
            .SelectMany(c => c.Dependencies.Select(d =>
                new OmegaGraphEdge(d, c.CatalogueId,
                    states.TryGetValue(d, out var dep) ? dep.State : null)))
            .ToList();
        return new OmegaGraph(nodes, edges);
    }

    /// <summary>
    /// External dependency tracking: deduplicates blockers and attributes each
    /// to every affected entry — /omega/lights shows the flat list; this
    /// answers "who is waiting on it".
    /// </summary>
    public static IReadOnlyList<OmegaBlockerGroup> BuildBlockers(OmegaConvergenceReport report) =>
        report.Entries
            .SelectMany(e => e.ExternalBlockers.Select(b => (blocker: b, entry: e)))
            .GroupBy(x => x.blocker, StringComparer.OrdinalIgnoreCase)
            .Select(g => new OmegaBlockerGroup(g.Key, g.Count(),
                g.Select(x => new OmegaBlockerRef(
                    x.entry.CatalogueId, x.entry.Name, x.entry.State, x.entry.InternalAttainment))
                    .ToList()))
            .OrderByDescending(g => g.AffectedCount)
            .ThenBy(g => g.Blocker, StringComparer.OrdinalIgnoreCase)
            .ToList();
}
