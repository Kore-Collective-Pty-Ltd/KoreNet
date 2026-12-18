using System.Security.Cryptography;
using System.Text.Json;
using KoreReconcile.Core.Domain;
using Microsoft.Extensions.Logging;

namespace KoreReconcile.Core.StateMachine
{
    /// <summary>
    /// Reconciliation state machine engine with deterministic transitions.
    /// Implements strict state transitions with evidence tracking and SLA enforcement.
    /// </summary>
    public interface IReconcileStateMachine
    {
        StateTransitionResult ProcessEvent(StateTransitionRequest request);
        bool CanTransition(string currentState, string eventType);
        IEnumerable<string> GetValidEventsForState(string state);
        IEnumerable<string> GetPossibleNextStates(string currentState);
        StateTransitionValidation ValidateTransition(string currentState, string eventType);
    }

    public class ReconcileStateMachine : IReconcileStateMachine
    {
        private readonly ILogger<ReconcileStateMachine> _logger;
        private readonly Dictionary<(string State, string Event), StateTransitionRule> _transitionRules;

        public ReconcileStateMachine(ILogger<ReconcileStateMachine> logger)
        {
            _logger = logger;
            _transitionRules = BuildTransitionRules();
        }

        private static string GenerateSecureKoreId(string prefix)
        {
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[8];
            rng.GetBytes(bytes);
            var hex = BitConverter.ToString(bytes).Replace("-", "").ToUpperInvariant();
            return $"KORE-{prefix}-{hex[..8]}-{hex[8..12]}";
        }

        public StateTransitionResult ProcessEvent(StateTransitionRequest request)
        {
            var result = new StateTransitionResult
            {
                TransitionId = GenerateSecureKoreId("TRN"),
                TransactionId = request.TransactionId,
                PreviousState = request.CurrentState,
                EventType = request.EventType,
                ProcessedAt = DateTime.UtcNow
            };

            var validation = ValidateTransition(request.CurrentState, request.EventType);
            if (!validation.IsValid)
            {
                result.Success = false;
                result.NewState = request.CurrentState;
                result.ErrorMessage = validation.ErrorMessage;
                result.ValidationErrors = validation.Errors;
                _logger.LogWarning("State transition rejected: {CurrentState} + {Event} -> {Error}",
                    request.CurrentState, request.EventType, validation.ErrorMessage);
                return result;
            }

            var rule = _transitionRules[(request.CurrentState, request.EventType)];
            result.NewState = rule.TargetState;
            result.Success = true;
            result.TransitionRule = rule;

            if (rule.RequiresEscalation)
            {
                result.EscalationRequired = true;
                result.EscalationTarget = rule.EscalationTarget;
                result.EscalationCategory = rule.EscalationCategory;
                result.EscalationSeverity = rule.EscalationSeverity;
            }

            if (rule.RequiresHold)
            {
                result.HoldRequired = true;
                result.HoldReason = rule.HoldReason;
            }

            result.Evidence = new TransitionEvidence
            {
                EvidenceId = GenerateSecureKoreId("EVD"),
                TransitionId = result.TransitionId,
                EventType = request.EventType,
                EventPayload = request.EventPayload,
                SourceType = request.EvidenceSourceType,
                SourceBank = request.EvidenceSourceBank,
                ObservedAt = request.EventTimestamp ?? DateTime.UtcNow,
                RecordedAt = DateTime.UtcNow
            };

            _logger.LogInformation("State transition completed: {TransactionId} {PreviousState} + {Event} -> {NewState}",
                request.TransactionId, request.CurrentState, request.EventType, result.NewState);

            return result;
        }

        public bool CanTransition(string currentState, string eventType)
        {
            return _transitionRules.ContainsKey((currentState, eventType));
        }

        public IEnumerable<string> GetValidEventsForState(string state)
        {
            return _transitionRules
                .Where(kvp => kvp.Key.State == state)
                .Select(kvp => kvp.Key.Event)
                .Distinct();
        }

