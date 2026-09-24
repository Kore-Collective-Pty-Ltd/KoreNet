using System.Text.Json;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;

namespace RailSync.Module.StateMachine
{
    /// <summary>
    /// Rail Sync State Machine - Order-agnostic, convergent state machine.
    /// Accepts events in any order and converges to truth.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IRailSyncStateMachine
    {
        /// <summary>Process an event and determine state transition</summary>
        Task<StateTransitionResult> ProcessEventAsync(
            CanonicalPaymentEntity payment,
            RailSyncEvent syncEvent,
            CancellationToken cancellationToken = default);

        /// <summary>Get valid events for a given state</summary>
        IEnumerable<string> GetValidEventsForState(string currentState);

        /// <summary>Check if a transition is valid</summary>
        bool CanTransition(string currentState, string eventType);

        /// <summary>Get the next state for a given event</summary>
        string? GetNextState(string currentState, string eventType);

        /// <summary>Check if state is terminal</summary>
        bool IsTerminalState(string state);

        /// <summary>Compute the convergent state based on all evidence</summary>
        string ComputeConvergentState(PaymentEvidence evidence);
    }

    /// <summary>Event that triggers state transitions</summary>
    public class RailSyncEvent
    {
        public string EventType { get; set; } = string.Empty;
        public Guid? ExternalEventId { get; set; }
        public string? Source { get; set; }
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object?>? Payload { get; set; }
        public Guid? CorrelationId { get; set; }
    }

    /// <summary>Result of a state transition</summary>
    public class StateTransitionResult
    {
        public bool TransitionOccurred { get; set; }
        public string PreviousState { get; set; } = string.Empty;
        public string NewState { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string? TransitionReason { get; set; }
        public bool BreakCreated { get; set; }
        public Guid? BreakId { get; set; }
        public string? BreakReason { get; set; }
        public DateTime TransitionTime { get; set; }
        public List<string> Warnings { get; set; } = new();
    }

    /// <summary>Evidence collected for a payment</summary>
    public class PaymentEvidence
    {
        public bool HasArtifacts { get; set; }
        public bool HasMatchedPayment { get; set; }
        public bool HasSettlementEvidence { get; set; }
        public bool HasNostroEvidence { get; set; }
        public bool HasGLEvidence { get; set; }
        public bool HasSubledgerEvidence { get; set; }
        public bool HasContradictoryEvidence { get; set; }
        public bool HasDispute { get; set; }
        public int ArtifactCount { get; set; }
        public List<string> EvidenceTypes { get; set; } = new();
    }

    /// <summary>Rail sync event types</summary>
    public static class RailSyncEventTypes
    {
        public const string ARTIFACT_RECEIVED = "ARTIFACT_RECEIVED";
        public const string PAYMENT_MATCHED = "PAYMENT_MATCHED";
        public const string SETTLEMENT_CONFIRMED = "SETTLEMENT_CONFIRMED";
        public const string NOSTRO_CREDIT_RECEIVED = "NOSTRO_CREDIT_RECEIVED";
        public const string NOSTRO_DEBIT_CONFIRMED = "NOSTRO_DEBIT_CONFIRMED";
        public const string GL_POSTED = "GL_POSTED";
        public const string SUBLEDGER_POSTED = "SUBLEDGER_POSTED";
        public const string RECONCILIATION_COMPLETE = "RECONCILIATION_COMPLETE";
        public const string CONTRADICTION_DETECTED = "CONTRADICTION_DETECTED";
        public const string DISPUTE_RAISED = "DISPUTE_RAISED";
        public const string BREAK_CREATED = "BREAK_CREATED";
        public const string REVERSAL_DETECTED = "REVERSAL_DETECTED";
        public const string MANUAL_OVERRIDE = "MANUAL_OVERRIDE";
    }

    /// <summary>Implementation of IRailSyncStateMachine</summary>
    public class RailSyncStateMachine : IRailSyncStateMachine
    {
        private readonly ILogger<RailSyncStateMachine> _logger;
        private readonly Dictionary<(string State, string Event), string> _transitionRules;
        private readonly Dictionary<string, HashSet<string>> _validEventsPerState;

