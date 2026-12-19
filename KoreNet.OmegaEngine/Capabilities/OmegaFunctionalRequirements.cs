namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// OmegaAutonomy — bounded autonomous operation under delegated authority.
/// An action is permitted only inside a valid delegation envelope: matching
/// scope, unexpired, and issued by a delegator holding that scope. Anything
/// outside the envelope is refused — never uncontrolled execution.
/// </summary>
public sealed class OmegaAutonomyService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGAAUTONOMY", "OmegaAutonomy",
        "Bounded autonomous operation under delegated authority",
        ["delegation-registry", "authority-scope"], new Dictionary<string, string>
        {
            ["autonomy.v1"] = "delegation-envelope",
        });

    public sealed record Delegation(string DelegatorScope, string GrantedScope, long ExpiresAt);
    public sealed record ActionRequest(string Scope, long At);

    public bool IsPermitted(ActionRequest request, IReadOnlyList<Delegation> delegations) =>
        delegations.Any(d =>
            !string.IsNullOrWhiteSpace(request.Scope)
            && !string.IsNullOrWhiteSpace(d.DelegatorScope)
            && string.Equals(d.GrantedScope, request.Scope, StringComparison.Ordinal)
            && d.ExpiresAt >= request.At
            && (string.Equals(d.DelegatorScope, d.GrantedScope, StringComparison.Ordinal)
                || d.GrantedScope.StartsWith(d.DelegatorScope + ":", StringComparison.Ordinal)));

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var delegations = new List<Delegation>
        {
            new("settlement:read", "settlement:read", 2000),
            new("treasury", "treasury:rebalance", 1000),
        };
        var permitted = IsPermitted(new("settlement:read", 1500), delegations);
        var expiredRefused = !IsPermitted(new("treasury:rebalance", 1500), delegations);
        var outOfScopeRefused = !IsPermitted(new("vault:drain", 100), delegations);
        var operational = permitted && expiredRefused && outOfScopeRefused;

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["delegations"] = delegations.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: delegation envelope admitted an out-of-scope action" },
            OmegaProbeDigest.Of(delegations.Select(d => $"{d.GrantedScope}@{d.ExpiresAt}"))));
    }
}

/// <summary>
/// OmegaIntelligence — operational and symbolic intelligence: rule-based
/// signal classification and fact inference over an observed corpus.
/// </summary>
public sealed class OmegaIntelligenceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGAINTELLIGENCE", "OmegaIntelligence",
        "Operational and symbolic intelligence across the estate",
        ["signal-stream", "knowledge-base"], new Dictionary<string, string>
        {
            ["intel.v1"] = "classification-rule",
        });

    public sealed record Signal(string Kind, double Value, double Threshold);

    public IReadOnlyList<string> Classify(IReadOnlyList<Signal> signals) =>
        signals.Where(s => s.Value >= s.Threshold)
            .Select(s => $"{s.Kind}: breach {s.Value}>={s.Threshold}")
            .ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var corpus = new List<Signal>
        {
            new("latency", 950, 500),
            new("throughput", 100, 500),
            new("error-rate", 0.02, 0.05),
        };
        var findings = Classify(corpus);
        var operational = findings.Count == 1 && findings[0].Contains("latency");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["signals"] = corpus.Count.ToString(), ["findings"] = findings.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: classifier missed the breach" },
            OmegaProbeDigest.Of(findings)));
    }
}

/// <summary>
/// OmegaTrust — sovereign trust fabric: signature and attestation primitives.
/// Produces and verifies HMAC-SHA256 attestations; tampered evidence is
/// rejected, never repaired.
/// </summary>
public sealed class OmegaTrustService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGATRUST", "OmegaTrust",
        "Sovereign trust fabric — identity, signature and attestation primitives",
        ["lick-signing", "attestation-chain"], new Dictionary<string, string>
        {
            ["trust.v1"] = "attestation",
        });

    public static string Sign(string key, string payload)
    {
        var bytes = System.Text.Encoding.UTF8.GetBytes(payload);
        var keyBytes = System.Text.Encoding.UTF8.GetBytes(key);
        return Convert.ToHexString(
            new System.Security.Cryptography.HMACSHA256(keyBytes).ComputeHash(bytes)).ToLowerInvariant();
    }

    public static bool Verify(string key, string payload, string signature)
    {
        var expected = System.Text.Encoding.UTF8.GetBytes(Sign(key, payload));
        var presented = System.Text.Encoding.UTF8.GetBytes(signature);
        return expected.Length == presented.Length
               && System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(expected, presented);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        const string key = "probe-key", payload = "attestation:probe";
        var sig = Sign(key, payload);
        var verifies = Verify(key, payload, sig);
        var tamperRejected = !Verify(key, payload + "!", sig);
        var operational = verifies && tamperRejected;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["attestation"] = sig[..12] },
            operational ? [] : new List<string> { "self-verification failed: attestation verify/tamper-reject broken" },
            OmegaProbeDigest.Of([sig])));
    }
}

