namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω31 OmegaTruth — Ledger-Truth Mesh: every conclusion must trace to a root
/// evidence item through the provenance graph. Orphaned conclusions are
/// findings, never quietly trusted.
/// </summary>
public sealed class OmegaTruthService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-31", "OmegaTruth",
        "Ledger-Truth Mesh and authoritative evidence provenance",
        ["truth-graph", "evidence-store"], new Dictionary<string, string>
        {
            ["truth.v1"] = "provenance-check",
        });

    public IReadOnlyList<string> Orphans(
        IReadOnlyDictionary<string, IReadOnlyList<string>> lineage,
        IReadOnlySet<string> roots)
    {
        var orphans = new List<string>();
        foreach (var (node, parents) in lineage)
        {
            var reachable = false;
            var frontier = new Queue<string>(parents);
            var seen = new HashSet<string>(StringComparer.Ordinal);
            while (frontier.Count > 0)
            {
                var p = frontier.Dequeue();
                if (!seen.Add(p)) continue;
                if (roots.Contains(p)) { reachable = true; break; }
                if (lineage.TryGetValue(p, out var next))
                    foreach (var n in next) frontier.Enqueue(n);
            }
            if (!reachable) orphans.Add($"{node}: no path to root evidence");
        }
        return orphans;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var lineage = new Dictionary<string, IReadOnlyList<string>>
        {
            ["conclusion-a"] = ["ev-1"],
            ["conclusion-b"] = ["conclusion-a"],
            ["orphan-c"] = ["ghost"],
        };
        var orphans = Orphans(lineage, new HashSet<string> { "ev-1" });
        var operational = orphans.Count == 1 && orphans[0].Contains("orphan-c");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["orphans"] = orphans.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: orphan conclusion not detected" },
            OmegaProbeDigest.Of(orphans)));
    }
}

/// <summary>
/// Ω32 OmegaRipples — durable event propagation: models publication → routing
/// → acknowledgment; unacknowledged events after the ack window go to the
/// dead-letter queue, never dropped silently.
/// </summary>
public sealed class OmegaRipplesService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-32", "OmegaRipples",
        "Durable event propagation — publication, routing, acknowledgment, dead-letter",
        ["event-bus", "dead-letter"], new Dictionary<string, string>
        {
            ["ripples.v1"] = "delivery-outcome",
        });

    public sealed record EventRecord(string Id, bool Delivered, bool Acknowledged, long AckDeadline, long Now);
    public enum Outcome { Delivered, Retrying, DeadLettered }

    public static Outcome Classify(EventRecord e)
    {
        if (e.Delivered && e.Acknowledged) return Outcome.Delivered;
        return e.Now > e.AckDeadline ? Outcome.DeadLettered : Outcome.Retrying;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var outcomes = new[]
        {
            Classify(new("e1", true, true, 100, 50)),
            Classify(new("e2", true, false, 100, 50)),
            Classify(new("e3", true, false, 100, 200)),
        };
        var operational = outcomes.SequenceEqual(new[]
            { Outcome.Delivered, Outcome.Retrying, Outcome.DeadLettered });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["events"] = outcomes.Length.ToString() },
            operational ? [] : new List<string> { "self-verification failed: delivery outcome misclassified" },
            OmegaProbeDigest.Of(outcomes.Select(o => o.ToString()))));
    }
}

/// <summary>
/// Ω33 OmegaHarmonics — cross-system consistency: detects version skew on
/// shared contracts — the same contract id must resolve to one version
/// across every system that binds it.
/// </summary>
public sealed class OmegaHarmonicsService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-33", "OmegaHarmonics",
        "Cross-system consistency and reconciliation intelligence",
        ["contract-bindings", "system-inventory"], new Dictionary<string, string>
        {
            ["harmonics.v1"] = "skew-report",
        });

    public sealed record Binding(string System, string Contract, string Version);

    public IReadOnlyList<string> Skew(IReadOnlyList<Binding> bindings) =>
        bindings.GroupBy(b => b.Contract, StringComparer.Ordinal)
            .Where(g => g.Select(b => b.Version).Distinct().Count() > 1)
            .Select(g => $"{g.Key}: {string.Join(",", g.Select(b => $"{b.System}@{b.Version}"))}")
            .ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var skew = Skew(
        [
            new("ledger-a", "settlement.v1", "1.0"),
            new("ledger-b", "settlement.v1", "2.0"),
            new("ledger-c", "clearing.v1", "1.0"),
            new("ledger-d", "clearing.v1", "1.0"),
        ]);
        var operational = skew.Count == 1 && skew[0].Contains("settlement.v1");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["skewed"] = skew.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: version skew not detected" },
            OmegaProbeDigest.Of(skew)));
    }
}

