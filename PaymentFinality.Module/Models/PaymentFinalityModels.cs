using Fabric.Data.Data.Models;

namespace PaymentFinality.Module.Models
{
    #region Request Models

    /// <summary>
    /// Request to initiate a new payment in the finality state machine.
    /// </summary>
    public class InitiatePaymentRequest
    {
        public string? KoreId { get; set; }
        public Guid? UETR { get; set; }
        public string? TRN { get; set; }
        public string Rail { get; set; } = PaymentRails.SWIFT;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime? ValueDate { get; set; }
        public string? SourceVaultId { get; set; }
        public string? TargetVaultId { get; set; }
        public string? SenderInstitution { get; set; }
        public string? ReceiverInstitution { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? BookingClass { get; set; }
        public string? PostingGLAccount { get; set; }
        public string? SubledgerTarget { get; set; }
        public string? AssetClassification { get; set; }
        public string? LegalOwnershipClass { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
        public string? CreatedBy { get; set; }
    }

    /// <summary>
    /// Request to create a booking instruction.
    /// </summary>
    public class CreateBookingInstructionRequest
    {
        public Guid PaymentFinalityId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string PostingGLAccount { get; set; } = string.Empty;
        public string SubledgerTarget { get; set; } = string.Empty;
        public string AssetClassification { get; set; } = string.Empty;
        public string LegalOwnershipClass { get; set; } = string.Empty;
        public string ComplianceState { get; set; } = ComplianceStates.PENDING;
        public string BookingClass { get; set; } = BookingClassification.UNKNOWN;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime? ValueDate { get; set; }
        public string? OriginatorName { get; set; }
        public string? OriginatorAccount { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? Source { get; set; }
        public string? SourceReference { get; set; }
        public string? CreatedBy { get; set; }
    }

    /// <summary>
    /// Request to classify a payment.
    /// </summary>
    public class ClassifyPaymentRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? SenderInstitution { get; set; }
        public string? ReceiverInstitution { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? PaymentPurpose { get; set; }
        public string? RemittanceInfo { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    /// <summary>
    /// Request to resolve a reconciliation exception.
    /// </summary>
    public class ResolveExceptionRequest
    {
        public string ResolutionType { get; set; } = ReconciliationResolutionTypes.MANUAL_ADJUSTMENT;
        public string? ResolutionRef { get; set; }
        public string? ResolutionNotes { get; set; }
        public string ResolvedBy { get; set; } = "SYSTEM";
    }

    #endregion

    #region Event Models

    /// <summary>
    /// Event data for instruction acceptance.
    /// </summary>
    public class InstructionAcceptedEvent
    {
        public string ProcessorReference { get; set; } = string.Empty;
        public string ProcessorName { get; set; } = string.Empty;
        public DateTime AcceptedAt { get; set; } = DateTime.UtcNow;
        public string? AckReference { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for interbank settlement.
    /// </summary>
    public class InterbankSettlementEvent
    {
        public string SettlementReference { get; set; } = string.Empty;
        public string SettlementSystem { get; set; } = "SWIFT";
        public string ArtifactType { get; set; } = "MT202";
        public DateTime SettledAt { get; set; } = DateTime.UtcNow;
        public decimal? SettlementAmount { get; set; }
        public string? SettlementCurrency { get; set; }
        public string? RawArtifactHash { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for nostro confirmation.
    /// </summary>
    public class NostroConfirmationEvent
    {
        public string NostroAccountRef { get; set; } = string.Empty;
        public string StatementRef { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public DateTime ConfirmedAt { get; set; } = DateTime.UtcNow;
        public string? StatementType { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for treasury booking.
    /// </summary>
    public class TreasuryBookingEvent
    {
        public Guid BookingInstructionId { get; set; }
        public string BookingReference { get; set; } = string.Empty;
        public string BookingClass { get; set; } = string.Empty;
        public string PostingGLAccount { get; set; } = string.Empty;
        public DateTime BookedAt { get; set; } = DateTime.UtcNow;
        public string? ApprovedBy { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for GL posting.
    /// </summary>
    public class GLPostingEvent
    {
        public string GLPostingRef { get; set; } = string.Empty;
        public string GLAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime PostedAt { get; set; } = DateTime.UtcNow;
        public string? JournalRef { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for sub-ledger posting.
    /// </summary>
    public class SubledgerPostingEvent
    {
        public string SubledgerPostingRef { get; set; } = string.Empty;
        public string SubledgerAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime PostedAt { get; set; } = DateTime.UtcNow;
        public string? CustomerRef { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for reconciliation.
    /// </summary>
    public class ReconciliationEvent
    {
        public Guid ReconciliationRecordId { get; set; }
        public string ReconciliationRef { get; set; } = string.Empty;
        public bool NostroGLBalanced { get; set; }
        public bool GLSubledgerBalanced { get; set; }
        public DateTime ReconciledAt { get; set; } = DateTime.UtcNow;
        public string? SettlementArtifactRef { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for economic finality.
    /// </summary>
    public class EconomicFinalityEvent
    {
        public bool ClientCanWithdraw { get; set; }
        public bool ClientCanPledge { get; set; }
        public bool FundsVisibleInPortal { get; set; }
        public bool FundsNotReversible { get; set; }
        public bool LegalOwnershipEstablished { get; set; }
        public DateTime FinalAt { get; set; } = DateTime.UtcNow;
        public string? LegalOwnershipRef { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Event data for legal ownership establishment.
    /// </summary>
    public class LegalOwnershipEvent
    {
        public string LegalOwnershipClass { get; set; } = string.Empty;
        public string OwnershipRef { get; set; } = string.Empty;
        public DateTime EstablishedAt { get; set; } = DateTime.UtcNow;
        public string? LegalEntity { get; set; }
        public string? Jurisdiction { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    /// <summary>
    /// Terminal outcomes for payments that can never settle.
    /// Termination is only the honest recording of non-settlement —
    /// it never fabricates settlement.
    /// </summary>
    public static class TerminalOutcomes
    {
        /// <summary>Test traffic — never represented a real payment</summary>
        public const string CANCELLED_TEST = "CANCELLED_TEST";

        /// <summary>The instruction expired and can never be delivered</summary>
        public const string EXPIRED_NEVER_DELIVERABLE = "EXPIRED_NEVER_DELIVERABLE";

        /// <summary>Failed before dispatch — the instruction never reached the bank</summary>
        public const string FAILED_NOT_DISPATCHED = "FAILED_NOT_DISPATCHED";

        /// <summary>Rejected or returned before settlement — no value was ever transferred</summary>
        public const string REJECTED_OR_RETURNED = "REJECTED_OR_RETURNED";

        public static readonly string[] All = new[]
        {
            CANCELLED_TEST,
            EXPIRED_NEVER_DELIVERABLE,
            FAILED_NOT_DISPATCHED,
            REJECTED_OR_RETURNED
        };

        public static bool IsValid(string outcome) => All.Contains(outcome);

        /// <summary>
        /// Maps a terminal outcome to its payment_finalities terminal state.
        /// </summary>
        public static string ToTerminalState(string outcome) => outcome switch
        {
            CANCELLED_TEST => PaymentFinalityStates.CANCELLED,
            EXPIRED_NEVER_DELIVERABLE => PaymentFinalityStates.EXPIRED,
            FAILED_NOT_DISPATCHED => PaymentFinalityStates.FAILED,
            REJECTED_OR_RETURNED => PaymentFinalityStates.REJECTED_OR_RETURNED,
            _ => throw new ArgumentException($"Unknown terminal outcome: {outcome}", nameof(outcome))
        };
    }

    /// <summary>
    /// Request to terminate a payment that can never settle.
    /// </summary>
    public class TerminatePaymentRequest
    {
        /// <summary>Terminal outcome: CANCELLED_TEST, EXPIRED_NEVER_DELIVERABLE, FAILED_NOT_DISPATCHED, REJECTED_OR_RETURNED</summary>
        public string TerminalOutcome { get; set; } = string.Empty;

        /// <summary>Human-readable reason for the termination</summary>
        public string Reason { get; set; } = string.Empty;

        /// <summary>
        /// Evidence reference proving non-settlement (ops ticket, bank rejection
        /// reference, test-harness run id, provider failure record). Required —
        /// termination without evidence is refused.
        /// </summary>
        public string EvidenceRef { get; set; } = string.Empty;

        /// <summary>Actor recording the termination</summary>
        public string? TerminatedBy { get; set; }
    }

    #endregion

    #region Result Models

    /// <summary>
    /// Result of a payment finality operation.
    /// </summary>
    public class PaymentFinalityResult
    {
        public bool Success { get; set; }
        public string? KoreId { get; set; }
        public string? CurrentState { get; set; }
        public string? PreviousState { get; set; }
        public bool EconomicallyFinal { get; set; }
        public string? ErrorMessage { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
        public Guid? TransitionId { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Result of a payment termination operation.
    /// Carries a machine-readable refusal code so the API layer can map
    /// fail-closed refusals to the correct 4xx status.
    /// </summary>
    public class PaymentTerminationResult : PaymentFinalityResult
    {
        /// <summary>The terminal outcome that was recorded (when successful)</summary>
        public string? TerminalOutcome { get; set; }

        /// <summary>
        /// Refusal code when Success is false:
        /// NOT_FOUND, INVALID_OUTCOME, EVIDENCE_REQUIRED, INVALID_STATE, LIVE_BANK_PROCESSING
        /// </summary>
        public string? RefusalCode { get; set; }

        /// <summary>Bank-side processing signals that forced the refusal (when LIVE_BANK_PROCESSING)</summary>
        public List<string> LiveProcessingSignals { get; set; } = new();
    }

    /// <summary>
    /// Event published to settlement-events when a payment is terminated.
    /// Termination is only the honest recording of non-settlement.
    /// </summary>
    public class PaymentTerminatedEvent
    {
        [System.Text.Json.Serialization.JsonPropertyName("eventType")]
        public string EventType { get; set; } = "PAYMENT_FINALITY_TERMINATED";

        [System.Text.Json.Serialization.JsonPropertyName("koreId")]
        public string KoreId { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("correlationId")]
        public string? CorrelationId { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("terminalOutcome")]
        public string TerminalOutcome { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("terminalState")]
        public string TerminalState { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("previousState")]
        public string PreviousState { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("reason")]
        public string Reason { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("evidenceRef")]
        public string EvidenceRef { get; set; } = string.Empty;

        [System.Text.Json.Serialization.JsonPropertyName("terminatedBy")]
        public string TerminatedBy { get; set; } = "SYSTEM";

        [System.Text.Json.Serialization.JsonPropertyName("transitionId")]
        public Guid? TransitionId { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("occurredAt")]
        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Canonical payment finality status.
    /// This is the response for GET /payment/{id}/finality
    /// </summary>
    public class PaymentFinalityStatus
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? UETR { get; set; }
        public string? TRN { get; set; }
        public string Rail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;

        /// <summary>Current state in the 9-state finality machine</summary>
        public string CurrentState { get; set; } = PaymentFinalityStates.INITIATED;

        /// <summary>Rail settlement status</summary>
        public SettlementStatus RailSettlementStatus { get; set; } = new();

        /// <summary>GL posting status</summary>
        public PostingStatus GLPostingStatus { get; set; } = new();

        /// <summary>Sub-ledger posting status</summary>
        public PostingStatus SubledgerPostingStatus { get; set; } = new();

        /// <summary>Reconciliation state</summary>
        public ReconciliationState ReconciliationState { get; set; } = new();

        /// <summary>Economic finality flag - THE ULTIMATE TRUTH</summary>
        public bool EconomicallyFinal { get; set; }

        /// <summary>Legal ownership state</summary>
        public LegalOwnershipState LegalOwnershipState { get; set; } = new();

        /// <summary>Booking classification</summary>
        public string? BookingClass { get; set; }

        /// <summary>SLA status</summary>
        public SlaStatus SlaStatus { get; set; } = new();

        /// <summary>Timestamp of status check</summary>
        public DateTime StatusAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Settlement status details.
    /// </summary>
    public class SettlementStatus
    {
        public bool Settled { get; set; }
        public DateTime? SettledAt { get; set; }
        public string? SettlementReference { get; set; }
        public string? SettlementSystem { get; set; }
        public string? ArtifactType { get; set; }
        public bool NostroConfirmed { get; set; }
        public DateTime? NostroConfirmedAt { get; set; }
        public string? NostroAccountRef { get; set; }
    }

    /// <summary>
    /// Posting status details.
    /// </summary>
    public class PostingStatus
    {
        public bool Posted { get; set; }
        public DateTime? PostedAt { get; set; }
        public string? PostingReference { get; set; }
        public string? Account { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }

    /// <summary>
    /// Reconciliation state details.
    /// </summary>
    public class ReconciliationState
    {
        public bool Reconciled { get; set; }
        public DateTime? ReconciledAt { get; set; }
        public string? ReconciliationRef { get; set; }
        public bool NostroGLBalanced { get; set; }
        public bool GLSubledgerBalanced { get; set; }
        public bool HasMismatch { get; set; }
        public string? MismatchType { get; set; }
        public decimal? MismatchAmount { get; set; }
    }

    /// <summary>
    /// Legal ownership state details.
    /// </summary>
    public class LegalOwnershipState
    {
        public bool Established { get; set; }
        public DateTime? EstablishedAt { get; set; }
        public string? OwnershipClass { get; set; }
        public string? OwnershipRef { get; set; }
        public string? LegalEntity { get; set; }
    }

    /// <summary>
    /// SLA status details.
    /// </summary>
    public class SlaStatus
    {
        public bool Breached { get; set; }
        public string? BreachType { get; set; }
        public DateTime? BreachedAt { get; set; }
        public int EscalationLevel { get; set; }
        public DateTime? InterbankDeadline { get; set; }
        public DateTime? GLPostingDeadline { get; set; }
        public DateTime? SubledgerDeadline { get; set; }
        public DateTime? ReconciliationDeadline { get; set; }
    }

    /// <summary>
    /// Result of booking classification.
    /// </summary>
    public class BookingClassificationResult
    {
        public bool Success { get; set; }
        public string BookingClass { get; set; } = BookingClassification.UNKNOWN;
        public string TargetGLAccount { get; set; } = string.Empty;
        public string? AssetClassification { get; set; }
        public string? LegalOwnershipClass { get; set; }
        public bool RequiresHumanReview { get; set; }
        public string? ReviewReason { get; set; }
        public double Confidence { get; set; }
        public List<string> Warnings { get; set; } = new();
    }

    /// <summary>
    /// Result of booking validation.
    /// </summary>
    public class BookingValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Result of booking execution.
    /// </summary>
    public class BookingExecutionResult
    {
        public bool Success { get; set; }
        public string? GLPostingRef { get; set; }
        public string? SubledgerPostingRef { get; set; }
        public DateTime? ExecutedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Result of economic finality check.
    /// </summary>
    public class EconomicFinalityCheckResult
    {
        public bool AllConditionsMet { get; set; }
        public bool ClientCanWithdraw { get; set; }
        public bool ClientCanPledge { get; set; }
        public bool FundsVisibleInPortal { get; set; }
        public bool FundsNotReversible { get; set; }
        public bool LegalOwnershipEstablished { get; set; }
        public List<string> FailedConditions { get; set; } = new();
        public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Result of sentinel monitoring.
    /// </summary>
    public class SentinelMonitorResult
    {
        public bool Success { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string SentinelType { get; set; } = string.Empty;
        public bool ConfirmationReceived { get; set; }
        public bool SlaBreached { get; set; }
        public DateTime? NextCheckAt { get; set; }
        public Guid? AlertId { get; set; }
    }

    /// <summary>
    /// Result of settlement check.
    /// </summary>
    public class SettlementCheckResult
    {
        public bool Settled { get; set; }
        public string? SettlementReference { get; set; }
        public string? SettlementSystem { get; set; }
        public DateTime? SettledAt { get; set; }
        public bool WithinSla { get; set; }
        public TimeSpan? TimeToSla { get; set; }
    }

    /// <summary>
    /// Result of posting check.
    /// </summary>
    public class PostingCheckResult
    {
        public bool Posted { get; set; }
        public string? PostingReference { get; set; }
        public DateTime? PostedAt { get; set; }
        public bool WithinSla { get; set; }
        public TimeSpan? TimeToSla { get; set; }
    }

    #endregion

    #region Message Models

    /// <summary>
    /// Settlement confirmation message from external source.
    /// </summary>
    public class SettlementConfirmationMessage
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? UETR { get; set; }
        public string SettlementReference { get; set; } = string.Empty;
        public string SettlementSystem { get; set; } = "SWIFT";
        public string ArtifactType { get; set; } = "MT202";
        public DateTime SettledAt { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? RawPayload { get; set; }
        public string? RawPayloadHash { get; set; }
    }

    /// <summary>
    /// Posting confirmation message from core banking.
    /// </summary>
    public class PostingConfirmationMessage
    {
        public string KoreId { get; set; } = string.Empty;
        public string PostingType { get; set; } = "GL";
        public string PostingReference { get; set; } = string.Empty;
        public string Account { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime PostedAt { get; set; }
        public string? JournalRef { get; set; }
        public string? Source { get; set; }
    }

    #endregion
}
