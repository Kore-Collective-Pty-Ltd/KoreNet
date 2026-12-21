namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω41 OmegaDigitalTwin — ecosystem modelling: simulates failure impact by
/// propagating outage along the dependency graph — blast radius is computed,
/// never guessed.
/// </summary>
public sealed class OmegaDigitalTwinService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-41", "OmegaDigitalTwin",
        "Ecosystem topology, simulation and operational modelling",
        ["topology", "dependency-graph"], new Dictionary<string, string>
        {
            ["twin.v1"] = "blast-radius",
        });

    public IReadOnlySet<string> BlastRadius(
        string failed, IReadOnlyDictionary<string, IReadOnlyList<string>> dependents)
    {
        var impacted = new HashSet<string>(StringComparer.Ordinal);
        var frontier = new Queue<string>([failed]);
        while (frontier.Count > 0)
        {
            var node = frontier.Dequeue();
            if (!impacted.Add(node)) continue;
            if (dependents.TryGetValue(node, out var next))
                foreach (var n in next) frontier.Enqueue(n);
        }
        impacted.Remove(failed);
        return impacted;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var dependents = new Dictionary<string, IReadOnlyList<string>>
        {
            ["db"] = ["ledger", "api"],
            ["ledger"] = ["settlement"],
        };
        var radius = BlastRadius("db", dependents);
        var operational = radius.SetEquals(new[] { "ledger", "api", "settlement" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["impacted"] = radius.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: blast radius miscomputed" },
            OmegaProbeDigest.Of(radius)));
    }
}

/// <summary>
/// Ω42 OmegaCausality — explainable root-cause analysis: walks the dependency
/// chain backwards from a failing component to the deepest unhealthy
/// dependency — the cause, not the symptom.
/// </summary>
public sealed class OmegaCausalityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-42", "OmegaCausality",
        "Explainable root-cause and dependency analysis",
        ["dependency-graph", "health-state"], new Dictionary<string, string>
        {
            ["causality.v1"] = "root-cause",
        });

    public string? RootCause(
        string failing,
        IReadOnlyDictionary<string, IReadOnlyList<string>> dependsOn,
        IReadOnlySet<string> unhealthy)
    {
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var frontier = new Queue<string>(dependsOn.GetValueOrDefault(failing, []));
        string? deepest = null;
        while (frontier.Count > 0)
        {
            var node = frontier.Dequeue();
            if (!seen.Add(node)) continue;
            if (unhealthy.Contains(node)) deepest = node;
            if (dependsOn.TryGetValue(node, out var next))
                foreach (var n in next) frontier.Enqueue(n);
        }
        return deepest;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var deps = new Dictionary<string, IReadOnlyList<string>>
        {
            ["api"] = ["ledger"],
            ["ledger"] = ["db"],
        };
        var unhealthy = new HashSet<string> { "ledger", "db" };
        var root = RootCause("api", deps, unhealthy);
        var operational = root == "db";
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["root"] = root ?? "none" },
            operational ? [] : new List<string> { "self-verification failed: stopped at a symptom" },
            OmegaProbeDigest.Of([root ?? ""])));
    }
}

/// <summary>
/// Ω43 OmegaPredict — forecasting and early warning: detects a sustained
/// threshold-crossing trend over a metric series; a single spike is a
/// finding, not a forecast.
/// </summary>
public sealed class OmegaPredictService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-43", "OmegaPredict",
        "Forecasting, predictive operations and early-warning intelligence",
        ["metric-series", "thresholds"], new Dictionary<string, string>
        {
            ["predict.v1"] = "early-warning",
        });

    public bool EarlyWarning(IReadOnlyList<double> series, double threshold, int sustained)
    {
        if (sustained < 1 || series.Count == 0 || double.IsNaN(threshold)) return false;
        var streak = 0;
        foreach (var v in series)
        {
            streak = v >= threshold ? streak + 1 : 0;
            if (streak >= sustained) return true;
        }
        return false;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var warned = EarlyWarning([1, 2, 3, 9, 9, 9], 5, 3);
        var spikeIgnored = !EarlyWarning([1, 9, 1, 1, 1], 5, 3);
        var invalidWindowClosed = !EarlyWarning([9, 9, 9], 5, 0);
        var operational = warned && spikeIgnored && invalidWindowClosed;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["sustained"] = "3" },
            operational ? [] : new List<string> { "self-verification failed: warned on a spike or missed a sustained breach" },
            OmegaProbeDigest.Of(["sustained:3", "threshold:5"])));
    }
}

