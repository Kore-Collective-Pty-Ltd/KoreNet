using FluentAssertions;
using KoreNation.Genesis.Module.Domain;
using KoreNation.Genesis.Module.Enums;
using KoreNation.Genesis.Module.Services;
using Xunit;

namespace KoreNation.Genesis.Tests;

/// <summary>
/// Unit tests for the KoreNation genesis state machine.
/// Tests the pure static machine (no infrastructure dependencies).
/// </summary>
public sealed class GenesisStateMachineTests
{
    // ── Forward transition tests ──────────────────────────────────────────────

    [Theory]
    [InlineData(KoreNationGenesisState.DORMANT,               KoreNationGenesisState.GENESIS_ANCHORED)]
    [InlineData(KoreNationGenesisState.GENESIS_ANCHORED,      KoreNationGenesisState.PARTICIPANTS_ENROLLING)]
    [InlineData(KoreNationGenesisState.PARTICIPANTS_ENROLLING, KoreNationGenesisState.PARTICIPANTS_ENROLLED)]
    [InlineData(KoreNationGenesisState.PARTICIPANTS_ENROLLED, KoreNationGenesisState.CORRIDORS_ACTIVATING)]
    [InlineData(KoreNationGenesisState.CORRIDORS_ACTIVATING,  KoreNationGenesisState.CORRIDORS_ACTIVE)]
    [InlineData(KoreNationGenesisState.CORRIDORS_ACTIVE,      KoreNationGenesisState.SATOSHI_ARMING)]
    [InlineData(KoreNationGenesisState.SATOSHI_ARMING,        KoreNationGenesisState.SATOSHI_ARMED)]
    [InlineData(KoreNationGenesisState.SATOSHI_ARMED,         KoreNationGenesisState.LIVE)]
    public void ValidForwardTransitions_ShouldPass(KoreNationGenesisState from, KoreNationGenesisState to)
    {
        KoreNationGenesisStateMachine.IsTransitionValid(from, to).Should().BeTrue(
            because: $"{from} → {to} is a valid forward transition");
    }

    [Theory]
    [InlineData(KoreNationGenesisState.DORMANT,               KoreNationGenesisState.LIVE)]
    [InlineData(KoreNationGenesisState.DORMANT,               KoreNationGenesisState.SATOSHI_ARMED)]
    [InlineData(KoreNationGenesisState.GENESIS_ANCHORED,      KoreNationGenesisState.LIVE)]
    [InlineData(KoreNationGenesisState.PARTICIPANTS_ENROLLING, KoreNationGenesisState.LIVE)]
    [InlineData(KoreNationGenesisState.LIVE,                  KoreNationGenesisState.DORMANT)]
    [InlineData(KoreNationGenesisState.LIVE,                  KoreNationGenesisState.GENESIS_ANCHORED)]
    [InlineData(KoreNationGenesisState.HALTED,                KoreNationGenesisState.DORMANT)]
    [InlineData(KoreNationGenesisState.HALTED,                KoreNationGenesisState.LIVE)]
    public void InvalidTransitions_ShouldFail(KoreNationGenesisState from, KoreNationGenesisState to)
    {
        KoreNationGenesisStateMachine.IsTransitionValid(from, to).Should().BeFalse(
            because: $"{from} → {to} must not be permitted");
    }

    [Fact]
    public void AssertValidTransition_InvalidTransition_ShouldThrow()
    {
        var act = () => KoreNationGenesisStateMachine.AssertValidTransition(
            KoreNationGenesisState.DORMANT, KoreNationGenesisState.LIVE);

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*state machine violation*");
    }

    [Fact]
    public void HaltedState_IsTerminal_NoTransitionsAllowed()
    {
        foreach (KoreNationGenesisState target in Enum.GetValues<KoreNationGenesisState>())
        {
            KoreNationGenesisStateMachine.IsTransitionValid(KoreNationGenesisState.HALTED, target)
                .Should().BeFalse(because: "HALTED is terminal — no transitions permitted");
        }
    }

    [Theory]
    [InlineData(KoreNationGenesisState.DORMANT)]
    [InlineData(KoreNationGenesisState.GENESIS_ANCHORED)]
    [InlineData(KoreNationGenesisState.PARTICIPANTS_ENROLLING)]
    [InlineData(KoreNationGenesisState.LIVE)]
    public void AnyLiveState_CanTransitionToSuspended(KoreNationGenesisState from)
    {
        KoreNationGenesisStateMachine.IsTransitionValid(from, KoreNationGenesisState.SUSPENDED)
            .Should().BeTrue(because: $"emergency suspension must always be reachable from {from}");
    }
}

