using KoreNet.OmegaEngine.EndState;

namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// §4 OmegaCelestial (advanced) — jurisdictional capacity analysis: a
/// jurisdiction is over capacity when committed demand exceeds provisioned
/// capacity; surplus is reported, never blended across jurisdictions.
/// </summary>
public sealed class OmegaAdvancedCelestialService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A01", "OmegaCelestial",
        "§4 advanced: global infrastructure coordination and capacity analysis",
        ["jurisdiction-map", "capacity-ledger"], new Dictionary<string, string>
        {
            ["celestial.adv.v1"] = "capacity-report",
        });

    public sealed record Jurisdiction(string Id, decimal Capacity, decimal Committed);

    public IReadOnlyList<string> OverCapacity(IReadOnlyList<Jurisdiction> js) =>
        js.Where(j => j.Committed > j.Capacity)
            .Select(j => $"{j.Id}: over by {j.Committed - j.Capacity}").ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var over = OverCapacity([new("eu", 100, 120), new("us", 200, 150)]);
        var operational = over.Count == 1 && over[0].Contains("eu") && over[0].Contains("20");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["over"] = over.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: over-capacity jurisdiction missed" },
            OmegaProbeDigest.Of(over)));
    }
}

/// <summary>
/// §4 OmegaTranscendental (advanced) — cross-domain optimization: selects the
/// option maximizing the weighted objective under a hard constraint set —
/// constraint-violating options are excluded before scoring.
/// </summary>
public sealed class OmegaAdvancedTranscendentalService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A02", "OmegaTranscendental",
        "§4 advanced: symbolic reasoning and cross-domain optimization",
        ["objective-weights", "constraints"], new Dictionary<string, string>
        {
            ["transcendental.adv.v1"] = "optimal-selection",
        });

    public sealed record Option(string Id, double Score, bool SatisfiesConstraints);

    public string? Select(IReadOnlyList<Option> options) =>
        options.Where(o => o.SatisfiesConstraints)
            .OrderByDescending(o => o.Score).Select(o => o.Id).FirstOrDefault();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var choice = Select(
        [
            new("high-score-noncompliant", 100, false),
            new("compliant", 50, true),
        ]);
        var operational = choice == "compliant";
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["selected"] = choice ?? "none" },
            operational ? [] : new List<string> { "self-verification failed: chose a constraint-violating option" },
            OmegaProbeDigest.Of([choice ?? ""])));
    }
}

/// <summary>
/// §4 OmegaAbsolute — policy consistency and invariant enforcement: detects
/// contradictory rules in a policy set (same condition, opposing verdicts).
/// Bounded analysis — never authority.
/// </summary>
public sealed class OmegaAbsoluteService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A03", "OmegaAbsolute",
        "§4: comprehensive policy consistency and invariant enforcement",
        ["policy-set", "invariants"], new Dictionary<string, string>
        {
            ["absolute.v1"] = "contradiction-report",
        });

    public sealed record Rule(string Condition, bool Permits);

    public IReadOnlyList<string> Contradictions(IReadOnlyList<Rule> rules) =>
        rules.GroupBy(r => r.Condition, StringComparer.Ordinal)
            .Where(g => g.Select(r => r.Permits).Distinct().Count() > 1)
            .Select(g => g.Key).ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var contradictions = Contradictions(
        [
            new("settle>1M", true), new("settle>1M", false), new("settle<1M", true),
        ]);
        var operational = contradictions.SequenceEqual(new[] { "settle>1M" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["contradictions"] = contradictions.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: contradictory rules not detected" },
            OmegaProbeDigest.Of(contradictions)));
    }
}

