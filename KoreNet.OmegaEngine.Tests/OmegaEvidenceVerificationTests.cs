using FluentAssertions;
using KoreNet.OmegaEngine.EndState;
using KoreNet.OmegaEngine.Mqsga;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>
/// §3/§36: the evidence verification workflow — independence, permissions,
/// final-state rules, and the MQSGA audit store's immutability.
/// </summary>
public class OmegaEvidenceVerificationTests
{
    private static readonly OmegaEvidenceVerifier Verifier = new();

    private static OmegaEndStateEvidence OperatorEvidence(
        string submitter = "bryan",
        OmegaEvidenceVerification verification = OmegaEvidenceVerification.Asserted) =>
        new("OMEGA-01", true, OmegaImplementationStatus.Complete,
            OmegaAcceptance.None with { FunctionalityImplemented = true }, [], [], [])
        {
            Source = $"operator:{submitter}",
            SubmittedBy = submitter,
            Verification = verification,
        };

    private static async Task<InMemoryEndStateEvidenceStore> StoreWith(
        OmegaEndStateEvidence evidence)
    {
        var store = new InMemoryEndStateEvidenceStore();
        await store.SaveAsync(evidence);
        return store;
    }

    [Fact]
    public async Task Approval_transitions_asserted_to_verified_and_records_the_verifier()
    {
        var store = await StoreWith(OperatorEvidence());
        var result = await Verifier.VerifyAsync(
            store, "OMEGA-01", "auditor-2", ["verify"], approve: true, reason: "checked the deploy logs");

        result.Ok.Should().BeTrue();
        result.Evidence!.Verification.Should().Be(OmegaEvidenceVerification.Verified);
        result.Evidence.VerifiedBy.Should().Be("auditor-2");
        result.Evidence.VerificationReason.Should().Be("checked the deploy logs");
    }

    [Fact]
    public async Task Rejection_records_the_reason_and_the_evidence_stops_counting()
    {
        var store = await StoreWith(OperatorEvidence());
        var result = await Verifier.VerifyAsync(
            store, "OMEGA-01", "auditor-2", ["audit"], approve: false, reason: "no deploy proof");

        result.Ok.Should().BeTrue();
        result.Evidence!.Verification.Should().Be(OmegaEvidenceVerification.Rejected);

        var evaluator = new OmegaOmegaEvaluator();
        var report = evaluator.Evaluate(
            new OmegaCatalogueEntry("OMEGA-01", "T", OmegaTier.Omega20, "s", null, [], []),
            result.Evidence);
        report.State.Should().Be(OmegaEndState.RemediationRequired);
        report.InternalAttainment.Should().Be(OmegaEndState.Incomplete);
    }

    [Fact]
    public async Task The_submitter_cannot_verify_their_own_claim()
    {
        var store = await StoreWith(OperatorEvidence(submitter: "bryan"));
        var result = await Verifier.VerifyAsync(
            store, "OMEGA-01", "bryan", ["verify"], approve: true);

        result.Ok.Should().BeFalse();
        result.Error.Should().Contain("independent");
    }

    [Fact]
    public async Task Verification_requires_a_verify_or_audit_permission()
    {
        var store = await StoreWith(OperatorEvidence());
        var result = await Verifier.VerifyAsync(
            store, "OMEGA-01", "random-user", ["read-only"], approve: true);

        result.Ok.Should().BeFalse();
        result.Error.Should().Contain("permission");
    }

    [Fact]
    public async Task Final_states_cannot_be_reopened()
    {
        var store = await StoreWith(OperatorEvidence(verification: OmegaEvidenceVerification.Verified));
        var result = await Verifier.VerifyAsync(
            store, "OMEGA-01", "auditor-2", ["verify"], approve: false, reason: "changed my mind");

        result.Ok.Should().BeFalse();
        result.Error.Should().Contain("already");
    }

    [Fact]
    public async Task Measured_probe_evidence_needs_no_human_verification()
    {
        var probeEvidence = new OmegaEndStateEvidence(
            "OMEGA-01", true, OmegaImplementationStatus.Complete,
            OmegaAcceptance.None with { FunctionalityImplemented = true }, [], [], [])
        { Source = "probe:OMEGA-01:abc123", Verification = OmegaEvidenceVerification.Verified };

        var store = await StoreWith(probeEvidence);
        var result = await Verifier.VerifyAsync(
            store, "OMEGA-01", "auditor-2", ["verify"], approve: true);

        result.Ok.Should().BeFalse();
    }

    [Fact]
    public async Task Missing_evidence_is_a_clean_error_not_a_null()
    {
        var store = new InMemoryEndStateEvidenceStore();
        var result = await Verifier.VerifyAsync(
            store, "GHOST", "auditor-2", ["verify"], approve: true);

        result.Ok.Should().BeFalse();
        result.Error.Should().Contain("no evidence recorded");
    }

    // ---------- MQSGA audit store ----------

    private static MqsgaAuditReport SealedReport(MqsgaAuditEngine engine, string subject = "OMEGA-01")
    {
        var now = DateTimeOffset.UtcNow;
        return engine.RunAudit(
            MqsgaAuditKind.OnDemand,
            new MqsgaSubject(subject, "owner-1", ["signer-1"]),
            new MqsgaAuditor("independent-auditor", ["audit"]),
            MqsgaGates.All.Select(g => new MqsgaGateResult(g, GateVerdict.Pass, ["ev-" + g], [])).ToList(),
            [], [], now, now);
    }

    [Fact]
    public async Task Audit_store_round_trips_a_sealed_report()
    {
        var engine = new MqsgaAuditEngine();
        var report = SealedReport(engine);
        var store = new InMemoryMqsgaAuditStore();
        store.PersistenceMode.Should().Be("memory-session");

        await store.SaveAsync(report);
        var loaded = await store.GetAsync(report.AuditId);

        loaded.Should().BeEquivalentTo(report);
        engine.VerifySeal(loaded!).Should().BeTrue("the stored report keeps a verifiable seal");
        MqsgaAuditEngine.IsSatisfying(loaded!).Should().BeTrue();
    }

    [Fact]
    public async Task Audit_records_are_immutable()
    {
        var engine = new MqsgaAuditEngine();
        var store = new InMemoryMqsgaAuditStore();
        var saved = SealedReport(engine);
        await store.SaveAsync(saved);

        // Reusing an audit id must be refused — an audit record is written once.
        await store.Invoking(s => s.SaveAsync(SealedReport(engine) with { AuditId = saved.AuditId }))
            .Should().ThrowAsync<InvalidOperationException>();
    }

    [Fact]
    public void IsSatisfying_only_for_complete_all_pass()
    {
        var engine = new MqsgaAuditEngine();
        var now = DateTimeOffset.UtcNow;

        var incomplete = engine.RunAudit(
            MqsgaAuditKind.OnDemand,
            new MqsgaSubject("s", "o", []),
            new MqsgaAuditor("a", ["audit"]),
            [new MqsgaGateResult("BUILD", GateVerdict.Pass, [], [])], // 15 gates NotRun
            [], [], now, now);
        MqsgaAuditEngine.IsSatisfying(incomplete).Should().BeFalse();

        var failed = engine.RunAudit(
            MqsgaAuditKind.OnDemand,
            new MqsgaSubject("s", "o", []),
            new MqsgaAuditor("a", ["audit"]),
            MqsgaGates.All.Select(g => new MqsgaGateResult(g, GateVerdict.Fail, [], [])).ToList(),
            [], [], now, now);
        MqsgaAuditEngine.IsSatisfying(failed).Should().BeFalse();
    }
}
