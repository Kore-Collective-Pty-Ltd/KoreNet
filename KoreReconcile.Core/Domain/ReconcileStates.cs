namespace KoreReconcile.Core.Domain
{
    /// <summary>
    /// Canonical reconciliation states for the UETR/Nostro reconciliation state machine.
    /// Implements strict finite state machine with deterministic transitions.
    /// </summary>
    public static class ReconcileStates
    {
        public const string NEW = "NEW";
        public const string ACK_RECEIVED = "ACK_RECEIVED";
        public const string DEBIT_CONFIRMED = "DEBIT_CONFIRMED";
        public const string CORRESPONDENT_IN_FLIGHT = "CORRESPONDENT_IN_FLIGHT";
        public const string BENEFICIARY_INBOUND_VISIBLE = "BENEFICIARY_INBOUND_VISIBLE";
        public const string CREDIT_POSTED = "CREDIT_POSTED";
        public const string SETTLED_FINAL = "SETTLED_FINAL";
        public const string HOLD_SENDER_NOSTRO_NOT_DEBITED = "HOLD_SENDER_NOSTRO_NOT_DEBITED";
        public const string HOLD_CORRESPONDENT_RECON = "HOLD_CORRESPONDENT_RECON";
        public const string HOLD_UETR_MISMATCH_OR_TRUNCATED = "HOLD_UETR_MISMATCH_OR_TRUNCATED";
        public const string HOLD_POSSIBLE_DUPLICATE = "HOLD_POSSIBLE_DUPLICATE";
        public const string ESCALATED_TO_SENDER = "ESCALATED_TO_SENDER";
        public const string ESCALATED_TO_CORRESPONDENT = "ESCALATED_TO_CORRESPONDENT";
        public const string ESCALATED_TO_BENEFICIARY = "ESCALATED_TO_BENEFICIARY";
        public const string CLOSED_RESOLVED = "CLOSED_RESOLVED";
        public const string CLOSED_CANCELLED = "CLOSED_CANCELLED";
        public const string CLOSED_DUPLICATE_CONFIRMED = "CLOSED_DUPLICATE_CONFIRMED";

        public static readonly string[] AllStates = new[]
        {
            NEW, ACK_RECEIVED, DEBIT_CONFIRMED, CORRESPONDENT_IN_FLIGHT,
            BENEFICIARY_INBOUND_VISIBLE, CREDIT_POSTED, SETTLED_FINAL,
            HOLD_SENDER_NOSTRO_NOT_DEBITED, HOLD_CORRESPONDENT_RECON,
            HOLD_UETR_MISMATCH_OR_TRUNCATED, HOLD_POSSIBLE_DUPLICATE,
            ESCALATED_TO_SENDER, ESCALATED_TO_CORRESPONDENT, ESCALATED_TO_BENEFICIARY,
            CLOSED_RESOLVED, CLOSED_CANCELLED, CLOSED_DUPLICATE_CONFIRMED
        };

        public static readonly string[] HoldStates = new[]
        {
            HOLD_SENDER_NOSTRO_NOT_DEBITED, HOLD_CORRESPONDENT_RECON,
            HOLD_UETR_MISMATCH_OR_TRUNCATED, HOLD_POSSIBLE_DUPLICATE
        };

        public static readonly string[] EscalatedStates = new[]
        {
            ESCALATED_TO_SENDER, ESCALATED_TO_CORRESPONDENT, ESCALATED_TO_BENEFICIARY
        };

        public static readonly string[] ClosedStates = new[]
        {
            CLOSED_RESOLVED, CLOSED_CANCELLED, CLOSED_DUPLICATE_CONFIRMED, SETTLED_FINAL
        };

        public static readonly string[] ActiveStates = new[]
        {
            NEW, ACK_RECEIVED, DEBIT_CONFIRMED, CORRESPONDENT_IN_FLIGHT,
            BENEFICIARY_INBOUND_VISIBLE, CREDIT_POSTED
        };

        public static bool IsValidState(string state) => AllStates.Contains(state);
        public static bool IsHoldState(string state) => HoldStates.Contains(state);
        public static bool IsEscalatedState(string state) => EscalatedStates.Contains(state);
        public static bool IsClosedState(string state) => ClosedStates.Contains(state);
        public static bool IsActiveState(string state) => ActiveStates.Contains(state);
    }

    /// <summary>
    /// Canonical events that trigger state transitions in the reconciliation state machine.
    /// </summary>
    public static class ReconcileEvents
    {
        public const string INGESTED = "INGESTED";
        public const string ACK_OBSERVED = "ACK_OBSERVED";
        public const string DEBIT_OBSERVED = "DEBIT_OBSERVED";
        public const string GPI_OBSERVED = "GPI_OBSERVED";
        public const string INBOUND_OBSERVED = "INBOUND_OBSERVED";
        public const string CREDIT_OBSERVED = "CREDIT_OBSERVED";
        public const string TIMEOUT_BREACHED = "TIMEOUT_BREACHED";
        public const string MISMATCH_DETECTED = "MISMATCH_DETECTED";
        public const string DUPLICATE_SUSPECTED = "DUPLICATE_SUSPECTED";
        public const string MANUAL_OVERRIDE = "MANUAL_OVERRIDE";
        public const string ESCALATION_SENT = "ESCALATION_SENT";
        public const string ESCALATION_ACKNOWLEDGED = "ESCALATION_ACKNOWLEDGED";
        public const string RESOLUTION_CONFIRMED = "RESOLUTION_CONFIRMED";
        public const string CANCELLATION_REQUESTED = "CANCELLATION_REQUESTED";
        public const string DUPLICATE_CONFIRMED = "DUPLICATE_CONFIRMED";

        public static readonly string[] AllEvents = new[]
        {
            INGESTED, ACK_OBSERVED, DEBIT_OBSERVED, GPI_OBSERVED,
            INBOUND_OBSERVED, CREDIT_OBSERVED, TIMEOUT_BREACHED,
            MISMATCH_DETECTED, DUPLICATE_SUSPECTED, MANUAL_OVERRIDE,
            ESCALATION_SENT, ESCALATION_ACKNOWLEDGED, RESOLUTION_CONFIRMED,
            CANCELLATION_REQUESTED, DUPLICATE_CONFIRMED
        };

        public static bool IsValidEvent(string eventType) => AllEvents.Contains(eventType);
    }

    /// <summary>
    /// Incident categories for escalation classification.
    /// </summary>
    public static class IncidentCategories
    {
        public const string NOSTRO_NOT_RELEASED = "NOSTRO_NOT_RELEASED";
        public const string UETR_MISMATCH = "UETR_MISMATCH";
        public const string UETR_TRUNCATED = "UETR_TRUNCATED";
        public const string POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE";
        public const string CORRESPONDENT_HOLD = "CORRESPONDENT_HOLD";
        public const string BENEFICIARY_NOT_CREDITED = "BENEFICIARY_NOT_CREDITED";
        public const string SLA_BREACH = "SLA_BREACH";
        public const string MANUAL_INTERVENTION_REQUIRED = "MANUAL_INTERVENTION_REQUIRED";

        public static readonly string[] AllCategories = new[]
        {
            NOSTRO_NOT_RELEASED, UETR_MISMATCH, UETR_TRUNCATED,
            POSSIBLE_DUPLICATE, CORRESPONDENT_HOLD, BENEFICIARY_NOT_CREDITED,
            SLA_BREACH, MANUAL_INTERVENTION_REQUIRED
        };

        public static bool IsValidCategory(string category) => AllCategories.Contains(category);
    }

    /// <summary>
    /// Incident category enum for escalation classification.
    /// </summary>
    public enum IncidentCategory
    {
        NostroNotReleased,
        UetrMismatch,
        UetrTruncated,
        PossibleDuplicate,
        CorrespondentHold,
        BeneficiaryNotCredited,
        SlaBreached,
        ManualInterventionRequired
    }

    /// <summary>
    /// Incident severity levels for escalation prioritization.
    /// </summary>
    public enum IncidentSeverity
    {
        Low = 1,
        Medium = 2,
        High = 3,
        Critical = 4
    }

    /// <summary>
    /// Incident status for tracking escalation lifecycle.
    /// </summary>
    public enum IncidentStatus
    {
        Open,
        Acknowledged,
        InProgress,
        PendingResolution,
        Closed
    }

    /// <summary>
    /// Escalation target types.
    /// </summary>
    public enum EscalationTarget
    {
        Sender,
        Correspondent,
        Beneficiary,
        Internal
    }

    /// <summary>
    /// Evidence types for transaction tracking.
    /// </summary>
    public static class EvidenceTypes
    {
        public const string ACK = "ACK";
        public const string MT900 = "MT900";
        public const string MT910 = "MT910";
        public const string MT940 = "MT940";
        public const string MT950 = "MT950";
        public const string GPI_STATUS = "GPI_STATUS";
        public const string NOSTRO_LEDGER_REF = "NOSTRO_LEDGER_REF";
        public const string INBOUND_REF = "INBOUND_REF";
        public const string CREDIT_REF = "CREDIT_REF";
        public const string PACS_008 = "PACS_008";
        public const string PACS_002 = "PACS_002";
        public const string CAMT_053 = "CAMT_053";
        public const string CAMT_054 = "CAMT_054";

        public static readonly string[] AllTypes = new[]
        {
            ACK, MT900, MT910, MT940, MT950, GPI_STATUS,
            NOSTRO_LEDGER_REF, INBOUND_REF, CREDIT_REF,
            PACS_008, PACS_002, CAMT_053, CAMT_054
        };

        public static bool IsValidType(string type) => AllTypes.Contains(type);
    }

    /// <summary>
    /// Leg types for multi-leg transaction tracking.
    /// </summary>
    public enum LegType
    {
        Sender,
        Correspondent,
        Beneficiary
    }

    /// <summary>
    /// Leg status for tracking individual leg progression.
    /// </summary>
    public enum LegStatus
    {
        Pending,
        Initiated,
        InFlight,
        Confirmed,
        Failed,
        Timeout
    }
}
