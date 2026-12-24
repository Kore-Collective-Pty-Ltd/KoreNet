using FluentAssertions;
using KoreNet.OmegaEngine.Omega777;
using Xunit;
using static KoreNet.OmegaEngine.Tests.Omega777.Omega777Harness;

namespace KoreNet.OmegaEngine.Tests.Omega777;

/// <summary>OmegaSupreme — scoped GO/NO-GO bound to release digest, environment and routes.</summary>
public sealed class OmegaSupremeReleaseAuthorityTests
{
    [Fact]
    public async Task Valid_scoped_GO_activates_the_route_and_a_mandated_instruction_transmits()
    {
        var h = new Omega777Harness();
        var bank = new RecordingBank();

        (await h.ActivateAsync(RouteA, h.Decision([RouteA]))).Allowed.Should().BeTrue();
        var result = await h.Dispatcher().DispatchAsync(Instruction(), bank);

        result.Outcome.Should().Be(DispatchOutcome.Transmitted);
        bank.Calls.Should().Be(1);
    }

    [Fact]
    public async Task Changed_digest_refuses_activation_and_invalidates_an_existing_activation()
    {
        var h = new Omega777Harness();

        var foreign = await h.ActivateAsync(RouteA, h.Decision([RouteA], digest: DigestV2));
        foreign.Allowed.Should().BeFalse();
        foreign.Reason.Should().Contain("release digest mismatch");

        (await h.ActivateAsync(RouteA, h.Decision([RouteA]))).Allowed.Should().BeTrue();
        h.UpgradeRuntime(DigestV2);
        var bank = new RecordingBank();
        var result = await h.Dispatcher().DispatchAsync(Instruction(), bank);

        result.Outcome.Should().Be(DispatchOutcome.Blocked);
        result.FailedControl!.Control.Should().Be(Omega777Controls.SupremeReleaseBinding);
        bank.Calls.Should().Be(0);
    }

    [Fact]
    public async Task Missing_independent_approval_refuses_activation()
    {
        var h = new Omega777Harness();

        var ownerOnly = await h.ActivateAsync(RouteA, h.Decision([RouteA], withApproval: false));
        var ownerSelfApproved = await h.ActivateAsync(RouteA, h.Decision([RouteA], approver: h.Owner));

        ownerOnly.Allowed.Should().BeFalse();
        ownerOnly.Reason.Should().Contain("independent approval missing");
        ownerSelfApproved.Allowed.Should().BeFalse("owner authorisation never counts as independent approval");
        (await h.Routes.GetAsync(RouteA)).Should().BeNull();
    }

    [Fact]
    public async Task Partial_GO_leaves_the_excluded_route_blocked()
    {
        var h = new Omega777Harness();
        var partial = h.Decision([RouteA]);
        var bank = new RecordingBank();

        (await h.ActivateAsync(RouteA, partial)).Allowed.Should().BeTrue();
        var excluded = await h.ActivateAsync(RouteB, partial);

        excluded.Allowed.Should().BeFalse();
        excluded.Reason.Should().Contain($"route {RouteB} is excluded");
        var onB = await h.Dispatcher().DispatchAsync(Instruction("TRN-B", RouteB), bank);
        var onA = await h.Dispatcher().DispatchAsync(Instruction("TRN-A", RouteA), bank);

        onB.Outcome.Should().Be(DispatchOutcome.Blocked);
        onB.FailedControl!.Control.Should().Be(Omega777Controls.SupremeRouteActivation);
        onA.Outcome.Should().Be(DispatchOutcome.Transmitted);
        bank.AcceptedByBank.Keys.Should().BeEquivalentTo(["TRN-A"]);
    }

    [Fact]
    public async Task Release_approval_alone_never_grants_permission_to_transmit()
    {
        var h = new Omega777Harness();
        h.Mandates.SetStatus("mandate-001", MandateStatus.Revoked);
        (await h.ActivateAsync(RouteA, h.Decision([RouteA]))).Allowed.Should().BeTrue();
        var bank = new RecordingBank();

        var result = await h.Dispatcher().DispatchAsync(Instruction(), bank);

        result.Outcome.Should().Be(DispatchOutcome.Blocked);
        result.FailedControl!.Control.Should().Be(Omega777Controls.SovereignMandate);
        bank.Calls.Should().Be(0);
    }

    [Fact]
    public async Task Decision_altered_after_signing_fails_verification()
    {
        var h = new Omega777Harness();
        var widened = h.Decision([RouteA]) with { AuthorisedRoutes = [RouteA, RouteB] };

        var result = await h.ActivateAsync(RouteB, widened);

        result.Allowed.Should().BeFalse();
        result.Reason.Should().Contain("owner authorisation");
    }
}
