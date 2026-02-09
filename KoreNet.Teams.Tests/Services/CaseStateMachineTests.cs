using KoreNet.Common.Enums;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class CaseStateMachineTests
{
    private readonly CaseStateMachine _stateMachine;

    public CaseStateMachineTests()
    {
        _stateMachine = new CaseStateMachine();
    }

    [Fact]
    public void ComputeNextState_OpenToAwaitingTrace_OnTraceRequested()
    {
        var currentState = TeamsCaseState.Open;
        var eventType = "TRACE.REQUESTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal(TeamsCaseState.AwaitingTrace, nextState);
    }

    [Fact]
    public void ComputeNextState_AwaitingTraceToAwaitingApproval_OnApprovalRequested()
    {
        var currentState = TeamsCaseState.AwaitingTrace;
        var eventType = "APPROVAL.REQUESTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal(TeamsCaseState.AwaitingApproval, nextState);
    }

    [Fact]
    public void ComputeNextState_AwaitingApprovalToApproved_OnApprovalCompleted()
    {
        var currentState = TeamsCaseState.AwaitingApproval;
        var eventType = "APPROVAL.COMPLETED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal(TeamsCaseState.Approved, nextState);
    }

    [Fact]
    public void ComputeNextState_AwaitingApprovalToRejected_OnApprovalRejected()
    {
        var currentState = TeamsCaseState.AwaitingApproval;
        var eventType = "APPROVAL.REJECTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal(TeamsCaseState.Rejected, nextState);
    }

    [Fact]
    public void ComputeNextState_ApprovedToExecuting_OnExecutionStarted()
    {
        var currentState = TeamsCaseState.Approved;
        var eventType = "EXECUTION.STARTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal(TeamsCaseState.Executing, nextState);
    }

    [Fact]
    public void ComputeNextState_ExecutingToResolved_OnExecutionCompleted()
    {
        var currentState = TeamsCaseState.Executing;
        var eventType = "EXECUTION.COMPLETED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal(TeamsCaseState.Resolved, nextState);
    }

    [Fact]
    public void ComputeNextState_OpenToOpen_OnLimboDetected()
    {
        var currentState = TeamsCaseState.Open;
        var eventType = "PAYMENT.LIMBO_DETECTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        // Limbo detected on an open case keeps it open
        Assert.Equal(TeamsCaseState.Open, nextState);
    }

    [Fact]
    public void ComputeNextState_AnyStateToResolved_OnPaymentSpendable()
    {
        var states = new[]
        {
            TeamsCaseState.Open,
            TeamsCaseState.AwaitingTrace,
            TeamsCaseState.AwaitingApproval,
            TeamsCaseState.Approved,
            TeamsCaseState.Executing
        };

        foreach (var state in states)
        {
            var nextState = _stateMachine.ComputeNextState(state, "PAYMENT.SPENDABLE");
            Assert.Equal(TeamsCaseState.Resolved, nextState);
        }
    }

    [Fact]
    public void ComputeNextState_ResolvedStaysResolved()
    {
        var currentState = TeamsCaseState.Resolved;
        var eventType = "PAYMENT.LIMBO_DETECTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        // Resolved state is terminal
        Assert.Equal(TeamsCaseState.Resolved, nextState);
    }

    [Fact]
    public void ComputeNextState_RejectedStaysRejected()
    {
        var currentState = TeamsCaseState.Rejected;
        var eventType = "APPROVAL.REQUESTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        // Rejected state is terminal
        Assert.Equal(TeamsCaseState.Rejected, nextState);
    }

    [Fact]
    public void ComputeNextState_UnknownEvent_KeepsCurrentState()
    {
        var currentState = TeamsCaseState.Open;
        var eventType = "UNKNOWN.EVENT";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal(TeamsCaseState.Open, nextState);
    }

    [Fact]
    public void IsTerminalState_Resolved_ReturnsTrue()
    {
        var result = _stateMachine.IsTerminalState(TeamsCaseState.Resolved);
        Assert.True(result);
    }

    [Fact]
    public void IsTerminalState_Rejected_ReturnsTrue()
    {
        var result = _stateMachine.IsTerminalState(TeamsCaseState.Rejected);
        Assert.True(result);
    }

    [Fact]
    public void IsTerminalState_Open_ReturnsFalse()
    {
        var result = _stateMachine.IsTerminalState(TeamsCaseState.Open);
        Assert.False(result);
    }

    [Fact]
    public void IsTerminalState_Executing_ReturnsFalse()
    {
        var result = _stateMachine.IsTerminalState(TeamsCaseState.Executing);
        Assert.False(result);
    }
}
