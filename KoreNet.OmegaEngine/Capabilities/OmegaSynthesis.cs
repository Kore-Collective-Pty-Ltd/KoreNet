namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω17 OmegaSynthesis — knowledge and intelligence.
/// </summary>
/// <remarks>
/// Builds a searchable token index over capability metadata: names, scopes and
/// dependency declarations tokenise into an inverted index so a query resolves
/// to the capabilities that actually claim the term — synthesis over what is
/// registered, never over what is imagined.
/// </remarks>
public sealed class OmegaSynthesisService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-17", "OmegaSynthesis",
        "Knowledge and intelligence — inverted index over capability metadata",
        ["capability-registry"], new Dictionary<string, string>
        {
            ["knowledge.v1"] = "inverted-index",
        });

    /// <summary>Build the index: token -> capability ids.</summary>
    public IReadOnlyDictionary<string, IReadOnlyList<string>> Index(
        IReadOnlyList<OmegaCapabilityDescriptor> nodes)
    {
        var index = new SortedDictionary<string, SortedSet<string>>(StringComparer.OrdinalIgnoreCase);
        foreach (var node in nodes)
        {
            foreach (var token in Tokenise(node))
            {
                if (!index.TryGetValue(token, out var set))
                {
                    index[token] = set = new(StringComparer.Ordinal);
                }
                set.Add(node.CapabilityId);
            }
        }
        return index.ToDictionary(kv => kv.Key,
            kv => (IReadOnlyList<string>)kv.Value.ToList(), StringComparer.OrdinalIgnoreCase);
    }

    /// <summary>Resolve a query to ranked capability ids (most matched terms first).</summary>
    public IReadOnlyList<string> Query(
        IReadOnlyDictionary<string, IReadOnlyList<string>> index, string query)
    {
        var terms = query.Split([' ', '-', '_'], StringSplitOptions.RemoveEmptyEntries);
        var hits = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var term in terms)
        {
            foreach (var (token, ids) in index)
            {
                if (token.Contains(term, StringComparison.OrdinalIgnoreCase))
                {
                    foreach (var id in ids)
                    {
                        hits[id] = hits.TryGetValue(id, out var n) ? n + 1 : 1;
                    }
                }
            }
        }
        return hits.OrderByDescending(kv => kv.Value)
            .ThenBy(kv => kv.Key, StringComparer.Ordinal)
            .Select(kv => kv.Key).ToList();
    }

    private static IEnumerable<string> Tokenise(OmegaCapabilityDescriptor node)
    {
        var text = string.Join(' ', new[] { node.CapabilityId, node.Name, node.CertificationScope }
            .Concat(node.Dependencies).Concat(node.Contracts.Keys));
        return text.Split([' ', '-', '_', '.', '/', ':'], StringSplitOptions.RemoveEmptyEntries)
            .Where(t => t.Length > 2);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var corpus = new List<OmegaCapabilityDescriptor>
        {
            new("OMEGA-10", "OmegaNexus", "Connectivity and interoperability", ["graph-store"], new Dictionary<string, string>()),
            new("OMEGA-14", "OmegaSymmetry", "Financial accounting integrity", ["ledger"], new Dictionary<string, string>()),
            Descriptor,
        };
        var index = Index(corpus);
        var hits = Query(index, "financial ledger");
        var connectivity = Query(index, "connectivity");

        var operational = hits.Count >= 1 && hits[0] == "OMEGA-14"
                          && connectivity.Count == 1 && connectivity[0] == "OMEGA-10";

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: hits=[{string.Join(",", hits)}]" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["indexTerms"] = index.Count.ToString(),
                ["topHit"] = hits.FirstOrDefault() ?? "none",
            },
            findings,
            OmegaProbeDigest.Of(index.Select(kv => $"{kv.Key}={string.Join(',', kv.Value)}"))));
    }
}
