using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.Extensions.Logging;

namespace Sentinel.Escalation.Module.StateMachine;

/// <summary>
/// Authoritative state machine for Sentinel 6-tier escalation workflow.
/// Enforces monotonic escalation and terminal state rules.
/// </summary>
public sealed class SentinelStateMachine
{
    private readonly ILogger<SentinelStateMachine> _logger;

    /// <summary>
    /// Terminal states - no further transitions allowed from these states.
    /// </summary>
    public static readonly HashSet<SentinelState> TerminalStates = new()
    {
        SentinelState.CLOSED_ACK_RECEIVED,
        SentinelState.CLOSED_WRITTEN_POSITION,
        SentinelState.CLOSED_REMEDIATED,
        SentinelState.ABORTED_ROLLBACK
    };

    /// <summary>
    /// Tier states mapped by tier number.
    /// </summary>
    public static readonly Dictionary<int, SentinelState> TierStates = new()
    {
        { 0, SentinelState.TIER_0_OBSERVATION },
        { 1, SentinelState.TIER_1_TECH_NUDGE },
        { 2, SentinelState.TIER_2_OPS_ESCALATION },
        { 3, SentinelState.TIER_3_COMPLIANCE_NOTICE },
        { 4, SentinelState.TIER_4_EXEC_NOTICE },
        { 5, SentinelState.TIER_5_REGULATORY_READY_DRAFT }
    };

    /// <summary>
    /// Allowed transitions from each state.
    /// </summary>
    private static readonly Dictionary<SentinelState, HashSet<SentinelState>> AllowedTransitions = new()
    {
        // CASE_OPEN can only go to TIER_0_OBSERVATION
        {
            SentinelState.CASE_OPEN, new HashSet<SentinelState>
            {
                SentinelState.TIER_0_OBSERVATION
            }
        },
        // TIER_0 can go to TIER_1, CLOSED_*, ERROR, or ABORTED
        {
            SentinelState.TIER_0_OBSERVATION, new HashSet<SentinelState>
            {
                SentinelState.TIER_1_TECH_NUDGE,
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ERROR_REQUIRES_HUMAN,
                SentinelState.ABORTED_ROLLBACK
            }
        },
        // TIER_1 can go to TIER_2, CLOSED_*, ERROR, or ABORTED
        {
            SentinelState.TIER_1_TECH_NUDGE, new HashSet<SentinelState>
            {
                SentinelState.TIER_2_OPS_ESCALATION,
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ERROR_REQUIRES_HUMAN,
                SentinelState.ABORTED_ROLLBACK
            }
        },
        // TIER_2 can go to TIER_3, CLOSED_*, ERROR, or ABORTED
        {
            SentinelState.TIER_2_OPS_ESCALATION, new HashSet<SentinelState>
            {
                SentinelState.TIER_3_COMPLIANCE_NOTICE,
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ERROR_REQUIRES_HUMAN,
                SentinelState.ABORTED_ROLLBACK
            }
        },
        // TIER_3 can go to TIER_4, CLOSED_*, ERROR, or ABORTED
        {
            SentinelState.TIER_3_COMPLIANCE_NOTICE, new HashSet<SentinelState>
            {
                SentinelState.TIER_4_EXEC_NOTICE,
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ERROR_REQUIRES_HUMAN,
                SentinelState.ABORTED_ROLLBACK
            }
        },
        // TIER_4 can go to TIER_5, CLOSED_*, ERROR, or ABORTED
        {
            SentinelState.TIER_4_EXEC_NOTICE, new HashSet<SentinelState>
            {
                SentinelState.TIER_5_REGULATORY_READY_DRAFT,
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ERROR_REQUIRES_HUMAN,
                SentinelState.ABORTED_ROLLBACK
            }
        },
        // TIER_5 can go to READY_FOR_SUBMISSION (Bryan-only), CLOSED_*, ERROR, or ABORTED
        {
            SentinelState.TIER_5_REGULATORY_READY_DRAFT, new HashSet<SentinelState>
            {
                SentinelState.READY_FOR_SUBMISSION,
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ERROR_REQUIRES_HUMAN,
                SentinelState.ABORTED_ROLLBACK
            }
        },
        // READY_FOR_SUBMISSION can only go to CLOSED_* or ERROR
        {
            SentinelState.READY_FOR_SUBMISSION, new HashSet<SentinelState>
            {
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ERROR_REQUIRES_HUMAN
            }
        },
        // ERROR_REQUIRES_HUMAN can go to any tier, CLOSED_*, or ABORTED (after human intervention)
        {
            SentinelState.ERROR_REQUIRES_HUMAN, new HashSet<SentinelState>
            {
                SentinelState.TIER_0_OBSERVATION,
                SentinelState.TIER_1_TECH_NUDGE,
                SentinelState.TIER_2_OPS_ESCALATION,
                SentinelState.TIER_3_COMPLIANCE_NOTICE,
                SentinelState.TIER_4_EXEC_NOTICE,
                SentinelState.TIER_5_REGULATORY_READY_DRAFT,
                SentinelState.CLOSED_ACK_RECEIVED,
                SentinelState.CLOSED_WRITTEN_POSITION,
                SentinelState.CLOSED_REMEDIATED,
                SentinelState.ABORTED_ROLLBACK
            }
        }
    };