/// <summary>
/// Ω44 OmegaFinality — evidence-dependent finality: an operation is final
/// only when every required finality dimension carries verified evidence —
/// settlement, ledger, instruction and signature each satisfied.
/// </summary>
public sealed class OmegaFinalityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-44", "OmegaFinality",
        "Evidence-dependent financial and operational finality",
        ["OMEGASETTLEMENT"], new Dictionary<string, string>
        {
            ["finality.v1"] = "finality-verdict",
        });

    private static readonly IReadOnlyList<string> Dimensions =
        ["settlement", "ledger", "instruction", "signature"];

    public (bool Final, IReadOnlyList<string> Missing) Evaluate(
        IReadOnlyDictionary<string, bool> dimensionEvidence) =>
        (Dimensions.All(d => dimensionEvidence.TryGetValue(d, out var ok) && ok),
         Dimensions.Where(d => !dimensionEvidence.TryGetValue(d, out var ok) || !ok).ToList());

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var all = Dimensions.ToDictionary(d => d, _ => true);
        var final = Evaluate(all);
        var partial = Evaluate(new Dictionary<string, bool>
        {
            ["settlement"] = true, ["ledger"] = true, ["instruction"] = true, ["signature"] = false,
        });
        var operational = final.Final && !partial.Final
                          && partial.Missing.SequenceEqual(new[] { "signature" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["dimensions"] = Dimensions.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: finality declared on missing evidence" },
            OmegaProbeDigest.Of(Dimensions)));
    }
}

/// <summary>
/// Ω45 OmegaRecovery — controlled repair and recovery: plans repairs in
/// dependency order — dependencies are restored before their dependents —
/// and refuses recovery steps for components with no registered repair path.
/// </summary>
public sealed class OmegaRecoveryService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-45", "OmegaRecovery",
        "Controlled repair, resilience, rollback and recovery",
        ["repair-catalogue", "dependency-graph"], new Dictionary<string, string>
        {
            ["recovery.v1"] = "repair-plan",
        });

    public IReadOnlyList<string> Plan(
        IReadOnlyList<string> failed,
        IReadOnlyDictionary<string, IReadOnlyList<string>> dependsOn,
        IReadOnlySet<string> repairable)
    {
        var ordered = new List<string>();
        var done = new HashSet<string>(StringComparer.Ordinal);
        var remaining = failed.ToHashSet(StringComparer.Ordinal);
        while (remaining.Count > 0)
        {
            var ready = remaining.Where(f =>
                dependsOn.GetValueOrDefault(f, []).All(d => !remaining.Contains(d) || done.Contains(d))).ToList();
            if (ready.Count == 0)
            {
                ordered.AddRange(remaining.Order(StringComparer.Ordinal).Select(f => $"blocked:{f}"));
                break;
            }
            foreach (var f in ready)
            {
                ordered.Add(repairable.Contains(f) ? $"repair:{f}" : $"manual:{f}");
                done.Add(f);
                remaining.Remove(f);
            }
        }
        return ordered;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var deps = new Dictionary<string, IReadOnlyList<string>> { ["api"] = ["db"] };
        var plan = Plan(["api", "db"], deps, new HashSet<string> { "db" });
        var operational = plan.SequenceEqual(new[] { "repair:db", "manual:api" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["steps"] = plan.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: repair order violated dependency" },
            OmegaProbeDigest.Of(plan)));
    }
}

/// <summary>
/// Ω46 OmegaCommerce — marketplace: a listing is publishable only when its
/// required metadata is complete and its entitlement check passes; drafts
/// are never purchasable.
/// </summary>
public sealed class OmegaCommerceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-46", "OmegaCommerce",
        "Product, service, API, integration and workflow marketplaces",
        ["listing-registry", "entitlements"], new Dictionary<string, string>
        {
            ["commerce.v1"] = "listing-verdict",
        });

    public sealed record Listing(string Id, bool Published, IReadOnlyList<string> Metadata, bool PublisherEntitled);

    private static readonly IReadOnlyList<string> RequiredMetadata = ["name", "version", "owner"];

    public bool Publishable(Listing l) =>
        !l.Published && l.PublisherEntitled && RequiredMetadata.All(m => l.Metadata.Contains(m));

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var publishable = Publishable(new("l1", false, ["name", "version", "owner"], true));
        var draftBlocked = !Publishable(new("l2", false, ["name"], true));
        var unentitledBlocked = !Publishable(new("l3", false, ["name", "version", "owner"], false));
        var publishedBlocked = !Publishable(new("l4", true, ["name", "version", "owner"], true));
        var operational = publishable && draftBlocked && unentitledBlocked && publishedBlocked;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["required"] = RequiredMetadata.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: publishable gate passed an incomplete listing" },
            OmegaProbeDigest.Of(RequiredMetadata)));
    }
}

/// <summary>
/// Ω47 OmegaAcademy — enterprise training: unlocks the next competency only
/// when its prerequisites are passed; skipped prerequisites block
/// progression, never get waived.
/// </summary>
public sealed class OmegaAcademyService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-47", "OmegaAcademy",
        "Enterprise training, practical labs, skills and certification",
        ["curriculum", "competency-records"], new Dictionary<string, string>
        {
            ["academy.v1"] = "progression-decision",
        });

    public sealed record Module(string Id, IReadOnlyList<string> Prerequisites);

    public IReadOnlyList<string> Unlocked(
        IReadOnlyList<Module> modules, IReadOnlySet<string> passed) =>
        modules.Where(m => !passed.Contains(m.Id) && m.Prerequisites.All(passed.Contains))
            .Select(m => m.Id).ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var modules = new List<Module>
        {
            new("m1", []),
            new("m2", ["m1"]),
            new("m3", ["m2"]),
        };
        var passed = new HashSet<string> { "m1" };
        var unlocked = Unlocked(modules, passed);
        var operational = unlocked.SequenceEqual(new[] { "m2" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["unlocked"] = unlocked.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: progression skipped a prerequisite" },
            OmegaProbeDigest.Of(unlocked)));
    }
}

