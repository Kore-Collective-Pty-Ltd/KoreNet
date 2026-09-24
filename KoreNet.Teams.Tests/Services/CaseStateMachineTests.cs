using KoreNet.Common.Enums;
using KoreNet.Common.Constants;
using KoreNet.Teams.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class CaseStateMachineTests
{
    private readonly CaseStateMachine _stateMachine;

    public CaseStateMachineTests()
    {
        _stateMachine = new CaseStateMachine(NullLogger<CaseStateMachine>.Instance);
    }

    [Fact]
    public void ComputeNextState_OpenToAwaitingTrace_OnTraceRequested()
    {
        var currentState = (int)TeamsCaseState.Open;
        var eventType = "TRACE.REQUESTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal((int)TeamsCaseState.AwaitingTrace, nextState);
    }

    [Fact]
    public void ComputeNextState_AwaitingTraceToAwaitingApproval_OnApprovalRequested()
    {
        var currentState = (int)TeamsCaseState.AwaitingTrace;
        var eventType = "APPROVAL.REQUESTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal((int)TeamsCaseState.AwaitingApproval, nextState);
    }

    [Fact]
    public void ComputeNextState_AwaitingApprovalToApproved_OnApprovalCompleted()
    {
        var currentState = (int)TeamsCaseState.AwaitingApproval;
        var eventType = "APPROVAL.COMPLETED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal((int)TeamsCaseState.Approved, nextState);
    }

    [Fact]
    public void ComputeNextState_AwaitingApprovalToRejected_OnApprovalRejected()
    {
        var currentState = (int)TeamsCaseState.AwaitingApproval;
        var eventType = "APPROVAL.REJECTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal((int)TeamsCaseState.Rejected, nextState);
    }

    [Fact]
    public void ComputeNextState_ApprovedToExecuting_OnExecutionStarted()
    {
        var currentState = (int)TeamsCaseState.Approved;
        var eventType = TeamsConstants.EventTypes.SentinelExecutionStarted;

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal((int)TeamsCaseState.Executing, nextState);
    }

    [Fact]
    public void ComputeNextState_ExecutingToResolved_OnExecutionCompleted()
    {
        var currentState = (int)TeamsCaseState.Executing;
        var eventType = TeamsConstants.EventTypes.SentinelExecutionCompleted;

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal((int)TeamsCaseState.Open, nextState);
    }

    [Fact]
    public void ComputeNextState_OpenToOpen_OnLimboDetected()
    {
        var currentState = (int)TeamsCaseState.Open;
        var eventType = "PAYMENT.LIMBO_DETECTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        // Limbo detected on an open case keeps it open
        Assert.Equal((int)TeamsCaseState.Open, nextState);
    }

    [Fact]
    public void ComputeNextState_OnFundsSpendable_ResolvesWhenTransitionIsValid()
    {
        var resolves = new[]
        {
            (int)TeamsCaseState.Open,
            (int)TeamsCaseState.AwaitingTrace,
            (int)TeamsCaseState.Executing
        };

        foreach (var state in resolves)
        {
            var nextState = _stateMachine.ComputeNextState(state, TeamsConstants.EventTypes.FundsSpendable);
            Assert.Equal((int)TeamsCaseState.Resolved, nextState);
        }

        // These states do not allow direct transition to RESOLVED in the transition table.
        var staysSame = new[]
        {
            (int)TeamsCaseState.AwaitingApproval,
            (int)TeamsCaseState.Approved
        };

        foreach (var state in staysSame)
        {
            var nextState = _stateMachine.ComputeNextState(state, TeamsConstants.EventTypes.FundsSpendable);
            Assert.Equal(state, nextState);
        }
    }

    [Fact]
    public void ComputeNextState_ResolvedStaysResolved()
    {
        var currentState = (int)TeamsCaseState.Resolved;
        var eventType = "PAYMENT.LIMBO_DETECTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        // Resolved state is terminal
        Assert.Equal((int)TeamsCaseState.Resolved, nextState);
    }

    [Fact]
    public void ComputeNextState_RejectedStaysRejected()
    {
        var currentState = (int)TeamsCaseState.Rejected;
        var eventType = "APPROVAL.REQUESTED";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        // Rejected state is terminal
        Assert.Equal((int)TeamsCaseState.Rejected, nextState);
    }

    [Fact]
    public void ComputeNextState_UnknownEvent_KeepsCurrentState()
    {
        var currentState = (int)TeamsCaseState.Open;
        var eventType = "UNKNOWN.EVENT";

        var nextState = _stateMachine.ComputeNextState(currentState, eventType);

        Assert.Equal((int)TeamsCaseState.Open, nextState);
    }

    [Fact]
    public void GetValidTransitions_Resolved_ReturnsEmpty()
    {
        var result = _stateMachine.GetValidTransitions((int)TeamsCaseState.Resolved);
        Assert.Empty(result);
    }

    [Fact]
    public void GetValidTransitions_Rejected_AllowsReopenAndCancel()
    {
        var result = _stateMachine.GetValidTransitions((int)TeamsCaseState.Rejected);
        Assert.Contains((int)TeamsCaseState.Open, result);
        Assert.Contains((int)TeamsCaseState.Cancelled, result);
    }

    [Fact]
    public void GetValidTransitions_Open_ReturnsNonEmpty()
    {
        var result = _stateMachine.GetValidTransitions((int)TeamsCaseState.Open);
        Assert.NotEmpty(result);
    }

    [Fact]
    public void GetValidTransitions_Executing_ReturnsNonEmpty()
    {
        var result = _stateMachine.GetValidTransitions((int)TeamsCaseState.Executing);
        Assert.NotEmpty(result);
    }
}