        public RailSyncStateMachine(ILogger<RailSyncStateMachine> logger)
        {
            _logger = logger;
            _transitionRules = BuildTransitionRules();
            _validEventsPerState = BuildValidEventsPerState();
        }

        public async Task<StateTransitionResult> ProcessEventAsync(
            CanonicalPaymentEntity payment,
            RailSyncEvent syncEvent,
            CancellationToken cancellationToken = default)
        {
            var result = new StateTransitionResult
            {
                PreviousState = payment.RailSyncState,
                EventType = syncEvent.EventType,
                TransitionTime = DateTime.UtcNow
            };

            // Check for contradiction/dispute events first (can happen from any state)
            if (syncEvent.EventType == RailSyncEventTypes.CONTRADICTION_DETECTED ||
                syncEvent.EventType == RailSyncEventTypes.DISPUTE_RAISED)
            {
                result.TransitionOccurred = true;
                result.NewState = RailSyncStates.DISPUTED;
                result.TransitionReason = $"Contradiction/dispute detected: {syncEvent.Payload?.GetValueOrDefault("reason")}";
                result.BreakCreated = true;
                result.BreakReason = result.TransitionReason;

                _logger.LogWarning(
                    "Payment {PaymentId} transitioned to DISPUTED from {PreviousState} due to {EventType}",
                    payment.Id,
                    result.PreviousState,
                    syncEvent.EventType);

                await ApplyTransitionAsync(payment, result, cancellationToken);
                return result;
            }

            // Check if transition is valid
            if (!CanTransition(payment.RailSyncState, syncEvent.EventType))
            {
                result.TransitionOccurred = false;
                result.NewState = payment.RailSyncState;
                result.Warnings.Add($"Event {syncEvent.EventType} not valid for state {payment.RailSyncState}");

                _logger.LogDebug(
                    "Event {EventType} ignored for payment {PaymentId} in state {State}",
                    syncEvent.EventType,
                    payment.Id,
                    payment.RailSyncState);

                return result;
            }

            // Get next state
            var nextState = GetNextState(payment.RailSyncState, syncEvent.EventType);
            if (nextState == null)
            {
                result.TransitionOccurred = false;
                result.NewState = payment.RailSyncState;
                return result;
            }

            result.TransitionOccurred = true;
            result.NewState = nextState;
            result.TransitionReason = $"Event {syncEvent.EventType} received";

            _logger.LogInformation(
                "Payment {PaymentId} transitioning from {PreviousState} to {NewState} on event {EventType}",
                payment.Id,
                result.PreviousState,
                result.NewState,
                syncEvent.EventType);

            await ApplyTransitionAsync(payment, result, cancellationToken);
            return result;
        }

        private Task ApplyTransitionAsync(
            CanonicalPaymentEntity payment,
            StateTransitionResult result,
            CancellationToken cancellationToken)
        {
            payment.PreviousRailSyncState = payment.RailSyncState;
            payment.RailSyncState = result.NewState;
            payment.RailSyncStateEnteredAt = result.TransitionTime;
            payment.UpdatedAt = result.TransitionTime;

            return Task.CompletedTask;
        }

        public IEnumerable<string> GetValidEventsForState(string currentState)
        {
            if (_validEventsPerState.TryGetValue(currentState, out var events))
            {
                return events;
            }
            return Enumerable.Empty<string>(); // Production: empty enumerable return
        }

        public bool CanTransition(string currentState, string eventType)
        {
            // Contradiction and dispute can happen from any non-terminal state
            if ((eventType == RailSyncEventTypes.CONTRADICTION_DETECTED ||
                 eventType == RailSyncEventTypes.DISPUTE_RAISED) &&
                !IsTerminalState(currentState))
            {
                return true;
            }

            return _transitionRules.ContainsKey((currentState, eventType));
        }

        public string? GetNextState(string currentState, string eventType)
        {
            if (_transitionRules.TryGetValue((currentState, eventType), out var nextState))
            {
                return nextState;
            }
            return null;
        }