        public IEnumerable<string> GetPossibleNextStates(string currentState)
        {
            return _transitionRules
                .Where(kvp => kvp.Key.State == currentState)
                .Select(kvp => kvp.Value.TargetState)
                .Distinct();
        }

        public StateTransitionValidation ValidateTransition(string currentState, string eventType)
        {
            var validation = new StateTransitionValidation
            {
                CurrentState = currentState,
                EventType = eventType,
                ValidatedAt = DateTime.UtcNow
            };

            if (!ReconcileStates.IsValidState(currentState))
            {
                validation.IsValid = false;
                validation.ErrorMessage = $"Invalid current state: {currentState}";
                validation.Errors.Add($"State '{currentState}' is not a valid reconciliation state");
                return validation;
            }

            if (!ReconcileEvents.IsValidEvent(eventType))
            {
                validation.IsValid = false;
                validation.ErrorMessage = $"Invalid event type: {eventType}";
                validation.Errors.Add($"Event '{eventType}' is not a valid reconciliation event");
                return validation;
            }

            if (ReconcileStates.IsClosedState(currentState))
            {
                validation.IsValid = false;
                validation.ErrorMessage = $"Cannot transition from closed state: {currentState}";
                validation.Errors.Add($"State '{currentState}' is a terminal state and cannot be transitioned from");
                return validation;
            }

            if (!_transitionRules.ContainsKey((currentState, eventType)))
            {
                validation.IsValid = false;
                validation.ErrorMessage = $"No valid transition from {currentState} with event {eventType}";
                validation.Errors.Add($"Transition from '{currentState}' with event '{eventType}' is not defined");
                var validEvents = GetValidEventsForState(currentState).ToList();
                if (validEvents.Any())
                {
                    validation.Errors.Add($"Valid events for state '{currentState}': {string.Join(", ", validEvents)}");
                }
                return validation;
            }

            validation.IsValid = true;
            validation.TargetState = _transitionRules[(currentState, eventType)].TargetState;
            return validation;
        }

