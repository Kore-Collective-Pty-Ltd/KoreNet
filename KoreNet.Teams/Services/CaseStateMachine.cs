using Microsoft.Extensions.Logging;
using KoreNet.Common.Constants;
using KoreNet.Common.Enums;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of case state machine.
/// Computes state transitions based on events and determines next actions.
/// </summary>
public sealed class CaseStateMachine : ICaseStateMachine
{
    private readonly ILogger<CaseStateMachine> _logger;

    // Valid state transitions
    private static readonly Dictionary<int, int[]> ValidTransitions = new()
    {
        { (int)TeamsCaseState.Open, new[] { (int)TeamsCaseState.AwaitingTrace, (int)TeamsCaseState.AwaitingApproval, (int)TeamsCaseState.Resolved, (int)TeamsCaseState.Cancelled } },
        { (int)TeamsCaseState.AwaitingTrace, new[] { (int)TeamsCaseState.Open, (int)TeamsCaseState.AwaitingApproval, (int)TeamsCaseState.Resolved, (int)TeamsCaseState.Cancelled } },
        { (int)TeamsCaseState.AwaitingApproval, new[] { (int)TeamsCaseState.Approved, (int)TeamsCaseState.Rejected, (int)TeamsCaseState.Expired, (int)TeamsCaseState.Cancelled } },
        { (int)TeamsCaseState.Approved, new[] { (int)TeamsCaseState.Executing, (int)TeamsCaseState.Expired, (int)TeamsCaseState.Cancelled } },
        { (int)TeamsCaseState.Executing, new[] { (int)TeamsCaseState.Resolved, (int)TeamsCaseState.Open, (int)TeamsCaseState.Cancelled } },
        { (int)TeamsCaseState.Resolved, Array.Empty<int>() },
        { (int)TeamsCaseState.Rejected, new[] { (int)TeamsCaseState.Open, (int)TeamsCaseState.Cancelled } },
        { (int)TeamsCaseState.Expired, new[] { (int)TeamsCaseState.Open, (int)TeamsCaseState.Cancelled } },
        { (int)TeamsCaseState.Cancelled, Array.Empty<int>() }
    };

    public CaseStateMachine(ILogger<CaseStateMachine> logger)
    {
        _logger = logger;
    }

    /// <inheritdoc />
    public StateTransitionResult ProcessEvent(TeamsCaseDto caseDto, KoreNetEventDto eventDto)
    {
        var currentState = caseDto.State;
        var currentStateName = GetStateName(currentState);
        var eventType = eventDto.EventType;

        _logger.LogDebug("Processing event {EventType} for case {CaseId} in state {State}",
            eventType, caseDto.Id, currentStateName);

        // Determine new state based on event type
        var (newState, summary, nextAction, shouldResolve) = DetermineTransition(currentState, eventType, eventDto);

        if (newState == currentState)
        {
            _logger.LogDebug("No state transition for event {EventType} in state {State}", eventType, currentStateName);
            return StateTransitionResult.NoTransition(currentState, currentStateName);
        }

        // Validate transition
        if (!IsValidTransition(currentState, newState))
        {
            _logger.LogWarning("Invalid state transition from {FromState} to {ToState} for event {EventType}",
                currentStateName, GetStateName(newState), eventType);
            return StateTransitionResult.NoTransition(currentState, currentStateName);
        }

        var newStateName = GetStateName(newState);
        _logger.LogInformation("State transition: {FromState} -> {ToState} for case {CaseId}",
            currentStateName, newStateName, caseDto.Id);

        return StateTransitionResult.Transition(
            currentState,
            newState,
            currentStateName,
            newStateName,
            summary,
            nextAction,
            shouldResolve);
    }