/// <summary>
/// §4 OmegaOmniVision — unified permission-aware visibility: returns the view
/// a subject is entitled to — fields behind permissions the subject lacks
/// are masked, never leaked.
/// </summary>
public sealed class OmegaOmniVisionService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A04", "OmegaOmniVision",
        "§4: unified permission-aware visibility across the ecosystem",
        ["permission-model", "data-catalogue"], new Dictionary<string, string>
        {
            ["omnivision.v1"] = "filtered-view",
        });

    public IReadOnlyDictionary<string, string> View(
        IReadOnlyDictionary<string, string> fields,
        IReadOnlyDictionary<string, string> fieldPermissions,
        IReadOnlySet<string> granted) =>
        fields.ToDictionary(kv => kv.Key,
            kv => !fieldPermissions.TryGetValue(kv.Key, out var p) || granted.Contains(p)
                ? kv.Value : "***");

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var view = View(
            new Dictionary<string, string> { ["balance"] = "100", ["nostro"] = "xxx" },
            new Dictionary<string, string> { ["nostro"] = "treasury" },
            new HashSet<string>());
        var operational = view["balance"] == "100" && view["nostro"] == "***";
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["fields"] = view.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: permissioned field leaked" },
            OmegaProbeDigest.Of(view.Select(kv => $"{kv.Key}={kv.Value}"))));
    }
}

/// <summary>
/// §4 OmegaResonance (advanced) — cross-domain signal correlation: correlates
/// events across domains inside a time window; events outside the window are
/// not correlated.
/// </summary>
public sealed class OmegaAdvancedResonanceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A05", "OmegaResonance",
        "§4: cross-domain signal correlation and propagation integrity",
        ["event-streams", "correlation-window"], new Dictionary<string, string>
        {
            ["resonance.adv.v1"] = "correlation",
        });

    public sealed record DomainEvent(string Domain, string Key, long At);

    public IReadOnlyList<(string A, string B)> Correlate(
        IReadOnlyList<DomainEvent> events, long window)
    {
        var pairs = new List<(string, string)>();
        for (var i = 0; i < events.Count; i++)
            for (var j = i + 1; j < events.Count; j++)
                if (events[i].Domain != events[j].Domain
                    && events[i].Key == events[j].Key
                    && Math.Abs(events[i].At - events[j].At) <= window)
                    pairs.Add((events[i].Domain, events[j].Domain));
        return pairs;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var events = new List<DomainEvent>
        {
            new("ledger", "k1", 100), new("settlement", "k1", 120),
            new("ledger", "k1", 500), new("custody", "k2", 105),
        };
        var pairs = Correlate(events, 50);
        var operational = pairs.Count == 1
                          && pairs[0] == ("ledger", "settlement");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["pairs"] = pairs.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: correlation window logic wrong" },
            OmegaProbeDigest.Of(pairs.Select(p => $"{p.A}-{p.B}"))));
    }
}

/// <summary>
/// §4 OmegaHorizon — strategic forecasting: projects emerging risk from a
/// signal trend; a rising trend past the risk line is flagged before it
/// breaches.
/// </summary>
public sealed class OmegaHorizonService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A06", "OmegaHorizon",
        "§4: strategic forecasting, emerging risks and capacity planning",
        ["signal-history", "risk-line"], new Dictionary<string, string>
        {
            ["horizon.v1"] = "risk-forecast",
        });

    /// <summary>Linear extrapolation: steps until the series breaches the line.</summary>
    public int? StepsToBreach(IReadOnlyList<double> series, double riskLine)
    {
        if (series.Count < 2) return null;
        var slope = series[^1] - series[^2];
        if (slope <= 0) return null;
        var gap = riskLine - series[^1];
        return gap <= 0 ? 0 : (int)Math.Ceiling(gap / slope);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var breach = StepsToBreach([10, 20, 30], 50);
        var flat = StepsToBreach([30, 30, 30], 50);
        var operational = breach == 2 && flat is null;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["steps_to_breach"] = breach?.ToString() ?? "none" },
            operational ? [] : new List<string> { "self-verification failed: forecast math wrong" },
            OmegaProbeDigest.Of([$"breach:{breach}", $"flat:{flat}"])));
    }
}

