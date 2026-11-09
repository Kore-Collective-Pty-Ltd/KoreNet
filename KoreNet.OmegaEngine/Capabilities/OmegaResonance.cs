using Microsoft.Extensions.DependencyInjection;
namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω12 OmegaResonance — harmonic consistency.
/// </summary>
/// <remarks>
/// Every capability declaring the same contract must declare the same contract
/// version — a shared contract id bound to two different versions is a
/// dissonance finding, since callers of the two consumers would disagree about
/// the same interface.
/// </remarks>
public sealed class OmegaResonanceService : IOmegaAggregateCapability
{
    private readonly IEnumerable<IOmegaCapabilityService>? _capabilities;
    private readonly IServiceProvider? _provider;

    /// <summary>DI constructor — resolves the registry lazily so aggregates do
    /// not form a circular dependency inside the enumerable.</summary>
    [ActivatorUtilitiesConstructor]
    public OmegaResonanceService(IServiceProvider provider) => _provider = provider;

    /// <summary>Direct constructor — tests and pre-built registries.</summary>
    public OmegaResonanceService(IEnumerable<IOmegaCapabilityService> capabilities) => _capabilities = capabilities;

    private IEnumerable<IOmegaCapabilityService> Registry =>
        _capabilities ?? _provider!.GetServices<IOmegaCapabilityService>();

    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-12", "OmegaResonance",
        "Harmonic consistency — shared contracts bound to one version",
        ["contract-registry"], new Dictionary<string, string>
        {
            ["contracts.v1"] = "contract-version",
        });

    public sealed record ResonanceReport(
        int ContractsChecked,
        IReadOnlyList<string> Dissonances);

    /// <summary>Check contract-version consistency across descriptors.</summary>
    public ResonanceReport Check(IReadOnlyList<OmegaCapabilityDescriptor> nodes)
    {
        var bindings = new Dictionary<string, Dictionary<string, List<string>>>(StringComparer.Ordinal);
        foreach (var node in nodes)
        {
            foreach (var (contractId, version) in node.Contracts)
            {
                if (!bindings.TryGetValue(contractId, out var versions))
                {
                    bindings[contractId] = versions = new(StringComparer.Ordinal);
                }
                if (!versions.TryGetValue(version, out var claimants))
                {
                    versions[version] = claimants = [];
                }
                claimants.Add(node.CapabilityId);
            }
        }

        var dissonances = new List<string>();
        foreach (var (contractId, versions) in bindings.OrderBy(kv => kv.Key, StringComparer.Ordinal))
        {
            if (versions.Count > 1)
            {
                dissonances.Add(
                    $"{contractId}: {versions.Count} versions bound — " +
                    string.Join(", ", versions.Select(v => $"{v.Key} ({string.Join("|", v.Value)})")));
            }
        }

        return new ResonanceReport(bindings.Count, dissonances);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        // Verify over the live registry plus a planted dissonant descriptor —
        // the checker must flag the planted one and no others.
        var nodes = Registry.Select(c => c.Descriptor)
            .Append(new OmegaCapabilityDescriptor(
                "PROBE-DISSONANT", "probe", "probe", [],
                new Dictionary<string, string> { ["contracts.v1"] = "other-version" }))
            .ToList();

        var report = Check(nodes);
        var planted = report.Dissonances.Count(d => d.Contains("PROBE-DISSONANT"));
        var unexpected = report.Dissonances.Count - planted;

        var operational = planted == 1 && unexpected == 0;
        var findings = report.Dissonances
            .Where(d => !d.Contains("PROBE-DISSONANT")).Cast<string>().ToList();
        if (!operational && findings.Count == 0)
        {
            findings.Add("self-verification failed: planted dissonance not isolated");
        }

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["contractsChecked"] = report.ContractsChecked.ToString(),
                ["dissonances"] = report.Dissonances.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(report.Dissonances)));
    }
}