    private (int newState, string summary, string nextAction, bool shouldResolve) DetermineTransition(
        int currentState,
        string eventType,
        KoreNetEventDto eventDto)
    {
        return eventType switch
        {
            // Payment state changes
            TeamsConstants.EventTypes.PaymentLimboDetected => currentState switch
            {
                (int)TeamsCaseState.Open => ((int)TeamsCaseState.Open, "Limbo detected", "Run /trace to generate evidence pack", false),
                _ => (currentState, "", "", false)
            },

            TeamsConstants.EventTypes.PaymentStateChanged => HandlePaymentStateChanged(currentState, eventDto),

            // Trace events
            TeamsConstants.EventTypes.TraceRequested => (
                (int)TeamsCaseState.AwaitingTrace,
                "Trace requested",
                "Wait for trace completion",
                false),

            TeamsConstants.EventTypes.TraceCompleted => (
                (int)TeamsCaseState.Open,
                "Trace completed",
                "Review evidence and escalate if needed",
                false),

            // Escalation events
            TeamsConstants.EventTypes.EscalationInitiated => (
                currentState,
                "Escalation initiated",
                "Wait for bank response",
                false),

            TeamsConstants.EventTypes.EscalationPackGenerated => (
                currentState,
                "Escalation pack generated",
                "Route to bank channel",
                false),

            // Approval events
            TeamsConstants.EventTypes.ApprovalRequested => (
                (int)TeamsCaseState.AwaitingApproval,
                "Approval requested",
                "Awaiting Treasury and Compliance approval",
                false),

            TeamsConstants.EventTypes.ApprovalCompleted => (
                (int)TeamsCaseState.Approved,
                "Dual approval completed",
                "Ready for Sentinel execution",
                false),

            TeamsConstants.EventTypes.ApprovalRejected => (
                (int)TeamsCaseState.Rejected,
                "Approval rejected",
                "Review rejection reason and resubmit if appropriate",
                false),

            // Execution events
            TeamsConstants.EventTypes.SentinelExecutionStarted => (
                (int)TeamsCaseState.Executing,
                "Sentinel execution started",
                "Monitor execution progress",
                false),

            TeamsConstants.EventTypes.SentinelExecutionCompleted => (
                (int)TeamsCaseState.Open,
                "Sentinel execution completed",
                "Verify funds visibility",
                false),

            TeamsConstants.EventTypes.SentinelExecutionFailed => (
                (int)TeamsCaseState.Open,
                "Sentinel execution failed",
                "Review error and retry or escalate",
                false),

            // Resolution events
            TeamsConstants.EventTypes.FundsVisible => (
                currentState,
                "Funds now VISIBLE",
                "Verify funds are SPENDABLE",
                false),

            TeamsConstants.EventTypes.FundsSpendable => (
                (int)TeamsCaseState.Resolved,
                "Funds now SPENDABLE",
                "Case resolved",
                true),

            // Case events
            TeamsConstants.EventTypes.CaseResolved => (
                (int)TeamsCaseState.Resolved,
                "Case resolved",
                "No further action required",
                true),

            // Compliance events
            TeamsConstants.EventTypes.ComplianceHoldApplied => (
                currentState,
                "Compliance hold applied",
                "Await compliance review",
                false),

            TeamsConstants.EventTypes.ComplianceHoldReleased => (
                currentState,
                "Compliance hold released",
                "Continue with workflow",
                false),

            // Default
            _ => (currentState, "", "", false)
        };
    }

    private (int newState, string summary, string nextAction, bool shouldResolve) HandlePaymentStateChanged(
        int currentState,
        KoreNetEventDto eventDto)
    {
        var milestone = eventDto.CurrentMilestone?.ToUpperInvariant();

        return milestone switch
        {
            TeamsConstants.PaymentMilestones.Spendable => (
                (int)TeamsCaseState.Resolved,
                "Payment reached SPENDABLE",
                "Case resolved",
                true),

            TeamsConstants.PaymentMilestones.Visible => (
                currentState,
                "Payment reached VISIBLE",
                "Verify SPENDABLE status",
                false),

            TeamsConstants.PaymentMilestones.Credited => (
                currentState,
                "Payment CREDITED",
                "Monitor for POSTED/VISIBLE",
                false),

            TeamsConstants.PaymentMilestones.Posted => (
                currentState,
                "Payment POSTED",
                "Monitor for VISIBLE/SPENDABLE",
                false),

            _ => (currentState, $"Payment state: {milestone}", "Monitor progress", false)
        };
    }

