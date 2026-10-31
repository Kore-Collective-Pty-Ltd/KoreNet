namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω01 OmegaTranscendental — universal convergence and architectural evolution.
/// </summary>
/// <remarks>
/// Compares the observed component estate against a desired-state manifest and
/// classifies divergence: drifted versions, duplicate implementations claiming
/// the same capability, interfaces referenced but never provided, and
/// components with no desired-state entry. §3.4 recursive assurance is
/// enforced separately: an assurance chain is valid only when every conclusion
/// is supported by lower-level evidence and never by itself — circular
/// reasoning is rejected, not flagged.
/// </remarks>
public sealed class OmegaTranscendentalService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-01", "OmegaTranscendental",
        "Universal convergence and architectural evolution",
        ["desired-state-manifest", "capability-registry"], new Dictionary<string, string>
        {
            ["architecture.v1"] = "component-register",
            ["assurance.v1"] = "assurance-chain",
        });

    public sealed record ComponentRecord(
        string ComponentId,
        string Capability,
        string ProvidesInterface,
        string Version);

    public sealed record ConvergenceGap(string Kind, string Detail);

    public sealed record ArchitectureAssessment(
        IReadOnlyList<ConvergenceGap> Gaps,
        bool Converged);

    public sealed record Generation(string Name, IReadOnlyList<string> Capabilities);

    public sealed record EvolutionReport(
        bool MonotonicSuperset,
        bool TerminalCoverage,
        IReadOnlyList<string> Regressions,
        IReadOnlyList<string> MissingAtTerminal);

    /// <summary>
    /// §3.3 generational evolution: each generation's capability set must be a
    /// superset of the capabilities seen so far (evolution cannot silently
    /// drop capability) and the terminal generation must cover every required
    /// capability. A regression is a finding, never averaged away.
    /// </summary>
    public EvolutionReport Evaluate(
        IReadOnlyList<Generation> generations,
        IReadOnlyList<string> requiredCapabilities)
    {
        var regressions = new List<string>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var lost = new HashSet<string>(StringComparer.Ordinal);

        foreach (var g in generations)
        {
            var current = g.Capabilities.ToHashSet(StringComparer.Ordinal);
            foreach (var dropped in seen.Where(c => !current.Contains(c) && lost.Add(c)))
                regressions.Add($"{g.Name}: dropped capability '{dropped}'");
            seen.UnionWith(current);
        }

        var terminal = generations.Count == 0
            ? new HashSet<string>(StringComparer.Ordinal)
            : generations[^1].Capabilities.ToHashSet(StringComparer.Ordinal);
        var missing = requiredCapabilities.Where(r => !terminal.Contains(r)).ToList();

        return new EvolutionReport(
            regressions.Count == 0, missing.Count == 0, regressions, missing);
    }

    /// <summary>
    /// §3.1 convergence analysis. desired maps componentId -> desired version;
    /// components is the observed estate.
    /// </summary>
    public ArchitectureAssessment Assess(
        IReadOnlyDictionary<string, string> desired,
        IReadOnlyList<ComponentRecord> components)
    {
        var gaps = new List<ConvergenceGap>();

        foreach (var c in components)
        {
            if (!desired.TryGetValue(c.ComponentId, out var desiredVersion))
                gaps.Add(new("MISSING_DESIRED", $"{c.ComponentId} has no desired-state entry"));
            else if (!string.Equals(c.Version, desiredVersion, StringComparison.Ordinal))
                gaps.Add(new("DRIFTED", $"{c.ComponentId} desired {desiredVersion} observed {c.Version}"));
        }

        foreach (var unowned in desired.Keys.Where(k => components.All(c => c.ComponentId != k)))
            gaps.Add(new("MISSING_ACTUAL", $"{unowned} required by desired state, not observed"));

        foreach (var dup in components
                     .GroupBy(c => c.Capability, StringComparer.OrdinalIgnoreCase)
                     .Where(grp => grp.Select(x => x.ComponentId).Distinct(StringComparer.Ordinal).Count() > 1))
            gaps.Add(new("DUPLICATE",
                $"capability '{dup.Key}' claimed by {string.Join(",", dup.Select(x => x.ComponentId).Order(StringComparer.Ordinal))}"));

        return new ArchitectureAssessment(gaps, gaps.Count == 0);
    }

    /// <summary>
    /// Interface completeness: every interface a component requires must be
    /// provided by some component in the estate.
    /// </summary>
    public IReadOnlyList<string> MissingInterfaces(
        IReadOnlyList<ComponentRecord> components,
        IReadOnlyDictionary<string, string> requiredInterfaces /* componentId -> required interface */)
    {
        var provided = components.Select(c => c.ProvidesInterface).ToHashSet(StringComparer.Ordinal);
        return requiredInterfaces
            .Where(kv => !provided.Contains(kv.Value))
            .Select(kv => $"{kv.Key} requires {kv.Value} — no provider")
            .ToList();
    }

    /// <summary>
    /// §3.4 recursive assurance: every conclusion must be supported by distinct
    /// lower-level evidence. Self-support and support cycles are rejected.
    /// </summary>
    public IReadOnlyList<string> VerifyAssuranceChain(
        IReadOnlyDictionary<string, IReadOnlyList<string>> support /* conclusion -> supporting items */)
    {
        var violations = new List<string>();
        foreach (var (conclusion, evidence) in support)
        {
            if (evidence.Contains(conclusion, StringComparer.Ordinal))
            {
                violations.Add($"{conclusion} cites itself as evidence");
                continue; // one root defect, one violation — don't double-report
            }

            // detect two-hop+ cycles: conclusion's evidence must not transitively
            // depend back on the conclusion
            var seen = new HashSet<string>(StringComparer.Ordinal);
            var frontier = new Queue<string>(evidence);
            while (frontier.Count > 0)
            {
                var item = frontier.Dequeue();
                if (item == conclusion)
                {
                    violations.Add($"{conclusion} is transitively supported by itself");
                    break;
                }
                if (!seen.Add(item)) continue;
                if (support.TryGetValue(item, out var next))
                    foreach (var n in next) frontier.Enqueue(n);
            }
        }
        return violations;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var assessment = Assess(
            new Dictionary<string, string> { ["c1"] = "v2", ["c2"] = "v1", ["c3"] = "v1" },
            [
                new("c1", "ledger", "iface:ledger", "v1"),   // drifted
                new("c2", "ledger", "iface:ledger2", "v1"),  // duplicate capability
                new("c4", "mesh", "iface:mesh", "v1"),       // missing desired
            ]);
        var missingIface = MissingInterfaces(
            [new("c1", "ledger", "iface:ledger", "v1")],
            new Dictionary<string, string> { ["c1"] = "iface:absent" });
        var violations = VerifyAssuranceChain(new Dictionary<string, IReadOnlyList<string>>
        {
            ["sound"] = ["ev-1"],
            ["circular"] = ["circular"],   // self-support
        });
        var evolution = Evaluate(
        [
            new Generation("g1", ["a", "b"]),
            new Generation("g2", ["a", "c"]),           // dropped 'b' — regression
            new Generation("g3", ["a", "c", "d"]),
        ], ["a", "b", "c", "d"]);

        var operational = assessment.Gaps.Count(g => g.Kind == "DRIFTED") == 1
                          && assessment.Gaps.Count(g => g.Kind == "DUPLICATE") == 1
                          && assessment.Gaps.Count(g => g.Kind == "MISSING_ACTUAL") == 1
                          && assessment.Gaps.Count(g => g.Kind == "MISSING_DESIRED") == 1
                          && !assessment.Converged
                          && missingIface.Count == 1
                          && violations.Count(v => v.Contains("circular")) == 1
                          && !evolution.MonotonicSuperset
                          && !evolution.TerminalCoverage
                          && evolution.Regressions.Count == 1
                          && evolution.MissingAtTerminal.Count == 1;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: {assessment.Gaps.Count} gaps, {violations.Count} assurance violations" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["gaps"] = assessment.Gaps.Count.ToString(),
                ["assurance_violations"] = violations.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(assessment.Gaps.Select(g => $"{g.Kind}:{g.Detail}")
                .Concat(violations))));
    }
}
