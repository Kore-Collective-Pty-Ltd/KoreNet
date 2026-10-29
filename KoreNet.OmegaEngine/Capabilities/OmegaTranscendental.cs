namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω01 OmegaTranscendental — architectural evolution and convergence.
/// </summary>
/// <remarks>
/// Evaluates whether a system's architecture generations actually converge:
/// each generation's capability set must be a superset of the previous
/// (evolution cannot silently drop capability) and the terminal generation
/// must cover every required capability. A regression is a finding, never
/// averaged away.
/// </remarks>
public sealed class OmegaTranscendentalService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-01", "OmegaTranscendental",
        "Architectural evolution and convergence — generational capability coverage",
        ["capability-registry"], new Dictionary<string, string>
        {
            ["evolution.v1"] = "generational-coverage",
        });

    public sealed record Generation(string Name, IReadOnlyList<string> Capabilities);
    public sealed record EvolutionReport(
        bool MonotonicSuperset,
        bool TerminalCoverage,
        IReadOnlyList<string> Regressions,
        IReadOnlyList<string> MissingAtTerminal);

    /// <summary>Verify generational evolution coverage.</summary>
    public EvolutionReport Evaluate(
        IReadOnlyList<Generation> generations,
        IReadOnlyList<string> requiredCapabilities)
    {
        var regressions = new List<string>();
        var seen = new HashSet<string>(StringComparer.Ordinal);

        for (var i = 0; i < generations.Count; i++)
        {
            var g = generations[i];
            var current = g.Capabilities.ToHashSet(StringComparer.Ordinal);
            foreach (var lost in seen.Where(c => !current.Contains(c)))
            {
                regressions.Add($"{g.Name}: dropped capability '{lost}'");
            }
            seen.UnionWith(current);
        }

        var terminal = generations.Count == 0
            ? new HashSet<string>(StringComparer.Ordinal)
            : generations[^1].Capabilities.ToHashSet(StringComparer.Ordinal);
        var missing = requiredCapabilities.Where(r => !terminal.Contains(r)).ToList();

        return new EvolutionReport(
            regressions.Count == 0, missing.Count == 0, regressions, missing);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var report = Evaluate(
        [
            new("g1", ["a", "b"]),
            new("g2", ["a", "c"]),           // dropped 'b' — regression
            new("g3", ["a", "c", "d"]),
        ], ["a", "b", "c", "d"]);

        var operational = !report.MonotonicSuperset
                          && !report.TerminalCoverage
                          && report.Regressions.Count == 1
                          && report.MissingAtTerminal.Count == 1;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["regressionsDetected"] = report.Regressions.Count.ToString(),
                ["terminalGaps"] = report.MissingAtTerminal.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(report.Regressions.Concat(report.MissingAtTerminal))));
    }
}
