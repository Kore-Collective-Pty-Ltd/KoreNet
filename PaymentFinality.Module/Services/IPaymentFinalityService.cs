using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using PaymentFinality.Module.Models;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Core service interface for Payment Finality Orchestration.
    /// Guarantees no payment is considered complete, successful, or economically real until it has:
    /// 1. Settled at the interbank layer
    /// 2. Been posted to the correct internal General Ledger (GL) account
    /// 3. Been credited to the correct customer sub-ledger with legal ownership
    /// </summary>
    public interface IPaymentFinalityService
    {
        #region Payment Lifecycle

        /// <summary>
        /// Initiates a new payment in the finality state machine.
        /// Creates the payment record in INITIATED state.
        /// </summary>
        Task<PaymentFinalityResult> InitiatePaymentAsync(InitiatePaymentRequest request, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets the current finality status of a payment.
        /// This is the canonical API for checking payment finality.
        /// </summary>
        Task<PaymentFinalityStatus> GetFinalityStatusAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets the current finality status by UETR.
        /// </summary>
        Task<PaymentFinalityStatus> GetFinalityStatusByUetrAsync(Guid uetr, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets the full payment finality record.
        /// </summary>
        Task<PaymentFinalityEntity?> GetPaymentFinalityAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets all state transitions for a payment.
        /// </summary>
        Task<IEnumerable<PaymentFinalityTransitionEntity>> GetTransitionHistoryAsync(string koreId, CancellationToken cancellationToken = default);

        #endregion

        #region State Transitions

        /// <summary>
        /// Records instruction acceptance from payment processor.
        /// Transitions: INITIATED → INSTRUCTION_ACCEPTED
        /// </summary>
        Task<PaymentFinalityResult> RecordInstructionAcceptedAsync(string koreId, InstructionAcceptedEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Records interbank settlement confirmation.
        /// Transitions: INSTRUCTION_ACCEPTED → INTERBANK_SETTLED
        /// Requires: Settlement artifact (MT202, IMAD, OMAD, etc.)
        /// </summary>
        Task<PaymentFinalityResult> RecordInterbankSettlementAsync(string koreId, InterbankSettlementEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Records nostro account confirmation.
        /// Transitions: INTERBANK_SETTLED → NOSTRO_CONFIRMED
        /// Requires: Nostro statement or balance confirmation
        /// </summary>
        Task<PaymentFinalityResult> RecordNostroConfirmationAsync(string koreId, NostroConfirmationEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Records treasury booking completion.
        /// Transitions: NOSTRO_CONFIRMED → TREASURY_BOOKED
        /// Requires: Booking instruction with explicit classification
        /// </summary>
        Task<PaymentFinalityResult> RecordTreasuryBookingAsync(string koreId, TreasuryBookingEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Records GL posting completion.
        /// Transitions: TREASURY_BOOKED → GL_POSTED
        /// Requires: GL posting reference
        /// </summary>
        Task<PaymentFinalityResult> RecordGLPostingAsync(string koreId, GLPostingEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Records sub-ledger posting completion.
        /// Transitions: GL_POSTED → SUBLEDGER_POSTED
        /// Requires: Sub-ledger posting reference
        /// </summary>
        Task<PaymentFinalityResult> RecordSubledgerPostingAsync(string koreId, SubledgerPostingEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Records reconciliation completion.
        /// Transitions: SUBLEDGER_POSTED → RECONCILED
        /// Requires: Nostro = GL, GL = Sum(Sub-ledgers)
        /// </summary>
        Task<PaymentFinalityResult> RecordReconciliationAsync(string koreId, ReconciliationEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Records economic finality achievement.
        /// Transitions: RECONCILED → ECONOMICALLY_FINAL
        /// Requires: All finality conditions met
        /// </summary>
        Task<PaymentFinalityResult> RecordEconomicFinalityAsync(string koreId, EconomicFinalityEvent eventData, CancellationToken cancellationToken = default);

        /// <summary>
        /// Terminates a payment that can never settle.
        /// Transitions: INITIATED|INSTRUCTION_ACCEPTED → CANCELLED|EXPIRED|FAILED|REJECTED_OR_RETURNED
        ///
        /// Fail-closed preconditions:
        /// - current state is INITIATED or INSTRUCTION_ACCEPTED and interbank_settled == false
        /// - evidenceRef is required non-empty
        /// - hard-refused when any evidence indicates live bank-side processing
        ///   (RTN/settlement-truth anchors, provider dispatch status, settlement artifacts)
        ///
        /// Termination is only the honest recording of non-settlement —
        /// it never fabricates settlement.
        /// </summary>
        Task<PaymentTerminationResult> TerminatePaymentAsync(string koreId, TerminatePaymentRequest request, CancellationToken cancellationToken = default);

        #endregion

        #region Booking Instructions

        /// <summary>
        /// Creates a booking instruction for a payment.
        /// Every inbound payment must have explicit booking instructions.
        /// </summary>
        Task<BookingInstructionEntity> CreateBookingInstructionAsync(CreateBookingInstructionRequest request, CancellationToken cancellationToken = default);

        /// <summary>
        /// Validates a booking instruction.
        /// </summary>
        Task<BookingValidationResult> ValidateBookingInstructionAsync(Guid bookingInstructionId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Approves a booking instruction.
        /// </summary>
        Task<BookingInstructionEntity> ApproveBookingInstructionAsync(Guid bookingInstructionId, string approvedBy, CancellationToken cancellationToken = default);

        /// <summary>
        /// Executes a booking instruction (performs GL and sub-ledger posting).
        /// </summary>
        Task<BookingExecutionResult> ExecuteBookingInstructionAsync(Guid bookingInstructionId, CancellationToken cancellationToken = default);

        #endregion

        #region Reconciliation

        /// <summary>
        /// Performs reconciliation for a payment.
        /// Verifies: Nostro = GL, GL = Sum(Sub-ledgers)
        /// </summary>
        Task<ReconciliationRecordEntity> PerformReconciliationAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets reconciliation records for a payment.
        /// </summary>
        Task<IEnumerable<ReconciliationRecordEntity>> GetReconciliationRecordsAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets all reconciliation exceptions (mismatches).
        /// </summary>
        Task<IEnumerable<ReconciliationRecordEntity>> GetReconciliationExceptionsAsync(int limit = 100, CancellationToken cancellationToken = default);

        #endregion

        #region Economic Finality Gate

        /// <summary>
        /// Checks if all economic finality conditions are met.
        /// Conditions:
        /// - Client can withdraw funds
        /// - Client can pledge/collateralize
        /// - Funds are visible in client portal
        /// - Funds are not reversible
        /// - Legal ownership is established
        /// </summary>
        Task<EconomicFinalityCheckResult> CheckEconomicFinalityConditionsAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Establishes legal ownership for a payment.
        /// </summary>
        Task<PaymentFinalityResult> EstablishLegalOwnershipAsync(string koreId, LegalOwnershipEvent eventData, CancellationToken cancellationToken = default);

        #endregion

        #region Queries

        /// <summary>
        /// Gets payments by state.
        /// </summary>
        Task<IEnumerable<PaymentFinalityEntity>> GetPaymentsByStateAsync(string state, int limit = 100, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets payments that are not economically final.
        /// </summary>
        Task<IEnumerable<PaymentFinalityEntity>> GetPendingPaymentsAsync(int limit = 100, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets payments with SLA breaches.
        /// </summary>
        Task<IEnumerable<PaymentFinalityEntity>> GetSlaBreachedPaymentsAsync(int limit = 100, CancellationToken cancellationToken = default);

        #endregion
    }

    /// <summary>
    /// Settlement Sentinel service interface.
    /// Continuously monitors interbank settlement.
    /// </summary>
    public interface ISettlementSentinelService
    {
        /// <summary>
        /// Monitors a payment for settlement confirmation.
        /// </summary>
        Task<SentinelMonitorResult> MonitorSettlementAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Checks settlement status for a payment.
        /// </summary>
        Task<SettlementCheckResult> CheckSettlementStatusAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets all payments awaiting settlement confirmation.
        /// </summary>
        Task<IEnumerable<PaymentFinalityEntity>> GetAwaitingSettlementAsync(int limit = 100, CancellationToken cancellationToken = default);

        /// <summary>
        /// Processes settlement confirmation from external source.
        /// </summary>
        Task<PaymentFinalityResult> ProcessSettlementConfirmationAsync(SettlementConfirmationMessage message, CancellationToken cancellationToken = default);

        /// <summary>
        /// Escalates a payment that has not settled within SLA.
        /// </summary>
        Task<FinalitySentinelAlertEntity> EscalateSettlementBreachAsync(string koreId, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Posting Sentinel service interface.
    /// Continuously monitors GL and sub-ledger posting.
    /// </summary>
    public interface IPostingSentinelService
    {
        /// <summary>
        /// Monitors a payment for posting confirmation.
        /// </summary>
        Task<SentinelMonitorResult> MonitorPostingAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Checks GL posting status for a payment.
        /// </summary>
        Task<PostingCheckResult> CheckGLPostingStatusAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Checks sub-ledger posting status for a payment.
        /// </summary>
        Task<PostingCheckResult> CheckSubledgerPostingStatusAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets all payments awaiting GL posting.
        /// </summary>
        Task<IEnumerable<PaymentFinalityEntity>> GetAwaitingGLPostingAsync(int limit = 100, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets all payments awaiting sub-ledger posting.
        /// </summary>
        Task<IEnumerable<PaymentFinalityEntity>> GetAwaitingSubledgerPostingAsync(int limit = 100, CancellationToken cancellationToken = default);

        /// <summary>
        /// Processes posting confirmation from core banking.
        /// </summary>
        Task<PaymentFinalityResult> ProcessPostingConfirmationAsync(PostingConfirmationMessage message, CancellationToken cancellationToken = default);

        /// <summary>
        /// Escalates a payment that has not been posted within SLA.
        /// </summary>
        Task<FinalitySentinelAlertEntity> EscalatePostingBreachAsync(string koreId, PostingBreachType breachType, CancellationToken cancellationToken = default);

        /// <summary>
        /// Freezes customer-facing status for a payment.
        /// </summary>
        Task<PaymentFinalityResult> FreezeCustomerStatusAsync(string koreId, string reason, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Booking Classification Engine service interface.
    /// Classifies payments into booking categories.
    /// </summary>
    public interface IBookingClassificationService
    {
        /// <summary>
        /// Classifies a payment into a booking category.
        /// </summary>
        Task<BookingClassificationResult> ClassifyPaymentAsync(ClassifyPaymentRequest request, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets the target GL account for a booking class.
        /// </summary>
        string GetTargetGLAccount(string bookingClass);

        /// <summary>
        /// Validates a booking classification.
        /// </summary>
        Task<BookingValidationResult> ValidateClassificationAsync(string koreId, string bookingClass, CancellationToken cancellationToken = default);

        /// <summary>
        /// Flags a payment for human review due to classification issues.
        /// </summary>
        Task<BookingInstructionEntity> FlagForHumanReviewAsync(string koreId, string reason, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Reconciliation Engine service interface.
    /// Ensures continuous balance verification.
    /// </summary>
    public interface IReconciliationEngineService
    {
        /// <summary>
        /// Performs full chain reconciliation: Nostro → GL → Sub-ledgers
        /// </summary>
        Task<ReconciliationRecordEntity> PerformFullChainReconciliationAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Performs Nostro vs GL reconciliation.
        /// </summary>
        Task<ReconciliationRecordEntity> PerformNostroGLReconciliationAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Performs GL vs Sub-ledger reconciliation.
        /// </summary>
        Task<ReconciliationRecordEntity> PerformGLSubledgerReconciliationAsync(string koreId, CancellationToken cancellationToken = default);

        /// <summary>
        /// Gets aged reconciliation breaks.
        /// </summary>
        Task<IEnumerable<ReconciliationRecordEntity>> GetAgedBreaksAsync(TimeSpan maxAge, int limit = 100, CancellationToken cancellationToken = default);

        /// <summary>
        /// Resolves a reconciliation exception.
        /// </summary>
        Task<ReconciliationRecordEntity> ResolveExceptionAsync(Guid reconciliationId, ResolveExceptionRequest request, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Posting breach types for escalation.
    /// </summary>
    public enum PostingBreachType
    {
        GLNotPosted,
        SubledgerNotPosted,
        Both
    }
}