/// <summary>
/// §4 OmegaSingularity (advanced) — unified intelligence coordination:
/// merges domain verdicts into one decision only when a quorum of domains
/// agree; disagreement produces an explainable conflict, never a forced
/// verdict.
/// </summary>
public sealed class OmegaAdvancedSingularityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A07", "OmegaSingularity",
        "§4: unified intelligence coordination — explainable, bounded autonomy",
        ["domain-verdicts", "quorum"], new Dictionary<string, string>
        {
            ["singularity.adv.v1"] = "unified-decision",
        });

    public (bool Unified, string? Decision) Merge(IReadOnlyList<string> verdicts, double quorum)
    {
        if (verdicts.Count == 0 || verdicts.Any(string.IsNullOrWhiteSpace)
            || !double.IsFinite(quorum) || quorum <= 0 || quorum > 1)
            return (false, null);
        var top = verdicts.GroupBy(v => v, StringComparer.Ordinal)
            .OrderByDescending(g => g.Count()).First();
        return top.Count() / (double)verdicts.Count >= quorum
            ? (true, top.Key) : (false, null);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var unified = Merge(["approve", "approve", "reject"], 2.0 / 3.0);
        var split = Merge(["approve", "reject"], 2.0 / 3.0);
        var operational = unified is { Unified: true, Decision: "approve" }
                          && split is { Unified: false, Decision: null };
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["decision"] = unified.Decision ?? "split" },
            operational ? [] : new List<string> { "self-verification failed: forced a split verdict" },
            OmegaProbeDigest.Of([$"{unified.Unified}:{unified.Decision}", $"{split.Unified}"])));
    }
}

/// <summary>
/// §4 OmegaSovereign — sovereign constraints: a cross-border operation is
/// permitted only when both jurisdictions' policies allow it and no sanction
/// rule on the corridor blocks it.
/// </summary>
public sealed class OmegaSovereignService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A08", "OmegaSovereign",
        "§4: institutional jurisdiction, delegated authority, sovereign constraints",
        ["jurisdiction-policy", "sanction-rules"], new Dictionary<string, string>
        {
            ["sovereign.v1"] = "corridor-verdict",
        });

    public bool Permitted(
        string corridor,
        IReadOnlySet<string> permittedCorridors,
        IReadOnlySet<string> sanctionedCorridors) =>
        permittedCorridors.Contains(corridor) && !sanctionedCorridors.Contains(corridor);

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var permitted = new HashSet<string> { "eu-us", "eu-uk" };
        var sanctioned = new HashSet<string> { "eu-xx" };
        var ok = Permitted("eu-us", permitted, sanctioned);
        var unlisted = !Permitted("ap-us", permitted, sanctioned);
        var blocked = !Permitted("eu-xx", permitted, sanctioned);
        var operational = ok && unlisted && blocked;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["corridors"] = permitted.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: corridor verdict wrong" },
            OmegaProbeDigest.Of(permitted.Concat(sanctioned.Select(s => $"sanctioned:{s}")))));
    }
}

/// <summary>
/// §4 OmegaRegenesis — controlled reinitialization: builds a rebuild order
/// that preserves financial history — ledger and audit state are restored
/// before anything that depends on them, and nothing financial is dropped.
/// </summary>
public sealed class OmegaRegenesisService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A09", "OmegaRegenesis",
        "§4: controlled reinitialization preserving financial history and authority",
        ["state-snapshots", "restore-order"], new Dictionary<string, string>
        {
            ["regenesis.v1"] = "rebuild-plan",
        });

    private static readonly IReadOnlyList<string> FinancialFirst =
        ["ledger", "audit-trail", "authority-registry"];

    public IReadOnlyList<string> RebuildOrder(IReadOnlyList<string> components) =>
        FinancialFirst.Where(components.Contains)
            .Concat(components.Where(c => !FinancialFirst.Contains(c)).Order(StringComparer.Ordinal))
            .ToList();

    public bool PreservesHistory(IReadOnlyList<string> rebuild, IReadOnlyList<string> financialState) =>
        financialState.All(rebuild.Contains);

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var order = RebuildOrder(["api", "ledger", "portal", "audit-trail", "authority-registry"]);
        var operational = order.Take(3).SequenceEqual(FinancialFirst)
                          && PreservesHistory(order, FinancialFirst);
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["order"] = string.Join(">", order) },
            operational ? [] : new List<string> { "self-verification failed: financial state not restored first" },
            OmegaProbeDigest.Of(order)));
    }
}

