namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// Cascade ripple graph (cascade-of-cascades): given an originating family,
/// computes the ordered downstream fan-out over the declared family
/// dependency edges — each family appears exactly once, in breadth order,
/// with cycle protection. An event in family F ripples to every family
/// transitively reachable through F's downstream edges.
/// </summary>
public sealed class RippleGraph
{
    public sealed record RippleWave(int Depth, IReadOnlyList<CascadeFamily> Families);

    public sealed record RipplePlan(
        CascadeFamily Origin,
        IReadOnlyList<RippleWave> Waves,
        IReadOnlyList<string> Cycles);

    private readonly IReadOnlyDictionary<CascadeFamily, IReadOnlyList<CascadeFamily>> _downstream;

    public RippleGraph(IEnumerable<CascadeDefinition> definitions)
    {
        _downstream = definitions.ToDictionary(d => d.Family, d => d.Triggers);
    }

    /// <summary>
    /// Compute the ripple plan for an origin family: BFS over downstream edges,
    /// depth = shortest path from origin. Cycles are reported (an edge back to
    /// a visited family) but never traversed — a family ripples once.
    /// </summary>
    public RipplePlan Plan(CascadeFamily origin)
    {
        var waves = new List<RippleWave>();
        var cycles = new List<string>();
        var visited = new HashSet<CascadeFamily> { origin };
        var frontier = new List<CascadeFamily> { origin };
        var depth = 0;

        while (frontier.Count > 0)
        {
            var next = new List<CascadeFamily>();
            foreach (var f in frontier)
            {
                if (!_downstream.TryGetValue(f, out var downstream)) continue;
                foreach (var d in downstream)
                {
                    if (!visited.Add(d))
                    {
                        cycles.Add($"{f}→{d} (already rippled — cycle edge reported, not traversed)");
                        continue;
                    }
                    next.Add(d);
                }
            }
            if (next.Count > 0)
            {
                depth++;
                waves.Add(new RippleWave(depth, next));
                frontier = next;
            }
            else
            {
                frontier = new List<CascadeFamily>();
            }
        }

        return new RipplePlan(origin, waves, cycles);
    }

    /// <summary>All families reachable from origin (excluding origin itself).</summary>
    public IReadOnlySet<CascadeFamily> ReachableFrom(CascadeFamily origin) =>
        Plan(origin).Waves.SelectMany(w => w.Families).ToHashSet();
}