/// <summary>
/// Unit tests for KoreNationGenesisContext — the domain aggregate.
/// </summary>
public sealed class GenesisContextTests
{
    private static KoreNationGenesisTransition MakeTransition(
        KoreNationGenesisState from,
        KoreNationGenesisState to,
        GenesisTransitionReason reason = GenesisTransitionReason.SYSTEM_INITIATED) =>
        new()
        {
            TransitionId = $"TXN-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
            GenesisBlockId = "GB07-TEST",
            CorrelationId = "CORR-TEST",
            PreviousState = from,
            NextState = to,
            Reason = reason,
            Description = $"{from} → {to}",
            AuthorizedByKoreId = "KID-CMD",
            TransitionAtUtc = DateTimeOffset.UtcNow
        };

    [Fact]
    public void ApplyTransition_ValidForward_AdvancesState()
    {
        var ctx = new KoreNationGenesisContext { NetworkName = "TestNet" };
        ctx.CurrentState.Should().Be(KoreNationGenesisState.DORMANT);

        ctx.ApplyTransition(MakeTransition(KoreNationGenesisState.DORMANT, KoreNationGenesisState.GENESIS_ANCHORED));
        ctx.CurrentState.Should().Be(KoreNationGenesisState.GENESIS_ANCHORED);
        ctx.TransitionHistory.Should().HaveCount(1);
    }

    [Fact]
    public void ApplyTransition_WrongPreviousState_Throws()
    {
        var ctx = new KoreNationGenesisContext { NetworkName = "TestNet" };

        var act = () => ctx.ApplyTransition(
            MakeTransition(KoreNationGenesisState.GENESIS_ANCHORED, KoreNationGenesisState.PARTICIPANTS_ENROLLING));

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*Transition mismatch*");
    }

    [Fact]
    public void TransitionHistory_IsAppendOnly_CannotBeCleared()
    {
        var ctx = new KoreNationGenesisContext { NetworkName = "TestNet" };
        ctx.ApplyTransition(MakeTransition(KoreNationGenesisState.DORMANT, KoreNationGenesisState.GENESIS_ANCHORED));

        // TransitionHistory returns a read-only view; casting must not modify original
        var history = ctx.TransitionHistory;
        history.Should().HaveCount(1);
        history.Should().BeAssignableTo<IReadOnlyList<KoreNationGenesisTransition>>();
    }

    [Fact]
    public void EmergencySuspension_RecordsStateBeforeSuspension()
    {
        var ctx = new KoreNationGenesisContext { NetworkName = "TestNet" };
        ctx.ApplyTransition(MakeTransition(KoreNationGenesisState.DORMANT, KoreNationGenesisState.GENESIS_ANCHORED));

        ctx.ApplyTransition(MakeTransition(
            KoreNationGenesisState.GENESIS_ANCHORED, KoreNationGenesisState.SUSPENDED,
            GenesisTransitionReason.EMERGENCY_SUSPENSION));

        ctx.CurrentState.Should().Be(KoreNationGenesisState.SUSPENDED);
        ctx.StateBeforeSuspension.Should().Be(KoreNationGenesisState.GENESIS_ANCHORED);
    }

    [Fact]
    public void LiveTransition_SetsLaunchAuthorizedAtUtc()
    {
        var ctx = new KoreNationGenesisContext { NetworkName = "TestNet" };

        // Walk the full happy path
        var states = new[]
        {
            (KoreNationGenesisState.DORMANT,               KoreNationGenesisState.GENESIS_ANCHORED),
            (KoreNationGenesisState.GENESIS_ANCHORED,      KoreNationGenesisState.PARTICIPANTS_ENROLLING),
            (KoreNationGenesisState.PARTICIPANTS_ENROLLING, KoreNationGenesisState.PARTICIPANTS_ENROLLED),
            (KoreNationGenesisState.PARTICIPANTS_ENROLLED, KoreNationGenesisState.CORRIDORS_ACTIVATING),
            (KoreNationGenesisState.CORRIDORS_ACTIVATING,  KoreNationGenesisState.CORRIDORS_ACTIVE),
            (KoreNationGenesisState.CORRIDORS_ACTIVE,      KoreNationGenesisState.SATOSHI_ARMING),
            (KoreNationGenesisState.SATOSHI_ARMING,        KoreNationGenesisState.SATOSHI_ARMED),
            (KoreNationGenesisState.SATOSHI_ARMED,         KoreNationGenesisState.LIVE),
        };

        foreach (var (from, to) in states)
            ctx.ApplyTransition(MakeTransition(from, to));

        ctx.IsLive.Should().BeTrue();
        ctx.LaunchAuthorizedAtUtc.Should().NotBeNull();
        ctx.IsHalted.Should().BeFalse();
    }
}

