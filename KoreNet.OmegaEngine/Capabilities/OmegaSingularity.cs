using Microsoft.Extensions.DependencyInjection;
namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω11 OmegaSingularity — unified operational state.
/// </summary>
/// <remarks>
/// Projects every registered capability's probe into a single operational
/// state: OPERATIONAL only when all probe cleanly, DEGRADED on findings,
/// FAILED when any capability is non-operational. The projection is worst-case
/// — the matrix cannot present a unified green over a failed component.
/// </remarks>
public sealed class OmegaSingularityService : IOmegaAggregateCapability
{
    private readonly IEnumerable<IOmegaCapabilityService>? _capabilities;
    private readonly IServiceProvider? _provider;

    /// <summary>DI constructor — resolves the registry lazily so aggregates do
    /// not form a circular dependency inside the enumerable.</summary>
    [ActivatorUtilitiesConstructor]
    public OmegaSingularityService(IServiceProvider provider) => _provider = provider;

    /// <summary>Direct constructor — tests and pre-built registries.</summary>
    public OmegaSingularityService(IEnumerable<IOmegaCapabilityService> capabilities) => _capabilities = capabilities;

    private IEnumerable<IOmegaCapabilityService> Registry =>
        _capabilities ?? _provider!.GetServices<IOmegaCapabilityService>();

    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-11", "OmegaSingularity",
        "Unified operational state — worst-case projection across all capabilities",
        ["capability-registry"], new Dictionary<string, string>
        {
            ["state.v1"] = "unified-projection",
        });

    public enum UnifiedState { Operational, Degraded, Failed }

    public sealed record UnifiedReport(
        UnifiedState State,
        int Operational,
        int Degraded,
        int Failed,
        IReadOnlyList<string> FailedCapabilities);

    /// <summary>Project a set of probe results into the unified state.</summary>
    public UnifiedReport Project(IReadOnlyList<OmegaCapabilityProbe> probes)
    {
        var failed = probes.Where(p => !p.Operational)
            .Select(p => p.CapabilityId).Order(StringComparer.Ordinal).ToList();
        var degraded = probes.Count(p => p.Operational && p.Findings.Count > 0);
        var clean = probes.Count(p => p.Operational && p.Findings.Count == 0);

        var state = probes.Count == 0 || failed.Count > 0
            ? UnifiedState.Failed
            : degraded > 0 ? UnifiedState.Degraded : UnifiedState.Operational;

        return new UnifiedReport(state, clean, degraded, failed.Count, failed);
    }

    public async Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        // The live projection over every registered capability — including this
        // one, whose own probe contribution arrives next cycle.
        var probes = new List<OmegaCapabilityProbe>();
        foreach (var cap in Registry.Where(c => c is not IOmegaAggregateCapability))
        {
            probes.Add(await cap.ProbeAsync(ct));
        }

        var report = Project(probes);
        var findings = report.FailedCapabilities
            .Select(f => $"capability non-operational: {f}").Cast<string>().ToList();

        return new OmegaCapabilityProbe(
            Descriptor.CapabilityId, report.State != UnifiedState.Failed,
            new Dictionary<string, string>
            {
                ["state"] = report.State.ToString().ToUpperInvariant(),
                ["probed"] = probes.Count.ToString(),
                ["failed"] = report.Failed.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(probes.Select(p => p.EvidenceDigest)));
    }
}
