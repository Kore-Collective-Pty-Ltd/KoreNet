namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for the Sentinel state machine.
/// Implements strict finite state transitions per Section A of the specification.
/// </summary>
public interface IStateMachine
{
    /// <summary>
    /// Validates if a state transition is allowed.
    /// </summary>
    /// <param name="fromState">Current state.</param>
    /// <param name="toState">Target state.</param>
    /// <returns>True if transition is valid, false otherwise.</returns>
    bool IsValidTransition(string? fromState, string toState);

    /// <summary>
    /// Gets the valid target states from a given state.
    /// </summary>
    /// <param name="fromState">Current state.</param>
    /// <returns>Collection of valid target states.</returns>
    IReadOnlyCollection<string> GetValidTargetStates(string fromState);

    /// <summary>
    /// Gets the event type that triggers a specific transition.
    /// </summary>
    /// <param name="fromState">Current state.</param>
    /// <param name="toState">Target state.</param>
    /// <returns>Event type that triggers this transition, or null if invalid.</returns>
    string? GetTriggerEventType(string fromState, string toState);

    /// <summary>
    /// Determines the target state for a given event type from the current state.
    /// </summary>
    /// <param name="currentState">Current state.</param>
    /// <param name="eventType">Event type received.</param>
    /// <returns>Target state, or null if no transition defined.</returns>
    string? GetTargetState(string currentState, string eventType);
}

/// <summary>
/// Implementation of the Sentinel state machine with 16 canonical states.
/// </summary>
public class StateMachine : IStateMachine
{
    /// <summary>
    /// Canonical transaction states.
    /// </summary>
    public static class States
    {
        public const string CREATED = "CREATED";
        public const string SENT = "SENT";
        public const string PROVIDER_ACKED = "PROVIDER_ACKED";
        public const string PROVIDER_NACKED = "PROVIDER_NACKED";
        public const string BANK_SIGNAL_PENDING = "BANK_SIGNAL_PENDING";
        public const string BANK_CREDIT_OBSERVED = "BANK_CREDIT_OBSERVED";
        public const string BANK_DEBIT_OBSERVED = "BANK_DEBIT_OBSERVED";
        public const string STATEMENT_CONFIRMED = "STATEMENT_CONFIRMED";
        public const string INTERNAL_POSTED = "INTERNAL_POSTED";
        public const string RECONCILED = "RECONCILED";
        public const string MISMATCH = "MISMATCH";
        public const string ESCALATED = "ESCALATED";
        public const string FROZEN = "FROZEN";
        public const string KILL_SWITCHED = "KILL_SWITCHED";
        public const string RESOLVED = "RESOLVED";
        public const string CLOSED = "CLOSED";
    }

    /// <summary>
    /// Canonical event types.
    /// </summary>
    public static class Events
    {
        public const string TxnSent = "TxnSent";
        public const string ProviderAck = "ProviderAck";
        public const string ProviderNack = "ProviderNack";
        public const string BankCreditObserved = "BankCreditObserved";
        public const string BankDebitObserved = "BankDebitObserved";
        public const string StatementIngested = "StatementIngested";
        public const string StatementConfirmed = "StatementConfirmed";
        public const string InternalPosted = "InternalPosted";
        public const string ReconciliationMatched = "ReconciliationMatched";
        public const string ReconciliationMismatch = "ReconciliationMismatch";
        public const string SlaBreach = "SlaBreach";
        public const string RuleTrigger = "RuleTrigger";
        public const string FreezeApproved = "FreezeApproved";
        public const string FreezeReleased = "FreezeReleased";
        public const string KillSwitchApproved = "KillSwitchApproved";
        public const string KillSwitchReleased = "KillSwitchReleased";
        public const string ResolutionConfirmed = "ResolutionConfirmed";
        public const string CaseClosed = "CaseClosed";
    }