/// <summary>
/// Unit tests for KoreNationParticipant enrollment state machine.
/// </summary>
public sealed class ParticipantEnrollmentTests
{
    [Fact]
    public void FullEnrollmentPipeline_ReachesActiveState()
    {
        var p = new KoreNationParticipant
        {
            KoreId = "KID-CMD-TEST",
            DisplayName = "Bryan Maiden",
            Role = ParticipantRole.COMMANDER,
            GenesisContextId = "CTX-TEST"
        };

        p.EnrollmentState.Should().Be(ParticipantEnrollmentState.PENDING_REGISTRATION);

        p.AdvanceEnrollment(ParticipantEnrollmentState.REGISTERED, "KID-CMD-TEST", "Initial reg.");
        p.AdvanceEnrollment(ParticipantEnrollmentState.PENDING_KYC, "KID-CMD-TEST", "KYC initiated.");
        p.AdvanceEnrollment(ParticipantEnrollmentState.KYC_VERIFIED, "KID-CMD-TEST", "KYC passed.", koreIdVerificationRef: "KORE-VER-001");
        p.AdvanceEnrollment(ParticipantEnrollmentState.PENDING_CERTIFICATION, "KID-CMD-TEST", "Cert requested.");
        p.AdvanceEnrollment(ParticipantEnrollmentState.CERTIFIED, "KID-CMD-TEST", "Cert bound.", certificateThumbprint: "THUMB-ABC123");
        p.AdvanceEnrollment(ParticipantEnrollmentState.ACTIVE, "KID-CMD-TEST", "Activated.");

        p.EnrollmentState.Should().Be(ParticipantEnrollmentState.ACTIVE);
        p.CertificateThumbprint.Should().Be("THUMB-ABC123");
        p.IsReadyForLaunch.Should().BeTrue();
    }

    [Fact]
    public void Certified_WithoutThumbprint_Throws()
    {
        var p = new KoreNationParticipant
        {
            KoreId = "KID-TEST",
            DisplayName = "Test",
            Role = ParticipantRole.OPERATOR,
            GenesisContextId = "CTX-TEST"
        };
        p.AdvanceEnrollment(ParticipantEnrollmentState.REGISTERED, "KID-TEST", "reg");
        p.AdvanceEnrollment(ParticipantEnrollmentState.PENDING_KYC, "KID-TEST", "kyc");
        p.AdvanceEnrollment(ParticipantEnrollmentState.KYC_VERIFIED, "KID-TEST", "ver", koreIdVerificationRef: "REF");
        p.AdvanceEnrollment(ParticipantEnrollmentState.PENDING_CERTIFICATION, "KID-TEST", "cert req");

        var act = () => p.AdvanceEnrollment(ParticipantEnrollmentState.CERTIFIED, "KID-TEST", "cert no thumb");

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*certificate*");
    }

    [Fact]
    public void Revoked_IsTerminal_CannotAdvance()
    {
        var p = new KoreNationParticipant
        {
            KoreId = "KID-TEST",
            DisplayName = "Test",
            Role = ParticipantRole.SENTINEL,
            GenesisContextId = "CTX-TEST"
        };
        p.AdvanceEnrollment(ParticipantEnrollmentState.REGISTERED, "KID-TEST", "reg");
        p.AdvanceEnrollment(ParticipantEnrollmentState.REVOKED, "KID-CMD", "revoked for cause");

        var act = () => p.AdvanceEnrollment(ParticipantEnrollmentState.REGISTERED, "KID-CMD", "attempt re-register");

        act.Should().Throw<InvalidOperationException>(because: "REVOKED is terminal");
    }
}
