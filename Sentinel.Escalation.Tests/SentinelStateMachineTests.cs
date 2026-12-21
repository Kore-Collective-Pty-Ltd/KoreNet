using FluentAssertions;
using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.Extensions.Logging;
using Moq;
using Sentinel.Escalation.Module.StateMachine;
using Xunit;

namespace Sentinel.Escalation.Tests;

public class SentinelStateMachineTests
{
    private readonly SentinelStateMachine _stateMachine;

    public SentinelStateMachineTests()
    {
        var logger = Mock.Of<ILogger<SentinelStateMachine>>();
        _stateMachine = new SentinelStateMachine(logger);
    }

    [Theory]
    [InlineData(SentinelState.CASE_OPEN, SentinelState.TIER_0_OBSERVATION, true)]
    [InlineData(SentinelState.TIER_0_OBSERVATION, SentinelState.TIER_1_TECH_NUDGE, true)]
    [InlineData(SentinelState.TIER_1_TECH_NUDGE, SentinelState.TIER_2_OPS_ESCALATION, true)]
    [InlineData(SentinelState.TIER_2_OPS_ESCALATION, SentinelState.TIER_3_COMPLIANCE_NOTICE, true)]
    [InlineData(SentinelState.TIER_3_COMPLIANCE_NOTICE, SentinelState.TIER_4_EXEC_NOTICE, true)]
    [InlineData(SentinelState.TIER_4_EXEC_NOTICE, SentinelState.TIER_5_REGULATORY_READY_DRAFT, true)]
    [InlineData(SentinelState.TIER_5_REGULATORY_READY_DRAFT, SentinelState.READY_FOR_SUBMISSION, true)]
    public void CanTransition_ValidTransitions_ReturnsTrue(SentinelState from, SentinelState to, bool expected)
    {
        var result = _stateMachine.CanTransition(from, to);
        result.Should().Be(expected);
    }

    [Theory]
    [InlineData(SentinelState.TIER_1_TECH_NUDGE, SentinelState.TIER_0_OBSERVATION)]
    [InlineData(SentinelState.TIER_2_OPS_ESCALATION, SentinelState.TIER_1_TECH_NUDGE)]
    [InlineData(SentinelState.TIER_3_COMPLIANCE_NOTICE, SentinelState.TIER_2_OPS_ESCALATION)]
    [InlineData(SentinelState.TIER_4_EXEC_NOTICE, SentinelState.TIER_3_COMPLIANCE_NOTICE)]
    [InlineData(SentinelState.TIER_5_REGULATORY_READY_DRAFT, SentinelState.TIER_4_EXEC_NOTICE)]
    public void CanTransition_DowngradeTransitions_ReturnsFalse(SentinelState from, SentinelState to)
    {
        var result = _stateMachine.CanTransition(from, to);
        result.Should().BeFalse();
    }

    [Theory]
    [InlineData(SentinelState.TIER_0_OBSERVATION, SentinelState.CLOSED_ACK_RECEIVED, true)]
    [InlineData(SentinelState.TIER_1_TECH_NUDGE, SentinelState.CLOSED_ACK_RECEIVED, true)]
    [InlineData(SentinelState.TIER_2_OPS_ESCALATION, SentinelState.CLOSED_ACK_RECEIVED, true)]
    [InlineData(SentinelState.TIER_3_COMPLIANCE_NOTICE, SentinelState.CLOSED_WRITTEN_POSITION, true)]
    [InlineData(SentinelState.TIER_4_EXEC_NOTICE, SentinelState.CLOSED_REMEDIATED, true)]
    public void CanTransition_ClosureTransitions_ReturnsTrue(SentinelState from, SentinelState to, bool expected)
    {
        var result = _stateMachine.CanTransition(from, to);
        result.Should().Be(expected);
    }

    [Theory]
    [InlineData(SentinelState.TIER_0_OBSERVATION, SentinelState.ERROR_REQUIRES_HUMAN, true)]
    [InlineData(SentinelState.TIER_1_TECH_NUDGE, SentinelState.ERROR_REQUIRES_HUMAN, true)]
    [InlineData(SentinelState.TIER_2_OPS_ESCALATION, SentinelState.ERROR_REQUIRES_HUMAN, true)]
    [InlineData(SentinelState.TIER_3_COMPLIANCE_NOTICE, SentinelState.ERROR_REQUIRES_HUMAN, true)]
    [InlineData(SentinelState.TIER_4_EXEC_NOTICE, SentinelState.ERROR_REQUIRES_HUMAN, true)]
    [InlineData(SentinelState.TIER_5_REGULATORY_READY_DRAFT, SentinelState.ERROR_REQUIRES_HUMAN, true)]
    public void CanTransition_ErrorTransitions_ReturnsTrue(SentinelState from, SentinelState to, bool expected)
    {
        var result = _stateMachine.CanTransition(from, to);
        result.Should().Be(expected);
    }

