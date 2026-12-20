namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω21 OmegaFabric — universal service/event/data fabric: maintains the
/// registration graph of producers and consumers and finds unmatched
/// contracts — a consumer with no registered producer is a finding.
/// </summary>
public sealed class OmegaFabricService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-21", "OmegaFabric",
        "Universal service, event, data and integration fabric",
        ["service-registry", "contract-registry"], new Dictionary<string, string>
        {
            ["fabric.v1"] = "contract-graph",
        });

    public sealed record Binding(string Consumer, string Contract);

    public IReadOnlyList<string> UnmatchedContracts(
        IReadOnlyList<Binding> consumers, IReadOnlyList<string> producers) =>
        consumers.Where(c => !producers.Contains(c.Contract))
            .Select(c => $"{c.Consumer} requires {c.Contract} — no producer")
            .ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var unmatched = UnmatchedContracts(
            [new("svc-a", "ledger.v1"), new("svc-b", "missing.v1")],
            ["ledger.v1"]);
        var operational = unmatched.Count == 1 && unmatched[0].Contains("svc-b");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["unmatched"] = unmatched.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: unmatched contract not detected" },
            OmegaProbeDigest.Of(unmatched)));
    }
}

/// <summary>
/// Ω22 OmegaEdge — edge infrastructure: classifies edge-node reachability and
/// jurisdiction so workloads are placed only on healthy, in-scope edges.
/// </summary>
public sealed class OmegaEdgeService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-22", "OmegaEdge",
        "Edge infrastructure, distributed workloads and institutional connectivity",
        ["edge-registry", "jurisdiction-map"], new Dictionary<string, string>
        {
            ["edge.v1"] = "placement-decision",
        });

    public sealed record EdgeNode(string Id, string Jurisdiction, bool Reachable);

    public IReadOnlyList<EdgeNode> Eligible(
        IReadOnlyList<EdgeNode> nodes, IReadOnlySet<string> allowedJurisdictions) =>
        nodes.Where(n => n.Reachable && allowedJurisdictions.Contains(n.Jurisdiction)).ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var nodes = new List<EdgeNode>
        {
            new("edge-eu-1", "eu", true),
            new("edge-eu-2", "eu", false),
            new("edge-ap-1", "ap", true),
        };
        var eligible = Eligible(nodes, new HashSet<string> { "eu" });
        var operational = eligible.Count == 1 && eligible[0].Id == "edge-eu-1";
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["nodes"] = nodes.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: placement admitted unreachable/out-of-jurisdiction edge" },
            OmegaProbeDigest.Of(eligible.Select(e => e.Id))));
    }
}

/// <summary>
/// Ω23 OmegaGateway — universal gateway and rail management: selects the rail
/// a corridor requires, rejects corridors no registered rail supports.
/// </summary>
public sealed class OmegaGatewayService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-23", "OmegaGateway",
        "Universal gateway, protocol and rail management",
        ["rail-registry", "corridor-map"], new Dictionary<string, string>
        {
            ["gateway.v1"] = "route-decision",
        });

    public sealed record Rail(string Id, IReadOnlyList<string> Corridors, bool Operational);

    public string? SelectRail(string corridor, IReadOnlyList<Rail> rails) =>
        rails.Where(r => r.Operational && r.Corridors.Contains(corridor))
            .Select(r => r.Id).FirstOrDefault();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var rails = new List<Rail>
        {
            new("swift", ["eu-us"], true),
            new("target2", ["eu-eu"], false),
        };
        var routed = SelectRail("eu-us", rails);
        var downNotRouted = SelectRail("eu-eu", rails) is null;
        var operational = routed == "swift" && downNotRouted;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["rails"] = rails.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: routed via a non-operational rail" },
            OmegaProbeDigest.Of(rails.Select(r => r.Id))));
    }
}

/// <summary>
/// Ω24 OmegaWallet — wallet administration across custody tiers: enforces the
/// custody hierarchy (a wallet may delegate only within its tier) and the
/// balance conservation invariant.
/// </summary>
public sealed class OmegaWalletService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-24", "OmegaWallet",
        "Personal, institutional, treasury, custody and MasterWallet administration",
        ["wallet-registry", "custody-policy"], new Dictionary<string, string>
        {
            ["wallet.v1"] = "custody-check",
        });

    public sealed record Wallet(string Id, string Tier, decimal Balance);
    private static readonly string[] Hierarchy = ["personal", "institutional", "treasury", "master"];

    public bool MayDelegate(Wallet from, Wallet to)
    {
        var fromRank = Hierarchy.IndexOf(from.Tier);
        var toRank = Hierarchy.IndexOf(to.Tier);
        return fromRank >= 0 && toRank >= 0 && fromRank > toRank;
    }

    public bool Conserved(decimal before, decimal after, decimal moved, decimal received) =>
        before - moved + received == after;

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var treasury = new Wallet("t1", "treasury", 0);
        var inst = new Wallet("i1", "institutional", 0);
        var master = new Wallet("m1", "master", 0);
        var downOk = MayDelegate(master, inst) && MayDelegate(treasury, inst);
        var upRefused = !MayDelegate(inst, treasury);
        var conserved = Conserved(1000, 1000, 200, 200);
        var leakDetected = !Conserved(1000, 800, 200, 100);
        var operational = downOk && upRefused && conserved && leakDetected;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["tiers"] = Hierarchy.Length.ToString() },
            operational ? [] : new List<string> { "self-verification failed: custody hierarchy or conservation violated" },
            OmegaProbeDigest.Of(Hierarchy)));
    }
}