/// <summary>
/// OmegaSecurity — security enforcement: role/attribute policy evaluation,
/// least privilege by default (deny unless granted).
/// </summary>
public sealed class OmegaSecurityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGASECURITY", "OmegaSecurity",
        "Security enforcement — RBAC/ABAC, policy authorization, least privilege",
        ["policy-store", "identity"], new Dictionary<string, string>
        {
            ["security.v1"] = "policy-decision",
        });

    public sealed record Subject(IReadOnlyList<string> Roles, IReadOnlyDictionary<string, string> Attributes);
    public sealed record Policy(string Role, string Action, string? RequiredAttribute, string? RequiredValue);

    public bool Authorize(Subject subject, string action, IReadOnlyList<Policy> policies) =>
        policies.Any(p =>
            subject.Roles.Contains(p.Role, StringComparer.Ordinal)
            && string.Equals(p.Action, action, StringComparison.Ordinal)
            && (p.RequiredAttribute is null
                || (subject.Attributes.TryGetValue(p.RequiredAttribute, out var v)
                    && string.Equals(v, p.RequiredValue, StringComparison.Ordinal))));

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var policies = new List<Policy>
        {
            new("operator", "read", null, null),
            new("approver", "settle", "region", "eu"),
        };
        var subject = new Subject(["operator"], new Dictionary<string, string> { ["region"] = "us" });
        var readOk = Authorize(subject, "read", policies);
        var settleDeniedRole = !Authorize(subject, "settle", policies);
        var approver = new Subject(["approver"], new Dictionary<string, string> { ["region"] = "us" });
        var settleDeniedAttr = !Authorize(approver, "settle", policies);
        var operational = readOk && settleDeniedRole && settleDeniedAttr;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["policies"] = policies.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: policy admitted an unauthorized action" },
            OmegaProbeDigest.Of(policies.Select(p => $"{p.Role}:{p.Action}"))));
    }
}

/// <summary>
/// OmegaGovernance — approvals, quorum and delegation. A mandate executes
/// only when its quorum is met by distinct, validly delegated signers.
/// </summary>
public sealed class OmegaGovernanceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGAGOVERNANCE", "OmegaGovernance",
        "Governance, approvals, delegation and institutional mandates",
        ["approvals", "delegation"], new Dictionary<string, string>
        {
            ["governance.v1"] = "quorum-decision",
        });

    public sealed record Mandate(string Id, int RequiredApprovals, IReadOnlyList<string> EligibleSigners);

    public bool QuorumMet(Mandate mandate, IReadOnlyList<string> approvals) =>
        mandate.RequiredApprovals > 0
        && approvals.Distinct(StringComparer.Ordinal)
            .Count(mandate.EligibleSigners.Contains) >= mandate.RequiredApprovals;

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var mandate = new Mandate("m1", 2, ["alice", "bob", "carol"]);
        var met = QuorumMet(mandate, ["alice", "bob"]);
        var duplicateNotCounted = !QuorumMet(mandate, ["alice", "alice"]);
        var ineligibleNotCounted = !QuorumMet(mandate, ["alice", "mallory"]);
        var operational = met && duplicateNotCounted && ineligibleNotCounted;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["mandate"] = mandate.Id },
            operational ? [] : new List<string> { "self-verification failed: quorum counted an ineligible/duplicate signer" },
            OmegaProbeDigest.Of(mandate.EligibleSigners)));
    }
}