    [Theory]
    [InlineData(SentinelState.TIER_0_OBSERVATION, SentinelState.ABORTED_ROLLBACK, true)]
    [InlineData(SentinelState.TIER_1_TECH_NUDGE, SentinelState.ABORTED_ROLLBACK, true)]
    [InlineData(SentinelState.TIER_2_OPS_ESCALATION, SentinelState.ABORTED_ROLLBACK, true)]
    [InlineData(SentinelState.TIER_3_COMPLIANCE_NOTICE, SentinelState.ABORTED_ROLLBACK, true)]
    [InlineData(SentinelState.TIER_4_EXEC_NOTICE, SentinelState.ABORTED_ROLLBACK, true)]
    [InlineData(SentinelState.TIER_5_REGULATORY_READY_DRAFT, SentinelState.ABORTED_ROLLBACK, true)]
    public void CanTransition_AbortTransitions_ReturnsTrue(SentinelState from, SentinelState to, bool expected)
    {
        var result = _stateMachine.CanTransition(from, to);
        result.Should().Be(expected);
    }

    [Theory]
    [InlineData(SentinelState.CLOSED_ACK_RECEIVED)]
    [InlineData(SentinelState.CLOSED_WRITTEN_POSITION)]
    [InlineData(SentinelState.CLOSED_REMEDIATED)]
    [InlineData(SentinelState.ABORTED_ROLLBACK)]
    public void IsTerminal_TerminalStates_ReturnsTrue(SentinelState state)
    {
        var result = SentinelStateMachine.IsTerminalState(state);
        result.Should().BeTrue();
    }

    [Theory]
    [InlineData(SentinelState.CASE_OPEN)]
    [InlineData(SentinelState.TIER_0_OBSERVATION)]
    [InlineData(SentinelState.TIER_1_TECH_NUDGE)]
    [InlineData(SentinelState.TIER_2_OPS_ESCALATION)]
    [InlineData(SentinelState.TIER_3_COMPLIANCE_NOTICE)]
    [InlineData(SentinelState.TIER_4_EXEC_NOTICE)]
    [InlineData(SentinelState.TIER_5_REGULATORY_READY_DRAFT)]
    [InlineData(SentinelState.READY_FOR_SUBMISSION)]
    [InlineData(SentinelState.ERROR_REQUIRES_HUMAN)]
    public void IsTerminal_NonTerminalStates_ReturnsFalse(SentinelState state)
    {
        var result = SentinelStateMachine.IsTerminalState(state);
        result.Should().BeFalse();
    }

    [Theory]
    [InlineData(0, SentinelState.TIER_0_OBSERVATION)]
    [InlineData(1, SentinelState.TIER_1_TECH_NUDGE)]
    [InlineData(2, SentinelState.TIER_2_OPS_ESCALATION)]
    [InlineData(3, SentinelState.TIER_3_COMPLIANCE_NOTICE)]
    [InlineData(4, SentinelState.TIER_4_EXEC_NOTICE)]
    [InlineData(5, SentinelState.TIER_5_REGULATORY_READY_DRAFT)]
    public void GetStateForTier_ValidTiers_ReturnsCorrectState(int tier, SentinelState expected)
    {
        var result = SentinelStateMachine.GetStateForTier(tier);
        result.Should().Be(expected);
    }

    [Theory]
    [InlineData(SentinelState.TIER_0_OBSERVATION, 0)]
    [InlineData(SentinelState.TIER_1_TECH_NUDGE, 1)]
    [InlineData(SentinelState.TIER_2_OPS_ESCALATION, 2)]
    [InlineData(SentinelState.TIER_3_COMPLIANCE_NOTICE, 3)]
    [InlineData(SentinelState.TIER_4_EXEC_NOTICE, 4)]
    [InlineData(SentinelState.TIER_5_REGULATORY_READY_DRAFT, 5)]
    public void GetTierForState_ValidStates_ReturnsCorrectTier(SentinelState state, int expected)
    {
        var result = SentinelStateMachine.GetTierForState(state);
        result.Should().Be(expected);
    }

    [Fact]
    public void CanTransition_SkipTier_ReturnsFalse()
    {
        var result = _stateMachine.CanTransition(SentinelState.TIER_0_OBSERVATION, SentinelState.TIER_2_OPS_ESCALATION);
        result.Should().BeFalse();
    }

    [Fact]
    public void CanTransition_FromTerminalState_ReturnsFalse()
    {
        var result = _stateMachine.CanTransition(SentinelState.CLOSED_ACK_RECEIVED, SentinelState.TIER_0_OBSERVATION);
        result.Should().BeFalse();
    }
}
