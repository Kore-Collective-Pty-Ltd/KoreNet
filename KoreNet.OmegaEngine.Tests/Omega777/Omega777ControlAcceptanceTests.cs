using System.Security.Cryptography;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Omega777;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public sealed class OmegaSupremeReleaseAuthorityTests
{
    private static (ECDsa key, EcdsaP256SealSigner signer) MakeSigner(string identity = "owner-1")
    {
        var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        return (key, new EcdsaP256SealSigner(key, identity));
    }

    private static ReleaseAuthorityVerifier VerifierFor(params (string identity, ECDsa key)[] keys)
    {
        var map = keys.ToDictionary(k => k.identity,
            k => (ISealSigner)new EcdsaP256SealSigner(k.key, k.identity), StringComparer.OrdinalIgnoreCase);
        return new ReleaseAuthorityVerifier(id => map.TryGetValue(id, out var s) ? s : null, requiredIndependentApprovals: 1);
    }

    private static ScopedReleaseDecision SignedDecision(
        ECDsa ownerKey, string ownerIdentity,
        IReadOnlyList<(ECDsa key, string identity)> approvers,
        string releaseDigest = "digest-R1", string environment = "prod",
        params string[] routes)
    {
        var d = new ScopedReleaseDecision(
            "DEC-1", "Authorise", releaseDigest, environment,
            routes, DateTimeOffset.UtcNow.AddHours(-1), DateTimeOffset.UtcNow.AddHours(1),
            ownerIdentity, "", Array.Empty<ReleaseApproval>());
        var commitment = ScopedReleaseCommitment.Compute(d);
        var ownerSig = Convert.ToHexString(ownerKey.SignHash(commitment, DSASignatureFormat.IeeeP1363FixedFieldConcatenation)).ToLowerInvariant();
        var approvals = approvers.Select(a => new ReleaseApproval(
            a.identity,
            Convert.ToHexString(a.key.SignHash(commitment, DSASignatureFormat.IeeeP1363FixedFieldConcatenation)).ToLowerInvariant())).ToList();
        return d with { OwnerSignature = ownerSig, Approvals = approvals };
    }

    [Fact]
    public void Valid_decision_verifies()
    {
        var (ownerKey, signer) = MakeSigner();
        using var approverKey = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var verifier = VerifierFor(("owner-1", ownerKey), ("approver-1", approverKey));
        var d = SignedDecision(ownerKey, "owner-1", new[] { (approverKey, "approver-1") });
        var r = verifier.Verify(d, "prod", "digest-R1", DateTimeOffset.UtcNow);
        Assert.True(r.Valid, r.Reason);
    }

    [Fact]
    public void Wrong_environment_refused()
    {
        var (ownerKey, _) = MakeSigner();
        using var approverKey = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var verifier = VerifierFor(("owner-1", ownerKey), ("a1", approverKey));
        var d = SignedDecision(ownerKey, "owner-1", new[] { (approverKey, "a1") }, environment: "staging");
        var r = verifier.Verify(d, "prod", "digest-R1", DateTimeOffset.UtcNow);
        Assert.False(r.Valid);
        Assert.Contains("environment", r.Reason);
    }

    [Fact]
    public void Owner_as_only_approver_does_not_count_as_independent()
    {
        var (ownerKey, _) = MakeSigner();
        var verifier = VerifierFor(("owner-1", ownerKey));
        var d = SignedDecision(ownerKey, "owner-1", new[] { (ownerKey, "owner-1") });
        var r = verifier.Verify(d, "prod", "digest-R1", DateTimeOffset.UtcNow);
        Assert.False(r.Valid);
        Assert.Contains("independent", r.Reason);
    }

    [Fact]
    public async Task Activation_refuses_unlisted_route_and_open_findings()
    {
        var (ownerKey, _) = MakeSigner();
        using var approverKey = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var verifier = VerifierFor(("owner-1", ownerKey), ("a1", approverKey));
        var store = new FakeActivationStore();
        var svc = new RouteActivationService(verifier, store, (_, _) => Task.FromResult(false), "prod", "digest-R1");
        var d = SignedDecision(ownerKey, "owner-1", new[] { (approverKey, "a1") }, routes: new[] { "route-A" });

        var bad = await svc.ActivateAsync("route-B", d, DateTimeOffset.UtcNow, default);
        Assert.False(bad.Activated);

        var svc2 = new RouteActivationService(verifier, store, (_, _) => Task.FromResult(true), "prod", "digest-R1");
        var blocked = await svc2.ActivateAsync("route-A", d, DateTimeOffset.UtcNow, default);
        Assert.False(blocked.Activated);
        Assert.Contains("findings", blocked.Reason);

        var ok = await svc.ActivateAsync("route-A", d, DateTimeOffset.UtcNow, default);
        Assert.True(ok.Activated);
        ownerKey.Dispose();
    }

    private sealed class FakeActivationStore : RouteActivationService.IActivationStore
    {
        public Task<bool> IsActiveAsync(string route, CancellationToken ct) => Task.FromResult(false);
        public Task ActivateAsync(string route, string decisionId, DateTimeOffset at, CancellationToken ct) => Task.CompletedTask;
    }
}

