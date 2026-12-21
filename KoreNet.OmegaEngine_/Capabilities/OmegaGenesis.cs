namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω08 OmegaGenesis — initialization and activation.
/// </summary>
/// <remarks>
/// Assesses genesis preconditions and produces the ordered activation
/// sequence. Activation is planned only when every precondition is satisfied
/// and no blocker is open — a partial precondition set yields a readiness
/// report, never a partial activation. The activation itself always requires
/// an authority approval reference; readiness is necessary, never sufficient.
/// </remarks>
public sealed class OmegaGenesisService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-08", "OmegaGenesis",
        "Initialization and activation — genesis readiness and ordered activation",
        ["genesis-block-07", "pre-genesis-readiness"], new Dictionary<string, string>
        {
            ["genesis.v1"] = "readiness-assessment",
        });

    public sealed record Precondition(string Name, bool Satisfied, string? Detail);

    public sealed record ActivationComponent(string ComponentId, IReadOnlyList<string> DependsOn);

    public sealed record ReadinessReport(
        bool Ready,
        IReadOnlyList<string> UnsatisfiedPreconditions,
        IReadOnlyList<string> OpenBlockers,
        IReadOnlyList<string> ActivationOrder);

    public ReadinessReport Assess(
        IReadOnlyList<Precondition> preconditions,
        IReadOnlyList<string> openBlockers,
        IReadOnlyList<ActivationComponent> components)
    {
        var unsatisfied = preconditions.Where(p => !p.Satisfied).Select(p => p.Name).ToList();

        // Activation order: topological over component dependencies.
        var byId = components.ToDictionary(c => c.ComponentId, StringComparer.Ordinal);
        var order = new List<string>();
        var done = new HashSet<string>(StringComparer.Ordinal);
        var remaining = byId.Keys.ToHashSet(StringComparer.Ordinal);
        var cyclic = false;
        while (remaining.Count > 0 && !cyclic)
        {
            var ready = remaining.Where(id => byId[id].DependsOn.All(d => done.Contains(d))).ToList();
            if (ready.Count == 0) cyclic = true;
            else foreach (var id in ready.Order(StringComparer.Ordinal)) { order.Add(id); remaining.Remove(id); done.Add(id); }
        }

        var ready_ = unsatisfied.Count == 0 && openBlockers.Count == 0 && !cyclic;
        return new ReadinessReport(
            ready_ && components.Count > 0,
            unsatisfied,
            openBlockers,
            cyclic ? [] : order);
    }

    /// <summary>
    /// An activation request is valid only against a Ready report AND an
    /// authority approval reference — the capability itself never decides to
    /// activate.
    /// </summary>
    public bool MayActivate(ReadinessReport report, string? approvalRef) =>
        report.Ready && !string.IsNullOrWhiteSpace(approvalRef);

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var readyReport = Assess(
            [new("ledger-schema", true, null), new("seed-register", true, null), new("identity-root", true, null)],
            [],
            [
                new("schema", []), new("seed", ["schema"]), new("verify", ["seed", "schema"]),
            ]);
        var blockedReport = Assess(
            [new("ledger-schema", true, null), new("seed-register", false, "register empty")],
            ["external-anchor-unavailable"],
            [new("schema", [])]);
        var cyclicReport = Assess(
            [new("p", true, null)], [],
            [new("a", ["b"]), new("b", ["a"])]);

        var operational = readyReport.Ready
                          && readyReport.ActivationOrder.SequenceEqual(["schema", "seed", "verify"])
                          && !blockedReport.Ready
                          && blockedReport.UnsatisfiedPreconditions.Contains("seed-register")
                          && cyclicReport.ActivationOrder.Count == 0 && !cyclicReport.Ready
                          && MayActivate(readyReport, "APPR-1")
                          && !MayActivate(readyReport, null)
                          && !MayActivate(blockedReport, "APPR-1");

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed: readiness semantics incorrect" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["ready"] = readyReport.Ready.ToString(),
                ["blocked"] = (!blockedReport.Ready).ToString(),
            },
            findings,
            OmegaProbeDigest.Of(readyReport.ActivationOrder
                .Concat(blockedReport.UnsatisfiedPreconditions)
                .Concat(blockedReport.OpenBlockers))));
    }
}
