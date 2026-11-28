namespace KoreNet.OmegaEngine.TruthMesh;

/// <summary>
/// §11 multidimensional truth graph over <see cref="TruthObject"/>.
/// Indexes objects across the twelve directive dimensions and supports
/// dependency traversal, conflict analysis and point-in-time reconstruction
/// (§31). The graph never edits the objects it indexes — a new version is a
/// new node, so history is preserved.
/// </summary>
public sealed class TruthGraph
{
    /// <summary>The twelve §11 dimensions.</summary>
    public static readonly IReadOnlyList<string> Dimensions =
    [
        "evidence", "time", "institution", "asset", "jurisdiction", "finality",
        "identity", "liquidity", "obligation", "sovereignty", "risk", "provenance",
    ];

    /// <summary>A detected conflict: objects asserting the same transaction identity with divergent facts.</summary>
    public sealed record TruthConflict(
        string TransactionId,
        string Dimension,
        IReadOnlyList<string> Values,
        IReadOnlyList<string> Commitments);

    private readonly List<TruthObject> _objects = [];
    private readonly Dictionary<string, List<TruthObject>> _byEvent = new(StringComparer.Ordinal);
    private readonly Dictionary<string, Dictionary<string, List<TruthObject>>> _index = new(StringComparer.Ordinal);

    public IReadOnlyList<TruthObject> Objects => _objects;

    public void Add(TruthObject obj)
    {
        _objects.Add(obj);
        if (!_byEvent.TryGetValue(obj.EventId, out var versions))
            _byEvent[obj.EventId] = versions = [];
        versions.Add(obj);

        foreach (var dim in Dimensions)
            foreach (var value in DimensionValues(obj, dim).Distinct(StringComparer.Ordinal))
            {
                if (!_index.TryGetValue(dim, out var dimIndex))
                    _index[dim] = dimIndex = new Dictionary<string, List<TruthObject>>(StringComparer.Ordinal);
                if (!dimIndex.TryGetValue(value, out var bucket))
                    dimIndex[value] = bucket = [];
                bucket.Add(obj);
            }
    }

    /// <summary>All objects sharing a dimension value — e.g. every object for an institution.</summary>
    public IReadOnlyList<TruthObject> ByDimension(string dimension, string value) =>
        _index.TryGetValue(dimension, out var dim) && dim.TryGetValue(value, out var bucket)
            ? bucket
            : [];

    /// <summary>
    /// Transitive dependency traversal following <see cref="TruthObject.DependencyRefs"/>
    /// (refs resolve to EventIds). Returns the reachable set in dependency-first
    /// order plus any cycles — a cycle is reported, not silently traversed forever.
    /// </summary>
    public (IReadOnlyList<string> Reachable, IReadOnlyList<string> Cycles) DependenciesOf(string eventId)
    {
        var reachable = new List<string>();
        var cycles = new List<string>();
        var visited = new HashSet<string>(StringComparer.Ordinal);
        var inStack = new HashSet<string>(StringComparer.Ordinal);
        var stack = new List<string>();

        void Visit(string id)
        {
            if (visited.Contains(id)) return;
            if (inStack.Contains(id))
            {
                var start = stack.IndexOf(id);
                cycles.Add(string.Join("->", stack.Skip(start).Append(id)));
                return;
            }
            inStack.Add(id);
            stack.Add(id);
            if (_byEvent.TryGetValue(id, out var versions))
                foreach (var dep in versions[^1].DependencyRefs)
                    Visit(dep);
            stack.RemoveAt(stack.Count - 1);
            inStack.Remove(id);
            visited.Add(id);
            reachable.Add(id);
        }

        Visit(eventId);
        reachable.Remove(eventId);
        return (reachable, cycles);
    }

    /// <summary>
    /// Conflict analysis: objects asserting the same TransactionId whose core
    /// facts (amount, currency, or truth classification) diverge. Divergent
    /// versions of the *same* event lineage are evolution, not conflict —
    /// conflict requires distinct EventIds.
    /// </summary>
    public IReadOnlyList<TruthConflict> Conflicts()
    {
        var conflicts = new List<TruthConflict>();
        foreach (var group in _objects
                     .Where(o => !string.IsNullOrEmpty(o.TransactionId))
                     .GroupBy(o => o.TransactionId, StringComparer.Ordinal))
        {
            var distinctEvents = group.Select(o => o.EventId).Distinct(StringComparer.Ordinal).ToList();
            if (distinctEvents.Count < 2) continue;

            void Check(string dim, Func<TruthObject, string> key)
            {
                var values = group.Select(o => key(o)).Distinct(StringComparer.Ordinal).ToList();
                if (values.Count > 1)
                    conflicts.Add(new TruthConflict(
                        group.Key, dim, values,
                        group.Select(TruthObjectCommitment.Of).ToList()));
            }

            Check("asset", o => $"{o.Asset}|{o.Amount}|{o.Currency}");
            Check("finality", o => o.Finality.ToString());
            Check("authority", o => o.SourceAuthority);
        }
        return conflicts;
    }

    /// <summary>
    /// §31 point-in-time reconstruction: the latest committed version of every
    /// event whose ValidFrom is at or before <paramref name="instant"/>.
    /// </summary>
    public IReadOnlyList<TruthObject> ReconstructAt(DateTimeOffset instant) =>
        _byEvent.Values
            .Select(versions => versions
                .Where(v => v.ValidFrom <= instant)
                .OrderByDescending(v => v.Version)
                .FirstOrDefault())
            .Where(v => v is not null)
            .Cast<TruthObject>()
            .ToList();

    /// <summary>Maps a truth object onto its values for each §11 dimension.</summary>
    private static IEnumerable<string> DimensionValues(TruthObject o, string dimension) =>
        dimension switch
        {
            "evidence" => o.EvidenceRefs,
            "time" => [o.ValidFrom.ToString("yyyy-MM-dd")],
            "institution" => [o.InstitutionId],
            "asset" => [o.Asset, o.Currency],
            "jurisdiction" => [o.Jurisdiction],
            "finality" => [o.Finality.ToString()],
            "identity" => o.IdentityRefs,
            "liquidity" => [o.LiquidityClassification],
            "obligation" => [$"{o.LedgerRef}|{o.AccountRef}"],
            "sovereignty" => [$"{o.InstitutionId}|{o.Jurisdiction}"],
            "risk" => [o.Classification.ToString()],
            "provenance" => o.Provenance,
            _ => [],
        };
}