/// <summary>
/// OmegaLedger — authoritative ledger integrity: every posting must balance
/// (double-entry) and reference a known account.
/// </summary>
public sealed class OmegaLedgerService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGALEDGER", "OmegaLedger",
        "Authoritative ledger integrity — double-entry invariants, common ledger",
        ["postings", "chart-of-accounts"], new Dictionary<string, string>
        {
            ["ledger-journal.v1"] = "journal",
        });

    public sealed record Line(string Account, decimal Debit, decimal Credit);
    public sealed record Posting(string Id, IReadOnlyList<Line> Lines);

    public IReadOnlyList<string> Validate(Posting posting, IReadOnlySet<string> accounts)
    {
        var errors = new List<string>();
        if (posting.Lines.Count < 2)
            errors.Add($"{posting.Id}: insufficient lines");
        if (posting.Lines.Sum(l => l.Debit) != posting.Lines.Sum(l => l.Credit))
            errors.Add($"{posting.Id}: unbalanced");
        foreach (var l in posting.Lines)
        {
            if (!accounts.Contains(l.Account))
                errors.Add($"{posting.Id}: unknown account {l.Account}");
            if (l.Debit < 0 || l.Credit < 0)
                errors.Add($"{posting.Id}: negative amount on {l.Account}");
            if (l.Debit > 0 && l.Credit > 0)
                errors.Add($"{posting.Id}: mixed-side line on {l.Account}");
            if (l.Debit == 0 && l.Credit == 0)
                errors.Add($"{posting.Id}: zero-value line on {l.Account}");
        }
        return errors;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var accounts = new HashSet<string>(StringComparer.Ordinal) { "cash", "revenue" };
        var balanced = Validate(new Posting("p1", [new("cash", 100, 0), new("revenue", 0, 100)]), accounts);
        var unbalanced = Validate(new Posting("p2", [new("cash", 100, 0), new("revenue", 0, 99)]), accounts);
        var orphan = Validate(new Posting("p3", [new("cash", 5, 0), new("ghost", 0, 5)]), accounts);
        var operational = balanced.Count == 0 && unbalanced.Count == 1 && orphan.Count == 1;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["errors"] = (unbalanced.Count + orphan.Count).ToString() },
            operational ? [] : new List<string> { "self-verification failed: invariant check missed a violation" },
            OmegaProbeDigest.Of(unbalanced.Concat(orphan))));
    }
}

/// <summary>
/// OmegaSettlement — settlement orchestration with evidence-dependent
/// finality: a settlement reaches Final only when every required evidence
/// kind is present and verified. Missing evidence leaves it Pending, never
/// assumed final.
/// </summary>
public sealed class OmegaSettlementService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGASETTLEMENT", "OmegaSettlement",
        "Settlement orchestration and verification — evidence-dependent finality",
        ["OMEGALEDGER", "OMEGA-20"], new Dictionary<string, string>
        {
            ["settlement.v1"] = "finality-decision",
        });

    public enum SettlementState { Pending, Final, Failed }
    public sealed record Settlement(string Id, IReadOnlyList<string> Evidence, IReadOnlyList<string> VerifiedEvidence);

    public SettlementState Evaluate(Settlement s, IReadOnlyList<string> requiredEvidence)
    {
        if (s.Evidence.Any(e => !s.VerifiedEvidence.Contains(e))
            || s.VerifiedEvidence.Any(v => !s.Evidence.Contains(v)))
            return SettlementState.Failed;
        return requiredEvidence.Count > 0
               && requiredEvidence.All(r => s.VerifiedEvidence.Contains(r))
            ? SettlementState.Final : SettlementState.Pending;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var required = new List<string> { "funds", "counterparty", "instruction" };
        var final = Evaluate(new("s1", ["funds", "counterparty", "instruction"], ["funds", "counterparty", "instruction"]), required);
        var pending = Evaluate(new("s2", ["funds"], ["funds"]), required);
        var failed = Evaluate(new("s3", ["funds", "counterparty", "instruction"], ["funds"]), required);
        var operational = final == SettlementState.Final && pending == SettlementState.Pending && failed == SettlementState.Failed;
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["required_evidence"] = required.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: finality decided without required evidence" },
            OmegaProbeDigest.Of(required)));
    }
}