/// <summary>
/// Ω25 OmegaPipeline — Global/Genesis pipeline management: orders pipeline
/// stages by dependency and refuses to start a stage whose inputs are not
/// sealed by the previous stage.
/// </summary>
public sealed class OmegaPipelineService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-25", "OmegaPipeline",
        "Global Pipelines and Genesis Pipelines management",
        ["pipeline-registry", "stage-seals"], new Dictionary<string, string>
        {
            ["pipeline.v1"] = "stage-gate",
        });

    public sealed record Stage(string Id, IReadOnlyList<string> Inputs, bool Sealed);

    public IReadOnlyList<string> RunnableStages(IReadOnlyList<Stage> stages) =>
        stages.Where(s => !s.Sealed
                && s.Inputs.All(i => stages.Any(p => p.Id == i && p.Sealed)))
            .Select(s => s.Id).ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var initial = new List<Stage>
        {
            new("ingest", [], false),
            new("reconcile", ["ingest"], false),
            new("publish", ["reconcile"], false),
            new("orphan", ["nonexistent"], false),
        };
        var progressed = initial.Select(s => s.Id == "ingest" ? s with { Sealed = true } : s).ToList();
        var first = RunnableStages(initial);
        var second = RunnableStages(progressed);
        var operational = first.SequenceEqual(new[] { "ingest" })
                          && second.SequenceEqual(new[] { "reconcile" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["runnable"] = string.Join(",", second) },
            operational ? [] : new List<string> { "self-verification failed: stage gate passed an unsealed/unknown input" },
            OmegaProbeDigest.Of(first.Concat(second))));
    }
}

/// <summary>
/// Ω26 OmegaSentinel — monitoring, protection and response: triages alerts to
/// the correct escalation tier; critical alerts never fall below P1.
/// </summary>
public sealed class OmegaSentinelCapabilityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-26", "OmegaSentinel",
        "Universal monitoring, protection and response — Sentinel ecosystem",
        ["alert-stream", "escalation-policy"], new Dictionary<string, string>
        {
            ["sentinel.v1"] = "triage-decision",
        });

    public sealed record Alert(string Kind, int Severity);
    public static string Triage(Alert a) => a.Severity switch
    {
        >= 9 => "P1-page",
        >= 7 => "P2-bridge",
        >= 4 => "P3-queue",
        _ => "P4-observe",
    };

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var decisions = new[]
        {
            Triage(new("vault-drift", 10)),
            Triage(new("latency", 8)),
            Triage(new("metric-gap", 5)),
            Triage(new("heartbeat", 1)),
        };
        var operational = decisions.SequenceEqual(new[] { "P1-page", "P2-bridge", "P3-queue", "P4-observe" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["alerts"] = decisions.Length.ToString() },
            operational ? [] : new List<string> { "self-verification failed: escalation tier misrouted" },
            OmegaProbeDigest.Of(decisions)));
    }
}

/// <summary>
/// Ω27 OmegaWorkflow — durable executable workflows: a step may transition
/// only from its predecessor state; failed steps invoke compensation in
/// reverse order.
/// </summary>
public sealed class OmegaWorkflowService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-27", "OmegaWorkflow",
        "Universal Workflow Fabric and Marketplace — durable executable workflows",
        ["workflow-store", "compensation"], new Dictionary<string, string>
        {
            ["workflow.v1"] = "state-transition",
        });

    public sealed record Definition(IReadOnlyList<string> Steps);

    public IReadOnlyList<string> Run(Definition def, IReadOnlySet<string> failing)
    {
        var done = new List<string>();
        foreach (var step in def.Steps)
        {
            if (failing.Contains(step))
                return done.AsEnumerable().Reverse().Select(s => $"compensate:{s}")
                    .Prepend($"failed:{step}").ToList();
            done.Add(step);
        }
        return done;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var def = new Definition(["a", "b", "c"]);
        var ok = Run(def, new HashSet<string>());
        var compensated = Run(def, new HashSet<string> { "c" });
        var operational = ok.SequenceEqual(new[] { "a", "b", "c" })
                          && compensated.SequenceEqual(new[] { "failed:c", "compensate:b", "compensate:a" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["steps"] = def.Steps.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: compensation order wrong" },
            OmegaProbeDigest.Of(ok.Concat(compensated))));
    }
}

