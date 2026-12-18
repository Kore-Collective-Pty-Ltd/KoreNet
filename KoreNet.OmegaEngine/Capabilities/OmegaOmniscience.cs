using Microsoft.Extensions.DependencyInjection;
namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω13 OmegaOmniscience — observability and intelligence.
/// </summary>
/// <remarks>
/// Aggregates probe coverage across the capability set: how many capabilities
/// produced evidence, how many report findings, and what fraction of the
/// estate is observable at all. A capability that cannot be probed is counted
/// as a blind spot — coverage claims never round up over silence.
/// </remarks>
public sealed class OmegaOmniscienceService : IOmegaAggregateCapability
{
    private readonly IEnumerable<IOmegaCapabilityService>? _capabilities;
    private readonly IServiceProvider? _provider;

    /// <summary>DI constructor — resolves the registry lazily so aggregates do
    /// not form a circular dependency inside the enumerable.</summary>
    [ActivatorUtilitiesConstructor]
    public OmegaOmniscienceService(IServiceProvider provider) => _provider = provider;

    /// <summary>Direct constructor — tests and pre-built registries.</summary>
    public OmegaOmniscienceService(IEnumerable<IOmegaCapabilityService> capabilities) => _capabilities = capabilities;

    private IEnumerable<IOmegaCapabilityService> Registry =>
        _capabilities ?? _provider!.GetServices<IOmegaCapabilityService>();

    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-13", "OmegaOmniscience",
        "Observability and intelligence — probe coverage across the estate",
        ["capability-registry", "observability-pipeline"],
        new Dictionary<string, string> { ["observability.v1"] = "probe-coverage" });

    public sealed record CoverageReport(
        int Total, int Probed, int Operational, int WithFindings,
        decimal CoverageRatio, IReadOnlyList<string> BlindSpots);

    /// <summary>Measure observability coverage over a probe set.</summary>
    public CoverageReport Measure(
        IReadOnlyCollection<OmegaCapabilityDescriptor> registered,
        IReadOnlyList<OmegaCapabilityProbe?> probes)
    {
        var registeredIds = registered.Select(d => d.CapabilityId).ToHashSet(StringComparer.Ordinal);
        var registeredProbes = probes.Where(p => p is not null && registeredIds.Contains(p.CapabilityId))
            .GroupBy(p => p!.CapabilityId, StringComparer.Ordinal)
            .Select(g => g.First()!)
            .ToList();
        var byId = registeredProbes.ToDictionary(p => p.CapabilityId, StringComparer.Ordinal);
        var blindSpots = registered
            .Where(d => !byId.ContainsKey(d.CapabilityId))
            .Select(d => d.CapabilityId).Order(StringComparer.Ordinal).ToList();

        var operational = registeredProbes.Count(p => p.Operational);
        var withFindings = registeredProbes.Count(p => p.Findings.Count > 0);
        var probedRegistered = registered.Count(d => byId.ContainsKey(d.CapabilityId));
        var ratio = registered.Count == 0 ? 0m : (decimal)probedRegistered / registered.Count;

        return new CoverageReport(
            registered.Count, probedRegistered, operational, withFindings, ratio, blindSpots);
    }

    public async Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        // Aggregates other than self are excluded from the coverage set:
        // probing them from inside an aggregate risks infinite recursion, and
        // their own probes are what make them observable.
        var registered = Registry
            .Where(c => c is not IOmegaAggregateCapability || ReferenceEquals(c, this))
            .Select(c => c.Descriptor)
            .ToList();
        var probes = new List<OmegaCapabilityProbe?>();
        foreach (var cap in Registry.Where(c => c is not IOmegaAggregateCapability))
        {
            try
            {
                probes.Add(await cap.ProbeAsync(ct));
            }
            catch (OperationCanceledException)
            {
                throw;
            }
            catch (Exception)
            {
                // A throwing probe is a blind spot, not a crash of the aggregator.
                probes.Add(null);
            }
        }

        var report = Measure(registered, probes);
        var findings = report.BlindSpots
            .Select(b => $"blind spot: {b} produced no probe").Cast<string>().ToList();

        return new OmegaCapabilityProbe(
            Descriptor.CapabilityId, report.BlindSpots.Count <= 1, // self is expected blind this cycle
            new Dictionary<string, string>
            {
                ["coverage"] = report.CoverageRatio.ToString("0.###"),
                ["probed"] = report.Probed.ToString(),
                ["blindSpots"] = report.BlindSpots.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(probes.Select(p => p?.EvidenceDigest ?? "null")));
    }
}