/// <summary>
/// §4 OmegaEternal (advanced) — continuity and institutional succession:
/// verifies recovery objectives are met — observed RPO/RTO within policy,
/// and a named successor for every critical authority.
/// </summary>
public sealed class OmegaAdvancedEternalService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A10", "OmegaEternal",
        "§4: long-term continuity, disaster recovery and institutional succession",
        ["dr-policy", "authority-registry"], new Dictionary<string, string>
        {
            ["eternal.adv.v1"] = "continuity-verdict",
        });

    public sealed record Objective(decimal RpoMax, decimal RtoMax);
    public sealed record Observed(decimal Rpo, decimal Rto);

    public IReadOnlyList<string> Findings(
        Objective objective, Observed observed,
        IReadOnlyDictionary<string, string?> successors)
    {
        var findings = new List<string>();
        if (observed.Rpo > objective.RpoMax) findings.Add($"rpo {observed.Rpo}>{objective.RpoMax}");
        if (observed.Rto > objective.RtoMax) findings.Add($"rto {observed.Rto}>{objective.RtoMax}");
        findings.AddRange(successors.Where(kv => string.IsNullOrWhiteSpace(kv.Value))
            .Select(kv => $"{kv.Key}: no successor"));
        return findings;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var findings = Findings(
            new(15, 60), new(20, 30),
            new Dictionary<string, string?> { ["treasury"] = "deputy-1", ["ledger"] = null });
        var operational = findings.Count == 2
                          && findings.Any(f => f.StartsWith("rpo ")) && findings.Any(f => f.StartsWith("ledger"));
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["findings"] = findings.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: continuity breach missed" },
            OmegaProbeDigest.Of(findings)));
    }
}

/// <summary>
/// §4 OmegaMetamorphosis — controlled modernization: a migration is complete
/// only when every legacy function is mapped to a replacement and lineage is
/// recorded; unmapped functions block the cutover.
/// </summary>
public sealed class OmegaMetamorphosisService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A11", "OmegaMetamorphosis",
        "§4: controlled modernization preserving function and lineage",
        ["legacy-inventory", "migration-map"], new Dictionary<string, string>
        {
            ["metamorphosis.v1"] = "cutover-verdict",
        });

    public (bool CanCutOver, IReadOnlyList<string> Unmapped) Cutover(
        IReadOnlyList<string> legacyFunctions,
        IReadOnlyDictionary<string, string> migrationMap)
    {
        var unmapped = legacyFunctions.Where(f =>
            !migrationMap.TryGetValue(f, out var replacement)
            || string.IsNullOrWhiteSpace(replacement)).ToList();
        return (unmapped.Count == 0, unmapped);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var ready = Cutover(["f1", "f2"], new Dictionary<string, string> { ["f1"] = "g1", ["f2"] = "g2" });
        var blocked = Cutover(["f1", "f3"], new Dictionary<string, string> { ["f1"] = "g1" });
        var operational = ready.CanCutOver && !blocked.CanCutOver
                          && blocked.Unmapped.SequenceEqual(new[] { "f3" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["unmapped"] = blocked.Unmapped.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: cutover passed with unmapped functions" },
            OmegaProbeDigest.Of(blocked.Unmapped)));
    }
}

