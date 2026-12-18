using FluentAssertions;
using KoreNet.OmegaEngine.Omega777;
using Xunit;
using static KoreNet.OmegaEngine.Tests.Omega777.Omega777Harness;

namespace KoreNet.OmegaEngine.Tests.Omega777;

/// <summary>OmegaAssurance — continuous verification of the conditions each route was approved under.</summary>
public sealed class OmegaAssuranceRouteMonitorTests
{
    private const string WrongCert = "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff";

    [Fact]
    public async Task Certificate_mismatch_blocks_route_A_only_and_late_evidence_for_A_is_still_ingested()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var bank = new RecordingBank();
        var ull = new RecordingUll();
        var dispatcher = h.Dispatcher();
        var ingestor = new RtnEvidenceIngestor(h.Journal, ull, h.Clock);

        (await dispatcher.DispatchAsync(Instruction("TRN-A-SENT", RouteA), bank)).Outcome.Should().Be(DispatchOutcome.Transmitted);

        h.Clock.Advance(TimeSpan.FromMinutes(1));
        var observedAt = h.Clock.Now;
        var outcome = await h.Monitor().ObserveAsync(new RouteObservation(
            RouteA, RouteCondition.CertificateIdentity, WrongCert, observedAt, "tls-handshake-evidence-0001"), "corr-tls");
        outcome.Should().Be(ObservationOutcome.FindingRecorded);

        var newOnA = await dispatcher.DispatchAsync(Instruction("TRN-A-NEW", RouteA), bank);
        var newOnB = await dispatcher.DispatchAsync(Instruction("TRN-B-NEW", RouteB), bank);
        newOnA.Outcome.Should().Be(DispatchOutcome.Blocked);
        newOnA.FailedControl!.Control.Should().Be(Omega777Controls.AssuranceRouteCondition);
        newOnB.Outcome.Should().Be(DispatchOutcome.Transmitted);
        bank.AcceptedByBank.Keys.Should().BeEquivalentTo(["TRN-A-SENT", "TRN-B-NEW"]);

        h.Clock.Advance(TimeSpan.FromMinutes(5));
        var late = await ingestor.IngestAsync(new RtnEvidence(
            "rtn-ack-A-001", "TRN-A-SENT", "BANKREF-TRN-A-SENT", RtnOutcome.Posted, true, "FIRNZAJJ",
            h.Clock.Now, "camt054-A-001", 250_000m, "ZAR"));
        late.Outcome.Should().Be(RtnIngestOutcome.Applied);
        late.Entry!.State.Should().Be(InstructionState.Reconciled);

        var finding = h.Sentinel.Published.Single();
        finding.RouteId.Should().Be(RouteA);
        finding.FailedCondition.Should().Be(RouteCondition.CertificateIdentity);
        finding.ObservedAtUtc.Should().Be(observedAt);
        finding.EvidenceRef.Should().Be("tls-handshake-evidence-0001");
        (await h.Routes.GetAsync(RouteA))!.State.Should().Be(RouteState.Suspended);
        (await h.Routes.GetAsync(RouteB))!.State.Should().Be(RouteState.Active);
    }

    [Fact]
    public async Task Route_A_reactivates_only_after_fresh_evidence_clears_the_finding_and_a_new_scoped_GO()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var monitor = h.Monitor();
        h.Clock.Advance(TimeSpan.FromMinutes(1));
        await monitor.ObserveAsync(new RouteObservation(
            RouteA, RouteCondition.CertificateIdentity, WrongCert, h.Clock.Now, "tls-0001"), "corr");

        var requirements = await monitor.ReactivationRequirementsAsync(RouteA);
        requirements.Should().HaveCount(2);
        requirements[0].Should().Contain("CertificateIdentity").And.Contain(CertA);
        requirements[1].Should().Contain("scoped GO");

        var tooEarly = await h.ActivateAsync(RouteA, h.Decision([RouteA], id: "go-002"));
        tooEarly.Allowed.Should().BeFalse();
        tooEarly.Control.Should().Be(Omega777Controls.AssuranceRouteCondition);

        h.Clock.Advance(TimeSpan.FromMinutes(10));
        (await monitor.ObserveAsync(new RouteObservation(
            RouteA, RouteCondition.CertificateIdentity, CertA, h.Clock.Now, "tls-0002"), "corr"))
            .Should().Be(ObservationOutcome.FindingCleared);
        (await h.Routes.GetAsync(RouteA))!.State.Should().Be(RouteState.Suspended, "clearing never reactivates by itself");

        var noApproval = await h.ActivateAsync(RouteA, h.Decision([RouteA], withApproval: false, id: "go-003"));
        noApproval.Allowed.Should().BeFalse();

        (await h.ActivateAsync(RouteA, h.Decision([RouteA], id: "go-004"))).Allowed.Should().BeTrue();
        var bank = new RecordingBank();
        (await h.Dispatcher().DispatchAsync(Instruction(), bank)).Outcome.Should().Be(DispatchOutcome.Transmitted);
        (await h.Findings.GetAllAsync(RouteA)).Single().ClearingEvidenceRef.Should().Be("tls-0002");
    }

    [Fact]
    public async Task Mandate_revocation_observed_after_release_suspends_the_route()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        h.Mandates.SetStatus("mandate-001", MandateStatus.Revoked);
        var revoked = (await h.Mandates.GetCurrentAsync(Institution)).Single();

        var outcome = await h.Monitor().ObserveMandateAsync(RouteB, revoked, h.Clock.Now, "mandate-registry-v2", "corr");

        outcome.Should().Be(ObservationOutcome.FindingRecorded);
        h.Sentinel.Published.Single().FailedCondition.Should().Be(RouteCondition.MandateStatus);
        (await h.Routes.GetAsync(RouteB))!.State.Should().Be(RouteState.Suspended);
    }

    [Fact]
    public async Task Repeated_failing_observation_does_not_duplicate_the_finding()
    {
        var h = new Omega777Harness();
        await h.ActivateBothRoutesAsync();
        var monitor = h.Monitor();

        await monitor.ObserveAsync(new RouteObservation(RouteA, RouteCondition.CertificateIdentity, WrongCert, h.Clock.Now, "e1"), "c");
        h.Clock.Advance(TimeSpan.FromSeconds(30));
        var again = await monitor.ObserveAsync(new RouteObservation(RouteA, RouteCondition.CertificateIdentity, WrongCert, h.Clock.Now, "e2"), "c");

        again.Should().Be(ObservationOutcome.FindingAlreadyOpen);
        h.Sentinel.Published.Should().HaveCount(1);
    }
}