/// <summary>
/// Ω34 OmegaMerge — ledger merge sync: three-way merge of journal state —
/// entries added on either side merge; the same entry mutated differently on
/// both sides is a conflict, never auto-resolved.
/// </summary>
public sealed class OmegaMergeService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-34", "OmegaMerge",
        "Ledger Merge Sync and controlled convergence",
        ["OMEGALEDGER"], new Dictionary<string, string>
        {
            ["merge.v1"] = "merge-result",
        });

    public sealed record MergeResult(
        IReadOnlyDictionary<string, string> Merged, IReadOnlyList<string> Conflicts);

    public MergeResult Merge(
        IReadOnlyDictionary<string, string> baseState,
        IReadOnlyDictionary<string, string> left,
        IReadOnlyDictionary<string, string> right)
    {
        var merged = new Dictionary<string, string>(StringComparer.Ordinal);
        var conflicts = new List<string>();
        foreach (var key in baseState.Keys.Union(left.Keys, StringComparer.Ordinal)
                     .Union(right.Keys, StringComparer.Ordinal).Order(StringComparer.Ordinal))
        {
            var hasB = baseState.TryGetValue(key, out var bv);
            var hasL = left.TryGetValue(key, out var lv);
            var hasR = right.TryGetValue(key, out var rv);

            if (hasL && hasR && lv == rv)
            {
                merged[key] = lv!;
                continue;
            }
            if (!hasL && !hasR)
            {
                continue; // deleted identically on both sides
            }
            if (!hasB)
            {
                if (hasL && hasR)
                    conflicts.Add($"{key}: left={lv} right={rv}");
                else if (hasL)
                    merged[key] = lv!;
                else
                    merged[key] = rv!;
                continue;
            }

            var leftChanged = !hasL || lv != bv;
            var rightChanged = !hasR || rv != bv;
            if (leftChanged && rightChanged)
            {
                conflicts.Add($"{key}: left={(hasL ? lv : "∅")} right={(hasR ? rv : "∅")}");
            }
            else if (leftChanged)
            {
                if (hasL) merged[key] = lv!;
            }
            else if (rightChanged)
            {
                if (hasR) merged[key] = rv!;
            }
            else
            {
                merged[key] = bv!;
            }
        }
        return new(merged, conflicts);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var baseState = new Dictionary<string, string> { ["a"] = "1", ["b"] = "1" };
        var left = new Dictionary<string, string> { ["a"] = "1", ["b"] = "2", ["c"] = "l" };
        var right = new Dictionary<string, string> { ["a"] = "1", ["b"] = "3", ["d"] = "r" };
        var result = Merge(baseState, left, right);
        var operational = result.Merged["c"] == "l" && result.Merged["d"] == "r"
                          && result.Conflicts.Count == 1 && result.Conflicts[0].StartsWith("b:");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["conflicts"] = result.Conflicts.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: merge mis-merged or missed conflict" },
            OmegaProbeDigest.Of(result.Conflicts.Concat(result.Merged.Select(kv => $"{kv.Key}={kv.Value}")))));
    }
}