        public bool IsTerminalState(string state)
        {
            return state == RailSyncStates.RECONCILED ||
                   state == RailSyncStates.DISPUTED ||
                   state == RailSyncStates.BROKEN;
        }

        public string ComputeConvergentState(PaymentEvidence evidence)
        {
            // Order-agnostic convergent state computation
            // Returns the highest valid state based on available evidence

            if (evidence.HasContradictoryEvidence || evidence.HasDispute)
            {
                return RailSyncStates.DISPUTED;
            }

            // Check for full reconciliation
            if (evidence.HasMatchedPayment &&
                evidence.HasSettlementEvidence &&
                evidence.HasNostroEvidence &&
                (evidence.HasGLEvidence || evidence.HasSubledgerEvidence))
            {
                return RailSyncStates.RECONCILED;
            }

            // Check for ledger evidence
            if (evidence.HasGLEvidence || evidence.HasSubledgerEvidence)
            {
                return RailSyncStates.LEDGER_EVIDENCE_PRESENT;
            }

            // Check for nostro evidence
            if (evidence.HasNostroEvidence)
            {
                return RailSyncStates.NOSTRO_EVIDENCE_PRESENT;
            }

            // Check for settlement evidence
            if (evidence.HasSettlementEvidence)
            {
                return RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT;
            }

            // Check for matched payment
            if (evidence.HasMatchedPayment)
            {
                return RailSyncStates.MATCHED_TO_PAYMENT;
            }

            // Check for artifacts
            if (evidence.HasArtifacts)
            {
                return RailSyncStates.ARTIFACTS_INGESTED;
            }

            return RailSyncStates.UNSEEN;
        }