        private Dictionary<(string State, string Event), StateTransitionRule> BuildTransitionRules()
        {
            var rules = new Dictionary<(string State, string Event), StateTransitionRule>();

            // NEW state transitions
            AddRule(rules, ReconcileStates.NEW, ReconcileEvents.INGESTED, ReconcileStates.NEW);
            AddRule(rules, ReconcileStates.NEW, ReconcileEvents.ACK_OBSERVED, ReconcileStates.ACK_RECEIVED);
            AddRule(rules, ReconcileStates.NEW, ReconcileEvents.DEBIT_OBSERVED, ReconcileStates.DEBIT_CONFIRMED);
            AddRule(rules, ReconcileStates.NEW, ReconcileEvents.DUPLICATE_SUSPECTED, ReconcileStates.HOLD_POSSIBLE_DUPLICATE,
                requiresHold: true, holdReason: "Potential duplicate transaction detected");
            AddRule(rules, ReconcileStates.NEW, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            // ACK_RECEIVED state transitions
            AddRule(rules, ReconcileStates.ACK_RECEIVED, ReconcileEvents.DEBIT_OBSERVED, ReconcileStates.DEBIT_CONFIRMED);
            AddRule(rules, ReconcileStates.ACK_RECEIVED, ReconcileEvents.TIMEOUT_BREACHED, ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED,
                requiresHold: true, holdReason: "ACK received but nostro debit not observed within SLA",
                requiresEscalation: true, escalationTarget: EscalationTarget.Sender,
                escalationCategory: IncidentCategories.NOSTRO_NOT_RELEASED, escalationSeverity: IncidentSeverity.High);
            AddRule(rules, ReconcileStates.ACK_RECEIVED, ReconcileEvents.MISMATCH_DETECTED, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED,
                requiresHold: true, holdReason: "UETR mismatch or truncation detected",
                requiresEscalation: true, escalationTarget: EscalationTarget.Sender,
                escalationCategory: IncidentCategories.UETR_MISMATCH, escalationSeverity: IncidentSeverity.High);
            AddRule(rules, ReconcileStates.ACK_RECEIVED, ReconcileEvents.DUPLICATE_SUSPECTED, ReconcileStates.HOLD_POSSIBLE_DUPLICATE,
                requiresHold: true, holdReason: "Potential duplicate transaction detected");
            AddRule(rules, ReconcileStates.ACK_RECEIVED, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            // DEBIT_CONFIRMED state transitions
            AddRule(rules, ReconcileStates.DEBIT_CONFIRMED, ReconcileEvents.GPI_OBSERVED, ReconcileStates.CORRESPONDENT_IN_FLIGHT);
            AddRule(rules, ReconcileStates.DEBIT_CONFIRMED, ReconcileEvents.INBOUND_OBSERVED, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE);
            AddRule(rules, ReconcileStates.DEBIT_CONFIRMED, ReconcileEvents.TIMEOUT_BREACHED, ReconcileStates.HOLD_CORRESPONDENT_RECON,
                requiresHold: true, holdReason: "Debit confirmed but correspondent leg not visible within SLA",
                requiresEscalation: true, escalationTarget: EscalationTarget.Correspondent,
                escalationCategory: IncidentCategories.CORRESPONDENT_HOLD, escalationSeverity: IncidentSeverity.High);
            AddRule(rules, ReconcileStates.DEBIT_CONFIRMED, ReconcileEvents.MISMATCH_DETECTED, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED,
                requiresHold: true, holdReason: "UETR mismatch detected on gpi leg",
                requiresEscalation: true, escalationTarget: EscalationTarget.Sender,
                escalationCategory: IncidentCategories.UETR_MISMATCH, escalationSeverity: IncidentSeverity.High);
            AddRule(rules, ReconcileStates.DEBIT_CONFIRMED, ReconcileEvents.DUPLICATE_SUSPECTED, ReconcileStates.HOLD_POSSIBLE_DUPLICATE,
                requiresHold: true, holdReason: "Potential duplicate transaction detected");

            // CORRESPONDENT_IN_FLIGHT state transitions
            AddRule(rules, ReconcileStates.CORRESPONDENT_IN_FLIGHT, ReconcileEvents.INBOUND_OBSERVED, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE);
            AddRule(rules, ReconcileStates.CORRESPONDENT_IN_FLIGHT, ReconcileEvents.TIMEOUT_BREACHED, ReconcileStates.HOLD_CORRESPONDENT_RECON,
                requiresHold: true, holdReason: "Correspondent leg in flight but beneficiary inbound not visible within SLA",
                requiresEscalation: true, escalationTarget: EscalationTarget.Correspondent,
                escalationCategory: IncidentCategories.CORRESPONDENT_HOLD, escalationSeverity: IncidentSeverity.High);
            AddRule(rules, ReconcileStates.CORRESPONDENT_IN_FLIGHT, ReconcileEvents.MISMATCH_DETECTED, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED,
                requiresHold: true, holdReason: "UETR mismatch detected on correspondent leg",
                requiresEscalation: true, escalationTarget: EscalationTarget.Correspondent,
                escalationCategory: IncidentCategories.UETR_MISMATCH, escalationSeverity: IncidentSeverity.High);

            // BENEFICIARY_INBOUND_VISIBLE state transitions
            AddRule(rules, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE, ReconcileEvents.CREDIT_OBSERVED, ReconcileStates.CREDIT_POSTED);
            AddRule(rules, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE, ReconcileEvents.TIMEOUT_BREACHED, ReconcileStates.ESCALATED_TO_BENEFICIARY,
                requiresEscalation: true, escalationTarget: EscalationTarget.Beneficiary,
                escalationCategory: IncidentCategories.BENEFICIARY_NOT_CREDITED, escalationSeverity: IncidentSeverity.High);
            AddRule(rules, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE, ReconcileEvents.MISMATCH_DETECTED, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED,
                requiresHold: true, holdReason: "UETR mismatch detected on beneficiary leg",
                requiresEscalation: true, escalationTarget: EscalationTarget.Beneficiary,
                escalationCategory: IncidentCategories.UETR_MISMATCH, escalationSeverity: IncidentSeverity.High);

            // CREDIT_POSTED state transitions
            AddRule(rules, ReconcileStates.CREDIT_POSTED, ReconcileEvents.RESOLUTION_CONFIRMED, ReconcileStates.SETTLED_FINAL);

            // HOLD state transitions
            AddRule(rules, ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED, ReconcileEvents.ESCALATION_SENT, ReconcileStates.ESCALATED_TO_SENDER);
            AddRule(rules, ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED, ReconcileEvents.DEBIT_OBSERVED, ReconcileStates.DEBIT_CONFIRMED);
            AddRule(rules, ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED, ReconcileEvents.MANUAL_OVERRIDE, ReconcileStates.DEBIT_CONFIRMED);
            AddRule(rules, ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            AddRule(rules, ReconcileStates.HOLD_CORRESPONDENT_RECON, ReconcileEvents.ESCALATION_SENT, ReconcileStates.ESCALATED_TO_CORRESPONDENT);
            AddRule(rules, ReconcileStates.HOLD_CORRESPONDENT_RECON, ReconcileEvents.INBOUND_OBSERVED, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE);
            AddRule(rules, ReconcileStates.HOLD_CORRESPONDENT_RECON, ReconcileEvents.MANUAL_OVERRIDE, ReconcileStates.CORRESPONDENT_IN_FLIGHT);
            AddRule(rules, ReconcileStates.HOLD_CORRESPONDENT_RECON, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            AddRule(rules, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED, ReconcileEvents.ESCALATION_SENT, ReconcileStates.ESCALATED_TO_SENDER);
            AddRule(rules, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED, ReconcileEvents.MANUAL_OVERRIDE, ReconcileStates.DEBIT_CONFIRMED);
            AddRule(rules, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED, ReconcileEvents.RESOLUTION_CONFIRMED, ReconcileStates.CLOSED_RESOLVED);
            AddRule(rules, ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            AddRule(rules, ReconcileStates.HOLD_POSSIBLE_DUPLICATE, ReconcileEvents.MANUAL_OVERRIDE, ReconcileStates.NEW);
            AddRule(rules, ReconcileStates.HOLD_POSSIBLE_DUPLICATE, ReconcileEvents.DUPLICATE_CONFIRMED, ReconcileStates.CLOSED_DUPLICATE_CONFIRMED);
            AddRule(rules, ReconcileStates.HOLD_POSSIBLE_DUPLICATE, ReconcileEvents.RESOLUTION_CONFIRMED, ReconcileStates.CLOSED_RESOLVED);

            // ESCALATED state transitions
            AddRule(rules, ReconcileStates.ESCALATED_TO_SENDER, ReconcileEvents.ESCALATION_ACKNOWLEDGED, ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED);
            AddRule(rules, ReconcileStates.ESCALATED_TO_SENDER, ReconcileEvents.DEBIT_OBSERVED, ReconcileStates.DEBIT_CONFIRMED);
            AddRule(rules, ReconcileStates.ESCALATED_TO_SENDER, ReconcileEvents.RESOLUTION_CONFIRMED, ReconcileStates.CLOSED_RESOLVED);
            AddRule(rules, ReconcileStates.ESCALATED_TO_SENDER, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            AddRule(rules, ReconcileStates.ESCALATED_TO_CORRESPONDENT, ReconcileEvents.ESCALATION_ACKNOWLEDGED, ReconcileStates.HOLD_CORRESPONDENT_RECON);
            AddRule(rules, ReconcileStates.ESCALATED_TO_CORRESPONDENT, ReconcileEvents.INBOUND_OBSERVED, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE);
            AddRule(rules, ReconcileStates.ESCALATED_TO_CORRESPONDENT, ReconcileEvents.RESOLUTION_CONFIRMED, ReconcileStates.CLOSED_RESOLVED);
            AddRule(rules, ReconcileStates.ESCALATED_TO_CORRESPONDENT, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            AddRule(rules, ReconcileStates.ESCALATED_TO_BENEFICIARY, ReconcileEvents.ESCALATION_ACKNOWLEDGED, ReconcileStates.BENEFICIARY_INBOUND_VISIBLE);
            AddRule(rules, ReconcileStates.ESCALATED_TO_BENEFICIARY, ReconcileEvents.CREDIT_OBSERVED, ReconcileStates.CREDIT_POSTED);
            AddRule(rules, ReconcileStates.ESCALATED_TO_BENEFICIARY, ReconcileEvents.RESOLUTION_CONFIRMED, ReconcileStates.CLOSED_RESOLVED);
            AddRule(rules, ReconcileStates.ESCALATED_TO_BENEFICIARY, ReconcileEvents.CANCELLATION_REQUESTED, ReconcileStates.CLOSED_CANCELLED);

            return rules;
        }

        private static void AddRule(
            Dictionary<(string State, string Event), StateTransitionRule> rules,
            string sourceState,
            string eventType,
            string targetState,
            bool requiresHold = false,
            string? holdReason = null,
            bool requiresEscalation = false,
            EscalationTarget? escalationTarget = null,
            string? escalationCategory = null,
            IncidentSeverity? escalationSeverity = null)
        {
            rules[(sourceState, eventType)] = new StateTransitionRule
            {
                SourceState = sourceState,
                EventType = eventType,
                TargetState = targetState,
                RequiresHold = requiresHold,
                HoldReason = holdReason,
                RequiresEscalation = requiresEscalation,
                EscalationTarget = escalationTarget,
                EscalationCategory = escalationCategory,
                EscalationSeverity = escalationSeverity
            };
        }
    }

    public class StateTransitionRequest
    {
        public long TransactionId { get; set; }
        public string CurrentState { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string? EventPayload { get; set; }
        public string? EvidenceSourceType { get; set; }
        public string? EvidenceSourceBank { get; set; }
        public DateTime? EventTimestamp { get; set; }
        public string? OperatorId { get; set; }
        public string? OperatorReason { get; set; }
        public string? Notes { get; set; }
        public string CorrelationId { get; set; } = GenerateCorrelationId();
        private static string GenerateCorrelationId()
        {
            using var rng = System.Security.Cryptography.RandomNumberGenerator.Create();
            var bytes = new byte[16];
            rng.GetBytes(bytes);
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class StateTransitionResult
    {
        public string TransitionId { get; set; } = string.Empty;
        public long TransactionId { get; set; }
        public string PreviousState { get; set; } = string.Empty;
        public string NewState { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public DateTime ProcessedAt { get; set; }
        public StateTransitionRule? TransitionRule { get; set; }
        public TransitionEvidence? Evidence { get; set; }
        public bool EscalationRequired { get; set; }
        public EscalationTarget? EscalationTarget { get; set; }
        public string? EscalationCategory { get; set; }
        public IncidentSeverity? EscalationSeverity { get; set; }
        public bool HoldRequired { get; set; }
        public string? HoldReason { get; set; }
    }

    public class StateTransitionValidation
    {
        public string CurrentState { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string? TargetState { get; set; }
        public bool IsValid { get; set; }
        public string? ErrorMessage { get; set; }
        public List<string> Errors { get; set; } = new();
        public DateTime ValidatedAt { get; set; }
    }

    public class StateTransitionRule
    {
        public string SourceState { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string TargetState { get; set; } = string.Empty;
        public bool RequiresHold { get; set; }
        public string? HoldReason { get; set; }
        public bool RequiresEscalation { get; set; }
        public EscalationTarget? EscalationTarget { get; set; }
        public string? EscalationCategory { get; set; }
        public IncidentSeverity? EscalationSeverity { get; set; }
    }

    public class TransitionEvidence
    {
        public string EvidenceId { get; set; } = string.Empty;
        public string TransitionId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string? EventPayload { get; set; }
        public string? SourceType { get; set; }
        public string? SourceBank { get; set; }
        public DateTime ObservedAt { get; set; }
        public DateTime RecordedAt { get; set; }
    }
}