    /// <inheritdoc />
    public IReadOnlyList<int> GetValidTransitions(int currentState)
    {
        return ValidTransitions.TryGetValue(currentState, out var transitions)
            ? transitions
            : Array.Empty<int>();
    }

    /// <inheritdoc />
    public bool IsValidTransition(int fromState, int toState)
    {
        if (fromState == toState)
        {
            return true;
        }

        return ValidTransitions.TryGetValue(fromState, out var validTargets) &&
               validTargets.Contains(toState);
    }

    /// <inheritdoc />
    public string GetStateName(int state)
    {
        return ((TeamsCaseState)state) switch
        {
            TeamsCaseState.Open => "OPEN",
            TeamsCaseState.AwaitingTrace => "AWAITING_TRACE",
            TeamsCaseState.AwaitingApproval => "AWAITING_APPROVAL",
            TeamsCaseState.Approved => "APPROVED",
            TeamsCaseState.Executing => "EXECUTING",
            TeamsCaseState.Resolved => "RESOLVED",
            TeamsCaseState.Rejected => "REJECTED",
            TeamsCaseState.Expired => "EXPIRED",
            TeamsCaseState.Cancelled => "CANCELLED",
            _ => "UNKNOWN"
        };
    }

    /// <inheritdoc />
    public bool ShouldAutoResolve(string milestone)
    {
        return milestone.ToUpperInvariant() == TeamsConstants.PaymentMilestones.Spendable;
    }

    /// <inheritdoc />
    public bool IsLimboDetected(
        IEnumerable<string> presentMilestones,
        IEnumerable<string> missingMilestones)
    {
        var present = presentMilestones.Select(m => m.ToUpperInvariant()).ToHashSet();
        var missing = missingMilestones.Select(m => m.ToUpperInvariant()).ToHashSet();

        // Limbo: RECEIVED or CREDITED present, but POSTED/VISIBLE/SPENDABLE missing
        var hasReceivedOrCredited = present.Contains(TeamsConstants.PaymentMilestones.Received) ||
                                     present.Contains(TeamsConstants.PaymentMilestones.Credited);

        var missingPostVisibleSpendable = missing.Contains(TeamsConstants.PaymentMilestones.Posted) ||
                                           missing.Contains(TeamsConstants.PaymentMilestones.Visible) ||
                                           missing.Contains(TeamsConstants.PaymentMilestones.Spendable);

        return hasReceivedOrCredited && missingPostVisibleSpendable;
    }

    /// <inheritdoc />
    public string GetRecommendedNextAction(int state, string? eventType = null)
    {
        return ((TeamsCaseState)state) switch
        {
            TeamsCaseState.Open => "Run /trace to generate evidence pack",
            TeamsCaseState.AwaitingTrace => "Wait for trace completion",
            TeamsCaseState.AwaitingApproval => "Awaiting Treasury and Compliance approval",
            TeamsCaseState.Approved => "Execute via Sentinel with LICK signature",
            TeamsCaseState.Executing => "Monitor execution progress",
            TeamsCaseState.Resolved => "No further action required",
            TeamsCaseState.Rejected => "Review rejection and resubmit if appropriate",
            TeamsCaseState.Expired => "Resubmit approval request",
            TeamsCaseState.Cancelled => "Case cancelled",
            _ => "Review case status"
        };
    }

    /// <inheritdoc />
    public int ComputeNextState(int currentState, string eventType)
    {
        _logger.LogDebug("Computing next state from {CurrentState} for event {EventType}",
            GetStateName(currentState), eventType);

        // Use the existing DetermineTransition logic but return just the new state
        var dummyEvent = new KoreNetEventDto { EventType = eventType };
        var (newState, _, _, _) = DetermineTransition(currentState, eventType, dummyEvent);

        // Validate the transition is allowed
        if (newState != currentState && !IsValidTransition(currentState, newState))
        {
            _logger.LogWarning("Invalid state transition from {FromState} to {ToState}, returning current state",
                GetStateName(currentState), GetStateName(newState));
            return currentState;
        }

        return newState;
    }
}
