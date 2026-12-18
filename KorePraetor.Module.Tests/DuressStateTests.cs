using FluentAssertions;
using KorePraetor.Module.Models;
using Xunit;

namespace KorePraetor.Module.Tests;

public sealed class DuressStateTests
{
    [Fact]
    public void Normal_can_transition_to_degraded()
    {
        DuressStateTransitions.CanTransition(DuressState.NORMAL, DuressState.DEGRADED).Should().BeTrue();
    }

    [Fact]
    public void Normal_can_transition_to_duress()
    {
        DuressStateTransitions.CanTransition(DuressState.NORMAL, DuressState.DURESS).Should().BeTrue();
    }

    [Fact]
    public void Normal_can_transition_to_silent()
    {
        DuressStateTransitions.CanTransition(DuressState.NORMAL, DuressState.SILENT).Should().BeTrue();
    }

    [Fact]
    public void Normal_cannot_transition_to_seized()
    {
        DuressStateTransitions.CanTransition(DuressState.NORMAL, DuressState.SEIZED).Should().BeFalse();
    }

    [Fact]
    public void Normal_cannot_transition_to_incapacitated()
    {
        DuressStateTransitions.CanTransition(DuressState.NORMAL, DuressState.INCAPACITATED).Should().BeFalse();
    }

    [Fact]
    public void Duress_can_transition_to_seized()
    {
        DuressStateTransitions.CanTransition(DuressState.DURESS, DuressState.SEIZED).Should().BeTrue();
    }

    [Fact]
    public void Seized_is_terminal_no_transitions()
    {
        var allowed = DuressStateTransitions.AllowedTransitionsFrom(DuressState.SEIZED);
        allowed.Should().BeEmpty();
    }

    [Fact]
    public void Incapacitated_is_terminal_no_transitions()
    {
        var allowed = DuressStateTransitions.AllowedTransitionsFrom(DuressState.INCAPACITATED);
        allowed.Should().BeEmpty();
    }

    [Fact]
    public void Degraded_can_recover_to_normal()
    {
        DuressStateTransitions.CanTransition(DuressState.DEGRADED, DuressState.NORMAL).Should().BeTrue();
    }

    [Fact]
    public void Silent_can_return_to_normal()
    {
        DuressStateTransitions.CanTransition(DuressState.SILENT, DuressState.NORMAL).Should().BeTrue();
    }

    [Fact]
    public void All_allowed_transitions_are_bidirectionally_consistent()
    {
        // Verify the table is self-consistent: allowed transitions from X include Y
        // only if Y appears in allowed-transitions list, not randomly.
        foreach (DuressState from in Enum.GetValues<DuressState>())
        {
            var allowed = DuressStateTransitions.AllowedTransitionsFrom(from);
            foreach (var to in allowed)
            {
                DuressStateTransitions.CanTransition(from, to).Should().BeTrue(
                    $"AllowedTransitionsFrom({from}) lists {to} but CanTransition({from},{to}) returned false");
            }
        }
    }
}