/// <summary>
/// Ω35 OmegaBankFactory — bank integration factory under institutional
/// authorization: an onboarding package advances only when every required
/// artifact is produced; execution requires the authorization envelope.
/// </summary>
public sealed class OmegaBankFactoryService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-35", "OmegaBankFactory",
        "Autonomous Bank Integration Factory under institutional authorization",
        ["onboarding-spec", "authorization"], new Dictionary<string, string>
        {
            ["bankfactory.v1"] = "onboarding-readiness",
        });

    private static readonly IReadOnlyList<string> RequiredArtifacts =
        ["connectivity", "certificates", "account-map", "sanctions-screen", "settlement-rail"];

    public (bool Ready, IReadOnlyList<string> Missing) Readiness(
        IReadOnlyList<string> produced, bool authorized)
    {
        var missing = RequiredArtifacts
            .Where(a => !produced.Contains(a)).ToList();
        return (authorized && missing.Count == 0, missing);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var all = RequiredArtifacts.ToList();
        var ready = Readiness(all, authorized: true);
        var unauthorized = Readiness(all, authorized: false);
        var partial = Readiness(["connectivity"], authorized: true);
        var operational = ready.Ready && !unauthorized.Ready && !partial.Ready
                          && partial.Missing.Count == RequiredArtifacts.Count - 1;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["required"] = RequiredArtifacts.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: readiness passed unauthorized/incomplete package" },
            OmegaProbeDigest.Of(RequiredArtifacts)));
    }
}

/// <summary>
/// Ω36 OmegaNodes — node estate management: a layer is quorate only when the
/// required fraction of its registered nodes is healthy and reachable.
/// </summary>
public sealed class OmegaNodesService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-36", "OmegaNodes",
        "RTNs, agent nodes, observer nodes, edge nodes and Supernodes",
        ["node-registry", "health"], new Dictionary<string, string>
        {
            ["nodes.v1"] = "quorum-verdict",
        });

    public sealed record Node(string Id, string Layer, bool Healthy);

    public bool Quorate(string layer, IReadOnlyList<Node> nodes, double requiredFraction)
    {
        var layerNodes = nodes.Where(n => n.Layer == layer).ToList();
        return double.IsFinite(requiredFraction)
               && requiredFraction > 0
               && requiredFraction <= 1
               && layerNodes.Count > 0
               && (double)layerNodes.Count(n => n.Healthy) / layerNodes.Count >= requiredFraction;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var nodes = new List<Node>
        {
            new("n1", "rtn", true), new("n2", "rtn", true), new("n3", "rtn", false),
            new("e1", "edge", false), new("e2", "edge", false),
        };
        var rtnQuorate = Quorate("rtn", nodes, 2.0 / 3.0);
        var edgeNot = !Quorate("edge", nodes, 2.0 / 3.0);
        var absentNot = !Quorate("observer", nodes, 0.5);
        var operational = rtnQuorate && edgeNot && absentNot;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["nodes"] = nodes.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: quorum verdict wrong" },
            OmegaProbeDigest.Of(nodes.Select(n => $"{n.Id}:{n.Healthy}"))));
    }
}

/// <summary>
/// Ω37 OmegaControl — control planes: routes a control request to the plane
/// owning its scope; out-of-scope requests are refused, never defaulted to
/// the master plane.
/// </summary>
public sealed class OmegaControlService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-37", "OmegaControl",
        "Master, Universal, Institutional and Edge Control Planes",
        ["plane-registry", "scope-map"], new Dictionary<string, string>
        {
            ["control.v1"] = "plane-route",
        });

    private static readonly IReadOnlyList<(string Prefix, string Plane)> Routes =
        [("master:", "master"), ("univ:", "universal"), ("inst:", "institutional"), ("edge:", "edge")];

    public string? Route(string scope) =>
        Routes.Where(r => scope.StartsWith(r.Prefix, StringComparison.Ordinal))
            .Select(r => r.Plane).FirstOrDefault();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var decisions = Routes.Select(r => Route($"{r.Prefix}x")).ToList();
        var unknown = Route("unknown:x") is null;
        var operational = decisions.SequenceEqual(Routes.Select(r => r.Plane)) && unknown;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["planes"] = Routes.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: scope misrouted" },
            OmegaProbeDigest.Of(decisions.Where(d => d is not null)!)));
    }
}