    public SentinelStateMachine(ILogger<SentinelStateMachine> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// Check if a state transition is allowed.
    /// </summary>
    public bool CanTransition(SentinelState fromState, SentinelState toState)
    {
        // Terminal states cannot transition
        if (TerminalStates.Contains(fromState))
        {
            _logger.LogWarning("Cannot transition from terminal state {FromState}", fromState);
            return false;
        }

        // Check if transition is in allowed list
        if (!AllowedTransitions.TryGetValue(fromState, out var allowedTargets))
        {
            _logger.LogWarning("No transitions defined from state {FromState}", fromState);
            return false;
        }

        return allowedTargets.Contains(toState);
    }

    /// <summary>
    /// Validate and execute a state transition.
    /// </summary>
    public StateTransitionResult Transition(SentinelState fromState, SentinelState toState, string reason)
    {
        if (!CanTransition(fromState, toState))
        {
            return StateTransitionResult.Failed(
                $"Invalid transition from {fromState} to {toState}",
                fromState
            );
        }

        _logger.LogInformation(
            "State transition: {FromState} -> {ToState}. Reason: {Reason}",
            fromState, toState, reason
        );

        return StateTransitionResult.Success(toState);
    }

    /// <summary>
    /// Get the state for a given tier number.
    /// </summary>
    public static SentinelState GetStateForTier(int tier)
    {
        if (TierStates.TryGetValue(tier, out var state))
        {
            return state;
        }

        throw new ArgumentOutOfRangeException(nameof(tier), $"Invalid tier number: {tier}. Must be 0-5.");
    }

    /// <summary>
    /// Get the tier number for a given state.
    /// </summary>
    public static int? GetTierForState(SentinelState state)
    {
        foreach (var kvp in TierStates)
        {
            if (kvp.Value == state)
            {
                return kvp.Key;
            }
        }

        return null;
    }

    /// <summary>
    /// Check if a state is a terminal state.
    /// </summary>
    public static bool IsTerminalState(SentinelState state)
    {
        return TerminalStates.Contains(state);
    }

    /// <summary>
    /// Check if a state is a tier state.
    /// </summary>
    public static bool IsTierState(SentinelState state)
    {
        return TierStates.ContainsValue(state);
    }

    /// <summary>
    /// Check if a state is a closed state.
    /// </summary>
    public static bool IsClosedState(SentinelState state)
    {
        return state == SentinelState.CLOSED_ACK_RECEIVED ||
               state == SentinelState.CLOSED_WRITTEN_POSITION ||
               state == SentinelState.CLOSED_REMEDIATED;
    }

    /// <summary>
    /// Get the next tier state for escalation.
    /// </summary>
    public static SentinelState? GetNextTierState(SentinelState currentState)
    {
        var currentTier = GetTierForState(currentState);
        if (currentTier == null || currentTier >= 5)
        {
            return null;
        }

        return GetStateForTier(currentTier.Value + 1);
    }

    /// <summary>
    /// Validate monotonic tier escalation.
    /// </summary>
    public bool ValidateMonotonicEscalation(int currentTier, int targetTier, bool allowRetry)
    {
        // Allow same-tier re-entry only if retry is allowed
        if (targetTier == currentTier)
        {
            return allowRetry;
        }

        // Only allow +1 escalation
        return targetTier == currentTier + 1;
    }
}

/// <summary>
/// Result of a state transition attempt.
/// </summary>
public sealed class StateTransitionResult
{
    public bool IsSuccess { get; private init; }
    public string? ErrorMessage { get; private init; }
    public SentinelState ResultState { get; private init; }

    private StateTransitionResult() { }

    public static StateTransitionResult Success(SentinelState newState)
    {
        return new StateTransitionResult
        {
            IsSuccess = true,
            ResultState = newState
        };
    }

    public static StateTransitionResult Failed(string errorMessage, SentinelState currentState)
    {
        return new StateTransitionResult
        {
            IsSuccess = false,
            ErrorMessage = errorMessage,
            ResultState = currentState
        };
    }
}