public sealed class OmegaSovereignMandateTests
{
    private static InstitutionMandate ActiveMandate(decimal perInstr = 1000m, decimal cumulative = 5000m, int signers = 2) =>
        new("M-1", "INST-1", "Active", DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddDays(30),
            new[] { "route-A" }, new[] { "rail-1" }, new[] { "ZAR" }, perInstr, cumulative, signers, "ZAR");

    private static OutboundInstruction Instr(string id, decimal amount) =>
        new(id, "route-A", $"uetr-{id}", null, amount, "ZAR", "acc-1", ExecutionPath.Api);

    private sealed class FixedSource : IInstitutionMandateSource
    {
        private readonly InstitutionMandate? _m;
        public FixedSource(InstitutionMandate? m) { _m = m; }
        public Task<InstitutionMandate?> GetCurrentMandateAsync(string institutionId, CancellationToken ct) => Task.FromResult(_m);
    }

    private static MandateEnforcer Enforcer(InstitutionMandate m) =>
        new(new FixedSource(m), new InMemoryMandateUsageLedger(_ => m.CumulativeLimit));

    [Fact]
    public async Task No_mandate_refuses()
    {
        var e = new MandateEnforcer(new FixedSource(null), new InMemoryMandateUsageLedger(_ => 0m));
        var r = await e.AuthorizeAsync("INST-1", Instr("i1", 100m), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.False(r.Authorised);
        Assert.Contains("no current mandate", r.Reason);
    }

    [Fact]
    public async Task Valid_instruction_authorised_and_reserved()
    {
        var e = Enforcer(ActiveMandate());
        var r = await e.AuthorizeAsync("INST-1", Instr("i1", 500m), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.True(r.Authorised, r.Reason);
    }

    [Fact]
    public async Task Insufficient_distinct_signers_refused()
    {
        var e = Enforcer(ActiveMandate(signers: 2));
        var r = await e.AuthorizeAsync("INST-1", Instr("i1", 100m), new[] { "s1", "s1" }, DateTimeOffset.UtcNow);
        Assert.False(r.Authorised);
        Assert.Contains("signers", r.Reason);
    }

    [Fact]
    public async Task Per_instruction_limit_enforced()
    {
        var e = Enforcer(ActiveMandate(perInstr: 100m));
        var r = await e.AuthorizeAsync("INST-1", Instr("i1", 101m), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.False(r.Authorised);
        Assert.Contains("per-instruction", r.Reason);
    }

    [Fact]
    public async Task Cumulative_limit_atomic_no_double_reserve()
    {
        var m = ActiveMandate(cumulative: 1000m);
        var e = Enforcer(m);
        await e.AuthorizeAsync("INST-1", Instr("i1", 600m), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        var second = await e.AuthorizeAsync("INST-1", Instr("i2", 600m), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.False(second.Authorised);
        Assert.Contains("cumulative", second.Reason);
        var retrySame = await e.AuthorizeAsync("INST-1", Instr("i1", 600m), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.True(retrySame.Authorised); // idempotent — same instruction doesn't double-reserve
    }

    [Fact]
    public async Task Expired_mandate_refused()
    {
        var m = ActiveMandate() with { ValidTo = DateTimeOffset.UtcNow.AddMinutes(-1) };
        var e = Enforcer(m);
        var r = await e.AuthorizeAsync("INST-1", Instr("i1", 100m), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.False(r.Authorised);
        Assert.Contains("validity", r.Reason);
    }
}

public sealed class OmegaAssuranceRouteMonitorTests
{
    private static RouteApprovalConditions Approved() =>
        new("route-A", "CN=bank-a", "fp:AA:BB", "Active", "healthy");

    private sealed class CapturingSink : ISentinelFindingSink
    {
        public List<RouteFinding> Published { get; } = new();
        public Task PublishAsync(RouteFinding f, CancellationToken ct) { Published.Add(f); return Task.CompletedTask; }
    }

    [Fact]
    public async Task Divergent_certificate_raises_finding_and_suspends()
    {
        var store = new InMemoryRouteFindingStore();
        var sink = new CapturingSink();
        var monitor = new RouteAssuranceMonitor(store, sink);
        var findings = await monitor.ObserveAsync(Approved(),
            new RouteObservation("CN=evil", "fp:AA:BB", "Active", "healthy", "ev:1"),
            DateTimeOffset.UtcNow);
        Assert.Single(findings);
        Assert.Contains("certificate-identity", findings[0].FailedCondition);
        Assert.Equal("ev:1", findings[0].EvidenceRef);
        Assert.Single(sink.Published);
        Assert.True(monitor.IsSuspended("route-A"));
    }

    [Fact]
    public async Task Clean_observation_no_findings()
    {
        var monitor = new RouteAssuranceMonitor(new InMemoryRouteFindingStore(), new CapturingSink());
        var findings = await monitor.ObserveAsync(Approved(),
            new RouteObservation("CN=bank-a", "fp:AA:BB", "Active", "healthy", "ev:1"),
            DateTimeOffset.UtcNow);
        Assert.Empty(findings);
        Assert.False(monitor.IsSuspended("route-A"));
    }

    [Fact]
    public async Task Unsuspend_refused_while_findings_open()
    {
        var store = new InMemoryRouteFindingStore();
        var monitor = new RouteAssuranceMonitor(store, new CapturingSink());
        var findings = await monitor.ObserveMandateAsync(Approved(), "Suspended", "ev:1", DateTimeOffset.UtcNow);
        Assert.Single(findings);
        Assert.False(await monitor.TryUnsuspendAsync("route-A"));
        await store.CloseAsync(findings[0].FindingId, "resolution:ev", default);
        Assert.True(await monitor.TryUnsuspendAsync("route-A"));
    }
}

public sealed class OmegaEternalRecoveryTests
{
    private sealed class FakeTransport : IBankTransport
    {
        private readonly BankTransmissionResult _r;
        public FakeTransport(BankTransmissionResult r) { _r = r; }
        public Task<BankTransmissionResult> TransmitAsync(OutboundInstruction i, CancellationToken ct) => Task.FromResult(_r);
    }

    private sealed class FakeEnquiry : IBankStatusEnquiry
    {
        private readonly BankStatusEnquiryResult _r;
        public FakeEnquiry(BankStatusEnquiryResult r) { _r = r; }
        public Task<BankStatusEnquiryResult> EnquireAsync(string route, string uetr, string? bankReference, CancellationToken ct) => Task.FromResult(_r);
    }

    private sealed class FakeUll : IUllPostingSink
    {
        public int Posts { get; private set; }
        public Task<bool> TryPostAsync(string evidenceId, string instructionId, string uetr, CancellationToken ct)
        { Posts++; return Task.FromResult(Posts == 1); }
    }

    private static OutboundInstruction Instr() =>
        new("i-1", "route-A", "uetr-1", null, 100m, "ZAR", "acc-1", ExecutionPath.Api);

    private static RailRecoveryProfile Profile(bool replay, bool enquiry) => new("route-A", replay, enquiry);

    [Fact]
    public async Task Intent_journaled_before_transmission_unknown_goes_pending()
    {
        var journal = new InMemoryInstructionJournal();
        var d = new RecoverableInstructionDispatcher(journal,
            new FakeTransport(BankTransmissionResult.Unknown("timeout")),
            new FakeEnquiry(BankStatusEnquiryResult.NotFound()),
            _ => Profile(replay: true, enquiry: true));
        var r = await d.DispatchAsync(Instr());
        Assert.Equal(DispatchOutcome.Unknown, r.Outcome);
        var entry = await journal.FindAsync("route-A", "uetr-1");
        Assert.Equal(InstructionState.PendingReconciliation, entry!.State);
        Assert.Equal(1, entry.AttemptCount);
    }

    [Fact]
    public async Task Retry_refused_on_pending_reconciliation()
    {
        var journal = new InMemoryInstructionJournal();
        var d = new RecoverableInstructionDispatcher(journal,
            new FakeTransport(BankTransmissionResult.Unknown("timeout")),
            new FakeEnquiry(BankStatusEnquiryResult.NotFound()),
            _ => Profile(replay: true, enquiry: true));
        await d.DispatchAsync(Instr());
        var retry = await d.RetryAsync(Instr());
        Assert.Equal(DispatchOutcome.AlreadyHandled, retry.Outcome);
        Assert.Contains("never blind retransmission", retry.Detail);
    }

    [Fact]
    public async Task Recovery_reconciles_via_status_enquiry()
    {
        var journal = new InMemoryInstructionJournal();
        var d = new RecoverableInstructionDispatcher(journal,
            new FakeTransport(BankTransmissionResult.Unknown("timeout")),
            new FakeEnquiry(new BankStatusEnquiryResult(true, InstructionState.Transmitted, "bankref-1")),
            _ => Profile(replay: false, enquiry: true));
        await d.DispatchAsync(Instr());
        var r = await d.RecoverAsync("route-A", "uetr-1");
        Assert.Equal(InstructionState.Transmitted, r.Entry.State);
        Assert.Equal("bankref-1", r.Entry.BankReference);
    }

    [Fact]
    public async Task Recovery_stays_pending_without_enquiry_or_safe_replay()
    {
        var journal = new InMemoryInstructionJournal();
        var d = new RecoverableInstructionDispatcher(journal,
            new FakeTransport(BankTransmissionResult.Unknown("timeout")),
            new FakeEnquiry(BankStatusEnquiryResult.NotFound()),
            _ => Profile(replay: false, enquiry: false));
        await d.DispatchAsync(Instr());
        var r = await d.RecoverAsync("route-A", "uetr-1");
        Assert.Equal(DispatchOutcome.Unknown, r.Outcome);
        Assert.Equal(InstructionState.PendingReconciliation, r.Entry.State);
    }

    [Fact]
    public async Task Rtn_evidence_idempotent_and_ull_posted_once()
    {
        var journal = new InMemoryInstructionJournal();
        var ull = new FakeUll();
        var d = new RecoverableInstructionDispatcher(journal,
            new FakeTransport(BankTransmissionResult.Accept("br-1")),
            new FakeEnquiry(BankStatusEnquiryResult.NotFound()),
            _ => Profile(true, true));
        await d.DispatchAsync(Instr());
        var ingestor = new RtnEvidenceIngestor(journal, ull);
        var ev = new RtnEvidenceIngestor.RtnEvidence("ev-1", "i-1", "uetr-1", "route-A", true, "sig:1");
        Assert.True((await ingestor.IngestAsync(ev)).Accepted);
        var again = await ingestor.IngestAsync(ev);
        Assert.True(again.Accepted);
        Assert.Equal(1, ull.Posts);
        var entry = await journal.FindAsync("route-A", "uetr-1");
        Assert.Equal(InstructionState.Reconciled, entry!.State);
    }

    [Fact]
    public async Task Unauthenticated_rtn_evidence_refused()
    {
        var ingestor = new RtnEvidenceIngestor(new InMemoryInstructionJournal(), new FakeUll());
        var r = await ingestor.IngestAsync(new RtnEvidenceIngestor.RtnEvidence("ev-1", "i-1", "u", "r", false, null));
        Assert.False(r.Accepted);
        Assert.Contains("unauthenticated", r.Reason);
    }
}

public sealed class Omega777GateTests
{
    private static OutboundInstruction Instr() =>
        new("i-1", "route-A", "uetr-1", null, 100m, "ZAR", "acc-1", ExecutionPath.Api);

    private sealed class NoopSink : ISentinelFindingSink
    {
        public Task PublishAsync(RouteFinding f, CancellationToken ct) => Task.CompletedTask;
    }

    private sealed class FixedMandate : IInstitutionMandateSource
    {
        public Task<InstitutionMandate?> GetCurrentMandateAsync(string id, CancellationToken ct) =>
            Task.FromResult<InstitutionMandate?>(new InstitutionMandate(
                "M-1", id, "Active", DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddDays(30),
                new[] { "route-A" }, new[] { "rail" }, new[] { "ZAR" }, 1_000_000m, 10_000_000m, 2, "ZAR"));
    }

    private static (ScopedReleaseDecision decision, ReleaseAuthorityVerifier verifier) DecisionAndVerifier()
    {
        var owner = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var appr = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var d = new ScopedReleaseDecision("D-1", "Authorise", "digest-R1", "prod",
            new[] { "route-A" }, DateTimeOffset.UtcNow.AddHours(-1), DateTimeOffset.UtcNow.AddHours(1),
            "owner", "", Array.Empty<ReleaseApproval>());
        var c = ScopedReleaseCommitment.Compute(d);
        d = d with
        {
            OwnerSignature = Convert.ToHexString(owner.SignHash(c, DSASignatureFormat.IeeeP1363FixedFieldConcatenation)).ToLowerInvariant(),
            Approvals = new[] { new ReleaseApproval("appr",
                Convert.ToHexString(appr.SignHash(c, DSASignatureFormat.IeeeP1363FixedFieldConcatenation)).ToLowerInvariant()) },
        };
        var map = new Dictionary<string, ISealSigner>(StringComparer.OrdinalIgnoreCase)
        {
            ["owner"] = new EcdsaP256SealSigner(owner, "owner"),
            ["appr"] = new EcdsaP256SealSigner(appr, "appr"),
        };
        return (d, new ReleaseAuthorityVerifier(id => map.TryGetValue(id, out var s) ? s : null, 1));
    }

    private static Omega777OutboundExecutionGate Gate(
        ScopedReleaseDecision? decision,
        ReleaseAuthorityVerifier verifier,
        RouteAssuranceMonitor monitor,
        IRouteFindingStore findings) =>
        new(new MandateEnforcer(new FixedMandate(), new InMemoryMandateUsageLedger(_ => 10_000_000m)),
            verifier, monitor, findings,
            _ => decision, _ => "INST-1", "prod", "digest-R1");

    [Fact]
    public async Task Clean_path_authorised()
    {
        var (d, v) = DecisionAndVerifier();
        var store = new InMemoryRouteFindingStore();
        var gate = Gate(d, v, new RouteAssuranceMonitor(store, new NoopSink()), store);
        var r = await gate.AuthorizeAsync(Instr(), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.True(r.Authorised, r.Reason);
        Assert.Null(r.FailedControl);
    }

    [Fact]
    public async Task Suspended_route_refused_at_assurance()
    {
        var (d, v) = DecisionAndVerifier();
        var store = new InMemoryRouteFindingStore();
        var monitor = new RouteAssuranceMonitor(store, new NoopSink());
        await monitor.ObserveAsync(
            new RouteApprovalConditions("route-A", "CN=a", "fp:1", "Active", "healthy"),
            new RouteObservation("CN=evil", "fp:1", "Active", "healthy", "ev:1"), DateTimeOffset.UtcNow);
        var gate = Gate(d, v, monitor, store);
        var r = await gate.AuthorizeAsync(Instr(), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.False(r.Authorised);
        Assert.Equal("OmegaAssurance", r.FailedControl);
    }

    [Fact]
    public async Task Missing_release_decision_refused_at_supreme()
    {
        var (_, v) = DecisionAndVerifier();
        var store = new InMemoryRouteFindingStore();
        var gate = Gate(null, v, new RouteAssuranceMonitor(store, new NoopSink()), store);
        var r = await gate.AuthorizeAsync(Instr(), new[] { "s1", "s2" }, DateTimeOffset.UtcNow);
        Assert.False(r.Authorised);
        Assert.Equal("OmegaSupreme", r.FailedControl);
    }

    [Fact]
    public async Task Insufficient_signers_refused_at_sovereign()
    {
        var (d, v) = DecisionAndVerifier();
        var store = new InMemoryRouteFindingStore();
        var gate = Gate(d, v, new RouteAssuranceMonitor(store, new NoopSink()), store);
        var r = await gate.AuthorizeAsync(Instr(), new[] { "s1" }, DateTimeOffset.UtcNow);
        Assert.False(r.Authorised);
        Assert.Equal("OmegaSovereign", r.FailedControl);
    }
}