/// <summary>
/// Ω28 OmegaIdentity — Entra federation, KoreID and Sovereign Passport:
/// resolves a federated subject to a KoreID only through a registered claim
/// mapping; unmapped subjects are refused, never defaulted.
/// </summary>
public sealed class OmegaIdentityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-28", "OmegaIdentity",
        "Entra federation, KoreID, Sovereign Passport and granular access",
        ["identity-mappings", "entra-tenant"], new Dictionary<string, string>
        {
            ["identity.v1"] = "subject-resolution",
        });

    public string? Resolve(IReadOnlyDictionary<string, string> claims,
        IReadOnlyDictionary<string, string> mappings) =>
        claims.TryGetValue("oid", out var oid)
        && !string.IsNullOrWhiteSpace(oid)
        && mappings.TryGetValue(oid, out var koreId)
        && !string.IsNullOrWhiteSpace(koreId)
            ? koreId : null;

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var mappings = new Dictionary<string, string> { ["oid-1"] = "kore:alice" };
        var resolved = Resolve(new Dictionary<string, string> { ["oid"] = "oid-1" }, mappings);
        var unmapped = Resolve(new Dictionary<string, string> { ["oid"] = "oid-x" }, mappings);
        var noClaim = Resolve(new Dictionary<string, string>(), mappings);
        var operational = resolved == "kore:alice" && unmapped is null && noClaim is null;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["mappings"] = mappings.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: unmapped subject resolved" },
            OmegaProbeDigest.Of(mappings.Values)));
    }
}

/// <summary>
/// Ω29 OmegaBusiness — enterprise operations: validates business-object
/// lifecycle transitions (a case moves only through declared states) and
/// rejects invalid jumps.
/// </summary>
public sealed class OmegaBusinessService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-29", "OmegaBusiness",
        "ERP, CRM, Business Suite, Service Desk and enterprise operations",
        ["business-objects", "lifecycle"], new Dictionary<string, string>
        {
            ["business.v1"] = "lifecycle-transition",
        });

    private static readonly IReadOnlyDictionary<string, IReadOnlyList<string>> Transitions =
        new Dictionary<string, IReadOnlyList<string>>
        {
            ["open"] = ["triaged", "closed"],
            ["triaged"] = ["in-progress", "closed"],
            ["in-progress"] = ["resolved"],
            ["resolved"] = ["closed"],
        };

    public bool CanTransition(string from, string to) =>
        Transitions.TryGetValue(from, out var next) && next.Contains(to);

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var ok = CanTransition("open", "triaged") && CanTransition("resolved", "closed");
        var jumpRefused = !CanTransition("open", "resolved") && !CanTransition("closed", "open");
        var operational = ok && jumpRefused;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["states"] = Transitions.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: invalid lifecycle transition admitted" },
            OmegaProbeDigest.Of(Transitions.SelectMany(kv => kv.Value.Select(v => $"{kv.Key}->{v}")))));
    }
}

/// <summary>
/// Ω30 OmegaCertification — competency and entitlement certification: a grant
/// is issued only when required competencies are evidenced and unexpired.
/// </summary>
public sealed class OmegaCertificationService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-30", "OmegaCertification",
        "Academy, competency, entitlement and production certification",
        ["competency-register", "entitlements"], new Dictionary<string, string>
        {
            ["certification.v1"] = "entitlement-grant",
        });

    public sealed record Competency(string Id, long ExpiresAt);
    public sealed record Candidate(string Id, IReadOnlyList<Competency> Competencies);

    public bool Grant(Candidate c, IReadOnlyList<string> required, long at) =>
        required.Count > 0
        && required.All(r => c.Competencies.Any(x => x.Id == r && x.ExpiresAt > at));

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var required = new List<string> { "settle-ops", "risk-l2" };
        var qualified = new Candidate("c1", [new("settle-ops", 2000), new("risk-l2", 2000)]);
        var expired = new Candidate("c2", [new("settle-ops", 500), new("risk-l2", 2000)]);
        var granted = Grant(qualified, required, 1000);
        var expiredRefused = !Grant(expired, required, 1000);
        var operational = granted && expiredRefused;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["required"] = required.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: granted with expired competency" },
            OmegaProbeDigest.Of(required)));
    }
}