/// <summary>
/// Ω38 OmegaConfig — desired-state manifests and toggle evaluation: reports
/// config drift between the manifest and observed state, and evaluates
/// toggles fail-closed (absent = off).
/// </summary>
public sealed class OmegaConfigService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-38", "OmegaConfig",
        "Settings, ConfigMaps, toggles and Desired State Manifests",
        ["desired-state", "config-store"], new Dictionary<string, string>
        {
            ["config.v1"] = "drift-report",
        });

    public IReadOnlyList<string> Drift(
        IReadOnlyDictionary<string, string> desired,
        IReadOnlyDictionary<string, string> observed) =>
        desired.Where(kv => !observed.TryGetValue(kv.Key, out var v) || v != kv.Value)
            .Select(kv => kv.Key)
            .Concat(observed.Keys.Where(k => !desired.ContainsKey(k)).Select(k => $"{k}:unexpected"))
            .Order(StringComparer.Ordinal).ToList();

    public bool Toggle(string name, IReadOnlyDictionary<string, bool> toggles) =>
        toggles.TryGetValue(name, out var on) && on;

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var desired = new Dictionary<string, string> { ["region"] = "eu", ["replicas"] = "3" };
        var observed = new Dictionary<string, string> { ["region"] = "eu", ["replicas"] = "2" };
        var drift = Drift(desired, observed);
        var toggleOn = Toggle("feature-x", new Dictionary<string, bool> { ["feature-x"] = true });
        var absentOff = !Toggle("feature-y", new Dictionary<string, bool>());
        var operational = drift.SequenceEqual(new[] { "replicas" }) && toggleOn && absentOff;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["drift"] = drift.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: drift or fail-closed toggle broken" },
            OmegaProbeDigest.Of(drift)));
    }
}

/// <summary>
/// Ω39 OmegaDeploy — releases and rollback: a release is healthy only when
/// verified after deploy; unverified releases plan a rollback path through
/// the release stack in reverse order.
/// </summary>
public sealed class OmegaDeployService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-39", "OmegaDeploy",
        "Releases, deployment management, recovery and rollback",
        ["release-registry", "health-probes"], new Dictionary<string, string>
        {
            ["deploy.v1"] = "release-verdict",
        });

    public sealed record Release(string Id, bool Verified);

    public IReadOnlyList<string> RollbackPlan(IReadOnlyList<Release> stack) =>
        stack.Reverse()
            .Where(r => !r.Verified)
            .Select(r => $"rollback:{r.Id}")
            .ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var plan = RollbackPlan([new("r1", true), new("r2", false), new("r3", true), new("r4", false)]);
        var healthy = RollbackPlan([new("r1", true)]);
        var operational = plan.SequenceEqual(new[] { "rollback:r4", "rollback:r2" }) && healthy.Count == 0;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["rollback"] = plan.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: rollback plan wrong" },
            OmegaProbeDigest.Of(plan)));
    }
}

/// <summary>
/// Ω40 OmegaStress — resilience engineering: evaluates a chaos experiment's
/// verdict — a release is resilient only when every experiment's steady-state
/// hypothesis held under fault.
/// </summary>
public sealed class OmegaStressService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-40", "OmegaStress",
        "Ecosystem Stress Test Lab, resilience engineering and release validation",
        ["experiment-results", "steady-state"], new Dictionary<string, string>
        {
            ["stress.v1"] = "resilience-verdict",
        });

    public sealed record Experiment(string Id, string Fault, bool SteadyStateHeld);

    public (bool Resilient, IReadOnlyList<string> Failures) Evaluate(IReadOnlyList<Experiment> experiments)
    {
        var failures = experiments.Where(e => !e.SteadyStateHeld).Select(e => e.Id).ToList();
        if (experiments.Count == 0)
            failures.Add("no-experiments");
        return (failures.Count == 0, failures);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var resilient = Evaluate([new("exp-1", "pod-kill", true), new("exp-2", "net-partition", true)]);
        var broken = Evaluate([new("exp-3", "db-loss", false)]);
        var operational = resilient.Resilient && !broken.Resilient
                          && broken.Failures.SequenceEqual(new[] { "exp-3" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["failures"] = broken.Failures.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: verdict did not catch broken steady-state" },
            OmegaProbeDigest.Of(broken.Failures)));
    }
}