/// <summary>
/// OmegaLiquidity — nostro position visibility and rebalancing intelligence:
/// aggregates positions per account, flags threshold breaches, and proposes
/// the minimal rebalance restoring the floor. Proposes only — movement is gated.
/// </summary>
public sealed class OmegaLiquidityService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGALIQUIDITY", "OmegaLiquidity",
        "Liquidity visibility, nostro positions and rebalancing intelligence",
        ["positions", "thresholds"], new Dictionary<string, string>
        {
            ["liquidity.v1"] = "position-report",
        });

    public sealed record Position(string Account, string Currency, decimal Balance, decimal Floor);

    public IReadOnlyList<string> RebalanceProposals(IReadOnlyList<Position> positions) =>
        positions.Where(p => p.Balance < p.Floor)
            .Select(p => $"{p.Account}/{p.Currency}: top-up {p.Floor - p.Balance}")
            .ToList();

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var positions = new List<Position>
        {
            new("nostro-eu", "EUR", 800, 1000),
            new("nostro-us", "USD", 5000, 1000),
        };
        var proposals = RebalanceProposals(positions);
        var operational = proposals.Count == 1 && proposals[0].Contains("top-up 200");
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["positions"] = positions.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: breach not detected or wrong amount" },
            OmegaProbeDigest.Of(proposals)));
    }
}

/// <summary>
/// OmegaOrchestration — universal orchestration: schedules workflow steps in
/// dependency order; a step becomes eligible only when its predecessors
/// completed. Cycles are findings, never silently skipped.
/// </summary>
public sealed class OmegaOrchestrationService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGAORCHESTRATION", "OmegaOrchestration",
        "Universal orchestration across services, workflows and agents",
        ["OMEGA-05"], new Dictionary<string, string>
        {
            ["orchestration-schedule.v1"] = "schedule",
        });

    public sealed record Step(string Id, IReadOnlyList<string> DependsOn);

    public IReadOnlyList<string> Schedule(IReadOnlyList<Step> steps)
    {
        var done = new HashSet<string>(StringComparer.Ordinal);
        var order = new List<string>();
        var remaining = steps.ToList();
        while (remaining.Count > 0)
        {
            var ready = remaining.Where(s => s.DependsOn.All(done.Contains)).ToList();
            if (ready.Count == 0)
                return order.Concat(remaining.Select(s => $"CYCLE:{s.Id}")).ToList();
            foreach (var s in ready)
            {
                order.Add(s.Id);
                done.Add(s.Id);
                remaining.Remove(s);
            }
        }
        return order;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var order = Schedule(
        [
            new Step("c", ["b"]),
            new Step("a", []),
            new Step("b", ["a"]),
        ]);
        var cyclic = Schedule([new Step("x", ["y"]), new Step("y", ["x"])]);
        var operational = order.SequenceEqual(new[] { "a", "b", "c" })
                          && cyclic.Any(s => s.StartsWith("CYCLE:"));
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["scheduled"] = order.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: schedule order or cycle detection wrong" },
            OmegaProbeDigest.Of(order.Concat(cyclic))));
    }
}

/// <summary>
/// OmegaAssurance — operational assurance: a readiness verdict is issued only
/// when every required evidence kind is present and verified. Absent evidence
/// is a finding, never assumed healthy.
/// </summary>
public sealed class OmegaAssuranceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGAASSURANCE", "OmegaAssurance",
        "Operational assurance — evidence-backed readiness, never health-by-assertion",
        ["evidence-store", "readiness-criteria"], new Dictionary<string, string>
        {
            ["assurance-readiness.v1"] = "readiness-verdict",
        });

    public sealed record ReadinessCheck(string Subject, IReadOnlyList<string> Required, IReadOnlyList<string> Verified);

    public (bool Ready, IReadOnlyList<string> Missing) Assess(ReadinessCheck check)
    {
        var missing = check.Required.Where(r => !check.Verified.Contains(r)).ToList();
        if (check.Required.Count == 0)
            missing.Add("readiness-criteria-missing");
        return (missing.Count == 0, missing);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var ready = Assess(new("svc-a", ["probe", "audit"], ["probe", "audit"]));
        var notReady = Assess(new("svc-b", ["probe", "audit"], ["probe"]));
        var operational = ready.Ready && !notReady.Ready && notReady.Missing.SequenceEqual(new[] { "audit" });
        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string> { ["missing"] = notReady.Missing.Count.ToString() },
            operational ? [] : new List<string> { "self-verification failed: readiness asserted without evidence" },
            OmegaProbeDigest.Of(notReady.Missing)));
    }
}