/// <summary>
/// §4 OmegaCoherence — cross-domain consistency: every domain binding the
/// same data contract must bind the same version; mismatches are findings.
/// </summary>
public sealed class OmegaCoherenceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A12", "OmegaCoherence",
        "§4: cross-domain configuration, data-contract and workflow consistency",
        ["domain-bindings", "contract-registry"], new Dictionary<string, string>
        {
            ["coherence.v1"] = "consistency-report",
        });

    public IReadOnlyList<string> Inconsistent(
        IReadOnlyDictionary<string, IReadOnlyDictionary<string, string>> domainContracts)
    {
        var versions = new Dictionary<string, Dictionary<string, List<string>>>(StringComparer.Ordinal);
        foreach (var (domain, contracts) in domainContracts)
            foreach (var (contract, version) in contracts)
            {
                if (!versions.TryGetValue(contract, out var byVersion))
                    versions[contract] = byVersion = new(StringComparer.Ordinal);
                (byVersion.TryGetValue(version, out var ds) ? ds : byVersion[version] = []).Add(domain);
            }
        return versions.Where(kv => kv.Value.Count > 1)
            .Select(kv => $"{kv.Key}: {string.Join(",", kv.Value.Select(v => $"{v.Key}@{string.Join("+", v.Value)}"))}")
            .ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var report = Inconsistent(new Dictionary<string, IReadOnlyDictionary<string, string>>
        {
            ["crm"] = new Dictionary<string, string> { ["party.v1"] = "1.0" },
            ["billing"] = new Dictionary<string, string> { ["party.v1"] = "2.0" },
            ["ops"] = new Dictionary<string, string> { ["party.v1"] = "1.0", ["job.v1"] = "1.0" },
        });
        var operational = report.Count == 1 && report[0].Contains("party.v1");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["inconsistent"] = report.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: version divergence missed" },
            OmegaProbeDigest.Of(report)));
    }
}

/// <summary>
/// §4 OmegaVanguard — proactive risk discovery: scans a posture corpus for
/// registered threat patterns and reports each match with its domain.
/// </summary>
public sealed class OmegaVanguardService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A13", "OmegaVanguard",
        "§4: proactive security, resilience and operational risk discovery",
        ["Sentinel.Module", "threat-patterns"], new Dictionary<string, string>
        {
            ["vanguard.v1"] = "risk-findings",
        });

    public sealed record Signal(string Domain, string Pattern);

    public IReadOnlyList<string> Scan(
        IReadOnlyList<Signal> observed, IReadOnlySet<string> threatPatterns) =>
        observed.Where(s => threatPatterns.Contains(s.Pattern))
            .Select(s => $"{s.Domain}:{s.Pattern}").ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var findings = Scan(
            [new("edge", "unpatched-tls"), new("vault", "drift"), new("edge", "ok")],
            new HashSet<string> { "unpatched-tls", "drift" });
        var operational = findings.Count == 2
                          && findings.Contains("edge:unpatched-tls") && findings.Contains("vault:drift");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["findings"] = findings.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: threat match missed" },
            OmegaProbeDigest.Of(findings)));
    }
}

/// <summary>
/// §4 OmegaQuorum — governance and approval assurance: verifies signers are
/// distinct, eligible, and the delegation path to each signer is unbroken.
/// </summary>
public sealed class OmegaQuorumService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A14", "OmegaQuorum",
        "§4: governance and approval assurance — signers, quorum, delegation",
        ["KoreApprovals.Module", "delegation-chains"], new Dictionary<string, string>
        {
            ["quorum.v1"] = "assurance-verdict",
        });

    public IReadOnlyList<string> InvalidSigners(
        IReadOnlyList<string> signers,
        IReadOnlySet<string> eligible,
        IReadOnlyDictionary<string, string> delegationChain)
    {
        var invalid = new List<string>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var s in signers)
        {
            if (!seen.Add(s))
            {
                invalid.Add(s);
                continue;
            }
            if (eligible.Contains(s)) continue;
            var source = s;
            var ok = false;
            var hops = 0;
            while (delegationChain.TryGetValue(source, out var next) && hops++ < 8)
            {
                source = next;
                if (eligible.Contains(source)) { ok = true; break; }
            }
            if (!ok) invalid.Add(s);
        }
        return invalid.Distinct(StringComparer.Ordinal).ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var eligible = new HashSet<string> { "root-a" };
        var chain = new Dictionary<string, string> { ["mid-b"] = "root-a", ["leaf-c"] = "mid-b" };
        var invalid = InvalidSigners(["leaf-c", "mallory"], eligible, chain);
        var operational = invalid.SequenceEqual(new[] { "mallory" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["invalid"] = invalid.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: bad signer passed delegation check" },
            OmegaProbeDigest.Of(invalid)));
    }
}