        private Dictionary<(string State, string Event), string> BuildTransitionRules()
        {
            return new Dictionary<(string State, string Event), string>
            {
                // From UNSEEN
                { (RailSyncStates.UNSEEN, RailSyncEventTypes.ARTIFACT_RECEIVED), RailSyncStates.ARTIFACTS_INGESTED },
                { (RailSyncStates.UNSEEN, RailSyncEventTypes.PAYMENT_MATCHED), RailSyncStates.MATCHED_TO_PAYMENT },

                // From ARTIFACTS_INGESTED
                { (RailSyncStates.ARTIFACTS_INGESTED, RailSyncEventTypes.ARTIFACT_RECEIVED), RailSyncStates.ARTIFACTS_INGESTED },
                { (RailSyncStates.ARTIFACTS_INGESTED, RailSyncEventTypes.PAYMENT_MATCHED), RailSyncStates.MATCHED_TO_PAYMENT },
                { (RailSyncStates.ARTIFACTS_INGESTED, RailSyncEventTypes.BREAK_CREATED), RailSyncStates.BROKEN },

                // From MATCHED_TO_PAYMENT
                { (RailSyncStates.MATCHED_TO_PAYMENT, RailSyncEventTypes.ARTIFACT_RECEIVED), RailSyncStates.MATCHED_TO_PAYMENT },
                { (RailSyncStates.MATCHED_TO_PAYMENT, RailSyncEventTypes.SETTLEMENT_CONFIRMED), RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT },
                { (RailSyncStates.MATCHED_TO_PAYMENT, RailSyncEventTypes.NOSTRO_CREDIT_RECEIVED), RailSyncStates.NOSTRO_EVIDENCE_PRESENT },
                { (RailSyncStates.MATCHED_TO_PAYMENT, RailSyncEventTypes.NOSTRO_DEBIT_CONFIRMED), RailSyncStates.NOSTRO_EVIDENCE_PRESENT },
                { (RailSyncStates.MATCHED_TO_PAYMENT, RailSyncEventTypes.GL_POSTED), RailSyncStates.LEDGER_EVIDENCE_PRESENT },
                { (RailSyncStates.MATCHED_TO_PAYMENT, RailSyncEventTypes.BREAK_CREATED), RailSyncStates.BROKEN },

                // From SETTLEMENT_EVIDENCE_PRESENT
                { (RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT, RailSyncEventTypes.ARTIFACT_RECEIVED), RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT },
                { (RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT, RailSyncEventTypes.NOSTRO_CREDIT_RECEIVED), RailSyncStates.NOSTRO_EVIDENCE_PRESENT },
                { (RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT, RailSyncEventTypes.NOSTRO_DEBIT_CONFIRMED), RailSyncStates.NOSTRO_EVIDENCE_PRESENT },
                { (RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT, RailSyncEventTypes.GL_POSTED), RailSyncStates.LEDGER_EVIDENCE_PRESENT },
                { (RailSyncStates.SETTLEMENT_EVIDENCE_PRESENT, RailSyncEventTypes.BREAK_CREATED), RailSyncStates.BROKEN },

                // From NOSTRO_EVIDENCE_PRESENT
                { (RailSyncStates.NOSTRO_EVIDENCE_PRESENT, RailSyncEventTypes.ARTIFACT_RECEIVED), RailSyncStates.NOSTRO_EVIDENCE_PRESENT },
                { (RailSyncStates.NOSTRO_EVIDENCE_PRESENT, RailSyncEventTypes.GL_POSTED), RailSyncStates.LEDGER_EVIDENCE_PRESENT },
                { (RailSyncStates.NOSTRO_EVIDENCE_PRESENT, RailSyncEventTypes.SUBLEDGER_POSTED), RailSyncStates.LEDGER_EVIDENCE_PRESENT },
                { (RailSyncStates.NOSTRO_EVIDENCE_PRESENT, RailSyncEventTypes.BREAK_CREATED), RailSyncStates.BROKEN },

                // From LEDGER_EVIDENCE_PRESENT
                { (RailSyncStates.LEDGER_EVIDENCE_PRESENT, RailSyncEventTypes.ARTIFACT_RECEIVED), RailSyncStates.LEDGER_EVIDENCE_PRESENT },
                { (RailSyncStates.LEDGER_EVIDENCE_PRESENT, RailSyncEventTypes.GL_POSTED), RailSyncStates.LEDGER_EVIDENCE_PRESENT },
                { (RailSyncStates.LEDGER_EVIDENCE_PRESENT, RailSyncEventTypes.SUBLEDGER_POSTED), RailSyncStates.LEDGER_EVIDENCE_PRESENT },
                { (RailSyncStates.LEDGER_EVIDENCE_PRESENT, RailSyncEventTypes.RECONCILIATION_COMPLETE), RailSyncStates.RECONCILED },
                { (RailSyncStates.LEDGER_EVIDENCE_PRESENT, RailSyncEventTypes.BREAK_CREATED), RailSyncStates.BROKEN },

                // From RECONCILED (terminal but can be disputed)
                { (RailSyncStates.RECONCILED, RailSyncEventTypes.REVERSAL_DETECTED), RailSyncStates.DISPUTED },

                // From DISPUTED
                { (RailSyncStates.DISPUTED, RailSyncEventTypes.MANUAL_OVERRIDE), RailSyncStates.RECONCILED },
                { (RailSyncStates.DISPUTED, RailSyncEventTypes.BREAK_CREATED), RailSyncStates.BROKEN },

                // From BROKEN
                { (RailSyncStates.BROKEN, RailSyncEventTypes.MANUAL_OVERRIDE), RailSyncStates.MATCHED_TO_PAYMENT }
            };
        }

        private Dictionary<string, HashSet<string>> BuildValidEventsPerState()
        {
            var result = new Dictionary<string, HashSet<string>>();

            foreach (var state in RailSyncStates.AllStates)
            {
                result[state] = new HashSet<string>();
            }

            foreach (var rule in _transitionRules)
            {
                result[rule.Key.State].Add(rule.Key.Event);
            }

            // Add contradiction/dispute to all non-terminal states
            foreach (var state in RailSyncStates.AllStates)
            {
                if (!IsTerminalState(state))
                {
                    result[state].Add(RailSyncEventTypes.CONTRADICTION_DETECTED);
                    result[state].Add(RailSyncEventTypes.DISPUTE_RAISED);
                }
            }

            return result;
        }
    }
}
