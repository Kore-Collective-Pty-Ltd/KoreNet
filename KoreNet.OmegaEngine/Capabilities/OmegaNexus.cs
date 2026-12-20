using Microsoft.Extensions.DependencyInjection;
namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω10 OmegaNexus — connectivity and interoperability.
/// </summary>
/// <remarks>
/// Builds the capability dependency graph: every declared dependency must
/// resolve to a registered node, every cycle is a finding, and isolated nodes
/// are reported — a capability connected to nothing is not interoperable.
/// </remarks>
public sealed class OmegaNexusService : IOmegaAggregateCapability
{
    private readonly IEnumerable<IOmegaCapabilityService>? _capabilities;
    private readonly IServiceProvider? _provider;

    /// <summary>DI constructor — resolves the registry lazily so aggregates do
    /// not form a circular dependency inside the enumerable.</summary>
    [ActivatorUtilitiesConstructor]
    public OmegaNexusService(IServiceProvider provider) => _provider = provider;

    /// <summary>Direct constructor — tests and pre-built registries.</summary>
    public OmegaNexusService(IEnumerable<IOmegaCapabilityService> capabilities) => _capabilities = capabilities;

    private IEnumerable<IOmegaCapabilityService> Registry =>
        _capabilities ?? _provider!.GetServices<IOmegaCapabilityService>();

    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-10", "OmegaNexus",
        "Connectivity and interoperability — dependency graph integrity",
        ["capability-registry"], new Dictionary<string, string>
        {
            ["graph.v1"] = "dependency-graph",
        });

    public sealed record GraphReport(
        int Nodes,
        int Edges,
        IReadOnlyList<string> UnresolvedDependencies,
        IReadOnlyList<string> Cycles,
        IReadOnlyList<string> IsolatedNodes);

    /// <summary>Build the graph over the supplied descriptors.</summary>
    public GraphReport Build(IReadOnlyList<OmegaCapabilityDescriptor> nodes)
    {
        var ids = nodes.Select(n => n.CapabilityId).ToHashSet(StringComparer.Ordinal);
        var edges = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        var unresolved = new List<string>();
        var edgeCount = 0;

        foreach (var node in nodes)
        {
            edges[node.CapabilityId] = [];
            foreach (var dep in node.Dependencies)
            {
                if (ids.Contains(dep))
                {
                    edges[node.CapabilityId].Add(dep);
                    edgeCount++;
                }
                else
                {
                    unresolved.Add($"{node.CapabilityId} -> {dep}");
                }
            }
        }

        var cycles = FindCycles(edges);
        var referenced = edges.Values.SelectMany(v => v).ToHashSet(StringComparer.Ordinal);
        var isolated = ids
            .Where(id => edges[id].Count == 0 && !referenced.Contains(id))
            .Order(StringComparer.Ordinal).ToList();

        return new GraphReport(nodes.Count, edgeCount, unresolved, cycles, isolated);
    }

    /// <summary>Iterative DFS cycle detection over the dependency graph.</summary>
    private static List<string> FindCycles(Dictionary<string, List<string>> edges)
    {
        var cycles = new List<string>();
        var state = edges.Keys.ToDictionary(k => k, _ => 0, StringComparer.Ordinal); // 0=white 1=grey 2=black

        foreach (var root in edges.Keys)
        {
            if (state[root] == 2)
            {
                continue;
            }
            var stack = new Stack<(string Node, IEnumerator<string> It)>();
            var path = new List<string>();
            stack.Push((root, edges[root].GetEnumerator()));
            state[root] = 1;
            path.Add(root);

            while (stack.Count > 0)
            {
                var (node, it) = stack.Peek();
                if (it.MoveNext())
                {
                    var next = it.Current;
                    if (state[next] == 1)
                    {
                        var cycleStart = path.IndexOf(next);
                        cycles.Add(string.Join("->", path.Skip(cycleStart).Append(next)));
                    }
                    else if (state[next] == 0)
                    {
                        state[next] = 1;
                        path.Add(next);
                        stack.Push((next, edges[next].GetEnumerator()));
                    }
                }
                else
                {
                    it.Dispose();
                    stack.Pop();
                    path.RemoveAt(path.Count - 1);
                    state[node] = 2;
                }
            }
        }

        return cycles;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        // Live self-verification: the graph over the actually-registered
        // capability set. External (non-capability) dependencies are excluded
        // from unresolved counting — they resolve outside this registry.
        var nodes = Registry.Select(c => c.Descriptor).ToList();
        var report = Build(nodes);
        var internalUnresolved = report.UnresolvedDependencies
            .Count(u => u.Split("->", 2).Last().Trim()
                .StartsWith("OMEGA", StringComparison.Ordinal));

        var operational = report.Nodes == nodes.Count && internalUnresolved == 0 && report.Cycles.Count == 0;
        var findings = new List<string>();
        if (internalUnresolved > 0)
        {
            findings.Add($"{internalUnresolved} unresolved OMEGA dependency edges");
        }
        findings.AddRange(report.Cycles.Select(c => $"dependency cycle: {c}"));

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["nodes"] = report.Nodes.ToString(),
                ["edges"] = report.Edges.ToString(),
                ["cycles"] = report.Cycles.Count.ToString(),
                ["isolated"] = report.IsolatedNodes.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(nodes.Select(n => n.CapabilityId).Concat(report.Cycles))));
    }
}