/// <summary>
/// Ω48 OmegaAudit — continuous audit and lineage: verifies trail coverage —
/// every action in scope must appear in the audit trail with an actor;
/// missing entries are audit findings.
/// </summary>
public sealed class OmegaAuditService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-48", "OmegaAudit",
        "Continuous audit, lineage, evidence and MQSGA integration",
        ["audit-trail", "action-scope"], new Dictionary<string, string>
        {
            ["audit.v1"] = "coverage-report",
        });

    public sealed record TrailEntry(string ActionId, string? Actor);

    public IReadOnlyList<string> Findings(
        IReadOnlyList<string> actions, IReadOnlyList<TrailEntry> trail) =>
        actions.Where(a => !trail.Any(t => t.ActionId == a && !string.IsNullOrWhiteSpace(t.Actor)))
            .Select(a => $"{a}: no attributed audit entry").ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var trail = new List<TrailEntry>
        {
            new("a1", "operator"), new("a2", null),
        };
        var findings = Findings(["a1", "a2", "a3"], trail);
        var operational = findings.Count == 2
                          && findings.Any(f => f.StartsWith("a2:")) && findings.Any(f => f.StartsWith("a3:"));
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["findings"] = findings.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: coverage gap not reported" },
            OmegaProbeDigest.Of(findings)));
    }
}

/// <summary>
/// Ω49 OmegaSynchrony — cross-domain state coordination: detects divergent
/// copies of the same record across domains and reports the divergence with
/// the differing values, never silently last-write-wins.
/// </summary>
public sealed class OmegaSynchronyService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-49", "OmegaSynchrony",
        "CRM, Service Desk, Operations and cross-domain state coordination",
        ["domain-copies", "record-keys"], new Dictionary<string, string>
        {
            ["synchrony.v1"] = "divergence-report",
        });

    public IReadOnlyList<string> Divergent(
        IReadOnlyDictionary<string, string> domainA,
        IReadOnlyDictionary<string, string> domainB) =>
        domainA.Keys.Union(domainB.Keys, StringComparer.Ordinal)
            .Where(k =>
            {
                var hasA = domainA.TryGetValue(k, out var a);
                var hasB = domainB.TryGetValue(k, out var b);
                return hasA != hasB || a != b;
            })
            .Select(k => $"{k}: a={(domainA.TryGetValue(k, out var av) ? av : "∅")} b={(domainB.TryGetValue(k, out var bv) ? bv : "∅")}")
            .Order(StringComparer.Ordinal).ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var a = new Dictionary<string, string> { ["r1"] = "v1", ["r2"] = "x" };
        var b = new Dictionary<string, string> { ["r1"] = "v1", ["r2"] = "y", ["r3"] = "z" };
        var divergent = Divergent(a, b);
        var operational = divergent.Count == 2
                          && divergent[0].StartsWith("r2:") && divergent[1].StartsWith("r3:");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["divergent"] = divergent.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: divergence not reported" },
            OmegaProbeDigest.Of(divergent)));
    }
}

/// <summary>
/// Ω50 OmegaEvolution — controlled capability upgrade: a swap is permitted
/// only when the new version declares compatibility with every interface the
/// current consumers bind — breaking changes are refused.
/// </summary>
public sealed class OmegaEvolutionService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-50", "OmegaEvolution",
        "Controlled capability discovery, upgrade and continuous engineering",
        ["interface-bindings", "upgrade-manifest"], new Dictionary<string, string>
        {
            ["evolution.v1"] = "upgrade-verdict",
        });

    public sealed record Upgrade(string Interface, string Version, IReadOnlyList<string> CompatibleWith);

    public bool SafeToUpgrade(Upgrade u, IReadOnlyList<string> boundInterfaces) =>
        boundInterfaces.All(b => u.CompatibleWith.Contains(b));

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var safe = SafeToUpgrade(
            new("ledger.api", "2.0", ["ledger.api@1", "ledger.api@2"]),
            ["ledger.api@1"]);
        var breaking = !SafeToUpgrade(
            new("ledger.api", "3.0", ["ledger.api@3"]),
            ["ledger.api@1"]);
        var operational = safe && breaking;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["checks"] = "2" },
            operational ? [] : new List<string> { "self-verification failed: breaking upgrade admitted" },
            OmegaProbeDigest.Of(["ledger.api@1", "ledger.api@2"])));
    }
}