/// <summary>
/// §3 OmegaOmega — master end-state evaluation and convergence management.
/// Runs the real OmegaOmegaEvaluator over a probe corpus and verifies the
/// classification semantics: evidence climbs the ladder, absence stays
/// Discovered, rejected evidence earns no credit.
/// </summary>
public sealed class OmegaOmegaCapabilityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A15", "OmegaOmega",
        "§3: master end-state evaluation, lifecycle closure and convergence management",
        ["KoreNet.OmegaEngine/EndState/OmegaOmegaEvaluator.cs"], new Dictionary<string, string>
        {
            ["omegaomega.v1"] = "evaluation-report",
        });

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var evaluator = new OmegaOmegaEvaluator();
        var entry = new OmegaCatalogueEntry("PROBE", "Probe", OmegaTier.Omega20, "self-check", "PROBE", [], []);
        var noEvidence = evaluator.Evaluate(entry, null);
        var rejected = evaluator.Evaluate(entry, new OmegaEndStateEvidence(
            "PROBE", true, OmegaImplementationStatus.Complete,
            new OmegaAcceptance(true, true, true, true, true, true,
                true, true, true, true, true, true), [], [], [])
        { Verification = OmegaEvidenceVerification.Rejected, VerificationReason = "probe" });
        var operational = noEvidence.State == OmegaEndState.Discovered
                          && rejected.State == OmegaEndState.RemediationRequired
                          && rejected.UnmetCriteria.Any(u => u.StartsWith("evidence_rejected"));
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["no_evidence_state"] = noEvidence.State.ToString(),
                ["rejected_state"] = rejected.State.ToString(),
            },
            operational ? [] : new List<string> { "self-verification failed: evaluator classification semantics broken" },
            OmegaProbeDigest.Of([noEvidence.State.ToString(), rejected.State.ToString()])));
    }
}

/// <summary>
/// §2 OmegaInfinity — continuous capability lifecycle: validates the
/// lifecycle cycle — a capability may advance only through the declared
/// stages in order; skipped stages are refused.
/// </summary>
public sealed class OmegaInfinityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A16", "OmegaInfinity",
        "§2: continuous capability lifecycle and controlled evolution framework",
        ["lifecycle-stages", "capability-registry"], new Dictionary<string, string>
        {
            ["infinity.v1"] = "lifecycle-transition",
        });

    private static readonly string[] Stages =
        ["discovered", "implemented", "integrated", "deployed", "operational", "verified", "certified"];

    public bool CanAdvance(string from, string to)
    {
        var fi = Stages.IndexOf(from);
        var ti = Stages.IndexOf(to);
        return fi >= 0 && ti == fi + 1;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var stepOk = CanAdvance("integrated", "deployed");
        var skipRefused = !CanAdvance("implemented", "certified") && !CanAdvance("bogus", "deployed");
        var operational = stepOk && skipRefused;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["stages"] = Stages.Length.ToString() },
            operational ? [] : new List<string> { "self-verification failed: lifecycle allowed a skipped stage" },
            OmegaProbeDigest.Of(Stages)));
    }
}