    // State transition rules: FromState -> (EventType -> ToState)
    private static readonly Dictionary<string, Dictionary<string, string>> TransitionRules = new()
    {
        [States.CREATED] = new Dictionary<string, string>
        {
            [Events.TxnSent] = States.SENT
        },
        [States.SENT] = new Dictionary<string, string>
        {
            [Events.ProviderAck] = States.PROVIDER_ACKED,
            [Events.ProviderNack] = States.PROVIDER_NACKED,
            [Events.SlaBreach] = States.ESCALATED
        },
        [States.PROVIDER_ACKED] = new Dictionary<string, string>
        {
            [Events.BankCreditObserved] = States.BANK_CREDIT_OBSERVED,
            [Events.BankDebitObserved] = States.BANK_DEBIT_OBSERVED,
            [Events.SlaBreach] = States.ESCALATED
        },
        [States.PROVIDER_NACKED] = new Dictionary<string, string>
        {
            [Events.RuleTrigger] = States.ESCALATED
        },
        [States.BANK_CREDIT_OBSERVED] = new Dictionary<string, string>
        {
            [Events.StatementConfirmed] = States.STATEMENT_CONFIRMED,
            [Events.SlaBreach] = States.ESCALATED
        },
        [States.BANK_DEBIT_OBSERVED] = new Dictionary<string, string>
        {
            [Events.StatementConfirmed] = States.STATEMENT_CONFIRMED,
            [Events.SlaBreach] = States.ESCALATED
        },
        [States.STATEMENT_CONFIRMED] = new Dictionary<string, string>
        {
            [Events.InternalPosted] = States.INTERNAL_POSTED,
            [Events.SlaBreach] = States.ESCALATED
        },
        [States.INTERNAL_POSTED] = new Dictionary<string, string>
        {
            [Events.ReconciliationMatched] = States.RECONCILED,
            [Events.ReconciliationMismatch] = States.MISMATCH
        },
        [States.RECONCILED] = new Dictionary<string, string>
        {
            [Events.CaseClosed] = States.CLOSED
        },
        [States.MISMATCH] = new Dictionary<string, string>
        {
            [Events.RuleTrigger] = States.ESCALATED,
            [Events.ResolutionConfirmed] = States.RESOLVED
        },
        [States.ESCALATED] = new Dictionary<string, string>
        {
            [Events.ResolutionConfirmed] = States.RESOLVED,
            [Events.FreezeApproved] = States.FROZEN,
            [Events.KillSwitchApproved] = States.KILL_SWITCHED
        },
        [States.FROZEN] = new Dictionary<string, string>
        {
            [Events.FreezeReleased] = States.ESCALATED,
            [Events.KillSwitchApproved] = States.KILL_SWITCHED,
            [Events.ResolutionConfirmed] = States.RESOLVED
        },
        [States.KILL_SWITCHED] = new Dictionary<string, string>
        {
            [Events.KillSwitchReleased] = States.ESCALATED,
            [Events.ResolutionConfirmed] = States.RESOLVED
        },
        [States.RESOLVED] = new Dictionary<string, string>
        {
            [Events.CaseClosed] = States.CLOSED
        },
        [States.CLOSED] = new Dictionary<string, string>()
    };

    // Global transitions that can occur from any state
    private static readonly Dictionary<string, string> GlobalTransitions = new()
    {
        [Events.ReconciliationMismatch] = States.MISMATCH,
        [Events.FreezeApproved] = States.FROZEN,
        [Events.KillSwitchApproved] = States.KILL_SWITCHED
    };

    public bool IsValidTransition(string? fromState, string toState)
    {
        if (string.IsNullOrEmpty(fromState))
        {
            return toState == States.CREATED;
        }

        if (!TransitionRules.TryGetValue(fromState, out var transitions))
        {
            return false;
        }

        // Check if any event leads to the target state
        if (transitions.ContainsValue(toState))
        {
            return true;
        }

        // Check global transitions
        if (GlobalTransitions.ContainsValue(toState))
        {
            return true;
        }

        return false;
    }

    public IReadOnlyCollection<string> GetValidTargetStates(string fromState)
    {
        var targets = new HashSet<string>();

        if (TransitionRules.TryGetValue(fromState, out var transitions))
        {
            foreach (var target in transitions.Values)
            {
                targets.Add(target);
            }
        }

        // Add global transition targets
        foreach (var target in GlobalTransitions.Values)
        {
            targets.Add(target);
        }

        return targets;
    }

    public string? GetTriggerEventType(string fromState, string toState)
    {
        if (TransitionRules.TryGetValue(fromState, out var transitions))
        {
            foreach (var kvp in transitions)
            {
                if (kvp.Value == toState)
                {
                    return kvp.Key;
                }
            }
        }

        // Check global transitions
        foreach (var kvp in GlobalTransitions)
        {
            if (kvp.Value == toState)
            {
                return kvp.Key;
            }
        }

        return null;
    }

    public string? GetTargetState(string currentState, string eventType)
    {
        // Check state-specific transitions first
        if (TransitionRules.TryGetValue(currentState, out var transitions))
        {
            if (transitions.TryGetValue(eventType, out var targetState))
            {
                return targetState;
            }
        }

        // Check global transitions
        if (GlobalTransitions.TryGetValue(eventType, out var globalTarget))
        {
            return globalTarget;
        }

        return null;
    }
}
