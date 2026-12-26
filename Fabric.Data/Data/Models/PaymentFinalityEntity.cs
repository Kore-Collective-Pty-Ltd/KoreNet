using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data.Models
{
    /// <summary>
    /// Core entity for Payment Finality tracking.
    /// Implements the mandatory 9-state payment finality state machine.
    /// 
    /// CEO-Level Truth: This is not a payments system. This is a financial truth enforcement system.
    /// Its job is not to move money. Its job is to prevent the company from lying to itself about money.
    /// 
    /// Rule: No payment is "done" unless:
    /// - A GL credit exists, AND
    /// - A customer sub-ledger credit exists, AND
    /// - Both are reconciled to an external settlement artifact.
    /// Anything else is a pending illusion.
    /// </summary>
    [Table("payment_finality", Schema = "finality")]
    [Index(nameof(KoreId), IsUnique = true)]
    [Index(nameof(UETR))]
    [Index(nameof(CurrentState))]
    [Index(nameof(EconomicallyFinal))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(Rail), nameof(CurrentState))]
    public class PaymentFinalityEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>KoreNet unique transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Correlation ID for distributed tracing</summary>
        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        /// <summary>SWIFT/ISO 20022 Unique End-to-end Transaction Reference</summary>
        [Column("uetr")]
        public Guid? UETR { get; set; }

        /// <summary>Transaction Reference Number</summary>
        [Column("trn")]
        [MaxLength(50)]
        public string? TRN { get; set; }

        /// <summary>
        /// Current state in the mandatory 9-state finality machine.
        /// States: INITIATED → INSTRUCTION_ACCEPTED → INTERBANK_SETTLED → NOSTRO_CONFIRMED → 
        ///         TREASURY_BOOKED → GL_POSTED → SUBLEDGER_POSTED → RECONCILED → ECONOMICALLY_FINAL
        /// </summary>
        [Required]
        [Column("current_state")]
        [MaxLength(50)]
        public string CurrentState { get; set; } = PaymentFinalityStates.INITIATED;

        /// <summary>Previous state for audit trail</summary>
        [Column("previous_state")]
        [MaxLength(50)]
        public string? PreviousState { get; set; }

        /// <summary>Timestamp when current state was entered</summary>
        [Required]
        [Column("state_entered_at")]
        public DateTime StateEnteredAt { get; set; }

        /// <summary>Payment rail type: SWIFT, FEDWIRE, CHIPS, SEPA, TARGET2, RTGS, ACH, CRYPTO</summary>
        [Required]
        [Column("rail")]
        [MaxLength(20)]
        public string Rail { get; set; } = "SWIFT";

        /// <summary>Payment amount</summary>
        [Required]
        [Column("amount")]
        [Precision(38, 4)]
        public decimal Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "USD";

        /// <summary>Value date for settlement</summary>
        [Column("value_date")]
        public DateTime? ValueDate { get; set; }

        #region Booking Classification (Explicit Treasury Booking)

        /// <summary>
        /// Booking classification: CUSTOMER_DEPOSIT, ESCROW, TREASURY_INVESTMENT, INTERCOMPANY, UNKNOWN
        /// No implicit defaults. No silent routing to suspense.
        /// </summary>
        [Required]
        [Column("booking_class")]
        [MaxLength(30)]
        public string BookingClass { get; set; } = BookingClassification.UNKNOWN;

        /// <summary>Target GL account for posting</summary>
        [Column("posting_gl_account")]
        [MaxLength(50)]
        public string? PostingGLAccount { get; set; }

        /// <summary>Target sub-ledger for customer credit</summary>
        [Column("subledger_target")]
        [MaxLength(100)]
        public string? SubledgerTarget { get; set; }

        /// <summary>Asset classification: DEPOSIT, ESCROW, TRUST, INVESTMENT, INTERCOMPANY</summary>
        [Column("asset_classification")]
        [MaxLength(30)]
        public string? AssetClassification { get; set; }

        /// <summary>Legal ownership class</summary>
        [Column("legal_ownership_class")]
        [MaxLength(50)]
        public string? LegalOwnershipClass { get; set; }

        /// <summary>Compliance state: PENDING, CLEARED, BLOCKED, REVIEW_REQUIRED</summary>
        [Column("compliance_state")]
        [MaxLength(30)]
        public string ComplianceState { get; set; } = "PENDING";

        #endregion

        #region Settlement Tracking

        /// <summary>Interbank settlement confirmed</summary>
        [Column("interbank_settled")]
        public bool InterbankSettled { get; set; } = false;

        /// <summary>Interbank settlement timestamp</summary>
        [Column("interbank_settled_at")]
        public DateTime? InterbankSettledAt { get; set; }

        /// <summary>Interbank settlement reference (IMAD/OMAD for Fedwire, etc.)</summary>
        [Column("interbank_settlement_ref")]
        [MaxLength(100)]
        public string? InterbankSettlementRef { get; set; }

        /// <summary>Processor reference from payment processor</summary>
        [Column("processor_reference")]
        [MaxLength(100)]
        public string? ProcessorReference { get; set; }

        /// <summary>Instruction accepted timestamp</summary>
        [Column("instruction_accepted_at")]
        public DateTime? InstructionAcceptedAt { get; set; }

        /// <summary>Nostro account confirmed</summary>
        [Column("nostro_confirmed")]
        public bool NostroConfirmed { get; set; } = false;

        /// <summary>Nostro confirmation timestamp</summary>
        [Column("nostro_confirmed_at")]
        public DateTime? NostroConfirmedAt { get; set; }

        /// <summary>Nostro account reference</summary>
        [Column("nostro_account_ref")]
        [MaxLength(100)]
        public string? NostroAccountRef { get; set; }

        /// <summary>Nostro statement reference</summary>
        [Column("nostro_statement_ref")]
        [MaxLength(100)]
        public string? NostroStatementRef { get; set; }

        /// <summary>Settlement reference (alias for service compatibility)</summary>
        [Column("settlement_reference")]
        [MaxLength(100)]
        public string? SettlementReference { get; set; }

        /// <summary>Settlement system (SWIFT, FEDWIRE, CHIPS, etc.)</summary>
        [Column("settlement_system")]
        [MaxLength(50)]
        public string? SettlementSystem { get; set; }

        /// <summary>Settlement artifact type (MT202, IMAD, etc.)</summary>
        [Column("settlement_artifact_type")]
        [MaxLength(50)]
        public string? SettlementArtifactType { get; set; }

        /// <summary>Settlement artifact hash for integrity verification</summary>
        [Column("settlement_artifact_hash")]
        [MaxLength(128)]
        public string? SettlementArtifactHash { get; set; }

        #endregion

        #region Posting Tracking

        /// <summary>Treasury booking completed</summary>
        [Column("treasury_booked")]
        public bool TreasuryBooked { get; set; } = false;

        /// <summary>Treasury booking timestamp</summary>
        [Column("treasury_booked_at")]
        public DateTime? TreasuryBookedAt { get; set; }

        /// <summary>Treasury booking reference</summary>
        [Column("treasury_booking_ref")]
        [MaxLength(100)]
        public string? TreasuryBookingRef { get; set; }

        /// <summary>GL posted</summary>
        [Column("gl_posted")]
        public bool GLPosted { get; set; } = false;

        /// <summary>GL posting timestamp</summary>
        [Column("gl_posted_at")]
        public DateTime? GLPostedAt { get; set; }

        /// <summary>GL posting reference</summary>
        [Column("gl_posting_ref")]
        [MaxLength(100)]
        public string? GLPostingRef { get; set; }

        /// <summary>Sub-ledger posted</summary>
        [Column("subledger_posted")]
        public bool SubledgerPosted { get; set; } = false;

        /// <summary>Sub-ledger posting timestamp</summary>
        [Column("subledger_posted_at")]
        public DateTime? SubledgerPostedAt { get; set; }

        /// <summary>Sub-ledger posting reference</summary>
        [Column("subledger_posting_ref")]
        [MaxLength(100)]
        public string? SubledgerPostingRef { get; set; }

        #endregion

        #region Reconciliation Tracking

        /// <summary>Reconciliation completed</summary>
        [Column("reconciled")]
        public bool Reconciled { get; set; } = false;

        /// <summary>Reconciliation timestamp</summary>
        [Column("reconciled_at")]
        public DateTime? ReconciledAt { get; set; }

        /// <summary>Reconciliation reference</summary>
        [Column("reconciliation_ref")]
        [MaxLength(100)]
        public string? ReconciliationRef { get; set; }

        /// <summary>Nostro balance matches GL balance</summary>
        [Column("nostro_gl_balanced")]
        public bool NostroGLBalanced { get; set; } = false;

        /// <summary>GL balance matches sum of sub-ledgers</summary>
        [Column("gl_subledger_balanced")]
        public bool GLSubledgerBalanced { get; set; } = false;

        #endregion

        #region Economic Finality Gate

        /// <summary>
        /// ECONOMICALLY_FINAL: The ultimate truth flag.
        /// Only true when ALL conditions are met:
        /// - Client can withdraw funds
        /// - Client can pledge/collateralize
        /// - Funds are visible in client portal
        /// - Funds are not reversible
        /// - Legal ownership is established
        /// </summary>
        [Required]
        [Column("economically_final")]
        public bool EconomicallyFinal { get; set; } = false;

        /// <summary>Timestamp when economic finality was achieved</summary>
        [Column("economically_final_at")]
        public DateTime? EconomicallyFinalAt { get; set; }

        /// <summary>Client can withdraw funds</summary>
        [Column("client_can_withdraw")]
        public bool ClientCanWithdraw { get; set; } = false;

        /// <summary>Client can pledge/collateralize</summary>
        [Column("client_can_pledge")]
        public bool ClientCanPledge { get; set; } = false;

        /// <summary>Funds visible in client portal</summary>
        [Column("funds_visible_in_portal")]
        public bool FundsVisibleInPortal { get; set; } = false;

        /// <summary>Funds are not reversible</summary>
        [Column("funds_not_reversible")]
        public bool FundsNotReversible { get; set; } = false;

        /// <summary>Legal ownership established</summary>
        [Column("legal_ownership_established")]
        public bool LegalOwnershipEstablished { get; set; } = false;

        /// <summary>Legal ownership timestamp</summary>
        [Column("legal_ownership_at")]
        public DateTime? LegalOwnershipAt { get; set; }

        /// <summary>Legal ownership reference</summary>
        [Column("legal_ownership_ref")]
        [MaxLength(100)]
        public string? LegalOwnershipRef { get; set; }

        /// <summary>Legal ownership established timestamp (alias)</summary>
        [Column("legal_ownership_established_at")]
        public DateTime? LegalOwnershipEstablishedAt { get; set; }

        /// <summary>Customer status frozen by Posting Sentinel</summary>
        [Column("customer_status_frozen")]
        public bool CustomerStatusFrozen { get; set; } = false;

        #endregion

        #region SLA and Escalation

        /// <summary>SLA deadline for interbank settlement</summary>
        [Column("sla_interbank_deadline")]
        public DateTime? SlaInterbankDeadline { get; set; }

        /// <summary>Interbank SLA deadline (alias for service compatibility)</summary>
        [Column("interbank_sla_deadline")]
        public DateTime? InterbankSlaDeadline { get; set; }

        /// <summary>SLA deadline for GL posting</summary>
        [Column("sla_gl_posting_deadline")]
        public DateTime? SlaGLPostingDeadline { get; set; }

        /// <summary>GL posting SLA deadline (alias for service compatibility)</summary>
        [Column("gl_posting_sla_deadline")]
        public DateTime? GLPostingSlaDeadline { get; set; }

        /// <summary>SLA deadline for sub-ledger posting</summary>
        [Column("sla_subledger_deadline")]
        public DateTime? SlaSubledgerDeadline { get; set; }

        /// <summary>Sub-ledger SLA deadline (alias for service compatibility)</summary>
        [Column("subledger_sla_deadline")]
        public DateTime? SubledgerSlaDeadline { get; set; }

        /// <summary>SLA deadline for reconciliation</summary>
        [Column("sla_reconciliation_deadline")]
        public DateTime? SlaReconciliationDeadline { get; set; }

        /// <summary>Reconciliation SLA deadline (alias for service compatibility)</summary>
        [Column("reconciliation_sla_deadline")]
        public DateTime? ReconciliationSlaDeadline { get; set; }

        /// <summary>SLA breached flag</summary>
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>SLA breach type</summary>
        [Column("sla_breach_type")]
        [MaxLength(50)]
        public string? SlaBreachType { get; set; }

        /// <summary>SLA breach timestamp</summary>
        [Column("sla_breached_at")]
        public DateTime? SlaBreachedAt { get; set; }

        /// <summary>Current escalation level (0-5)</summary>
        [Column("escalation_level")]
        public int EscalationLevel { get; set; } = 0;

        /// <summary>Escalation timestamp</summary>
        [Column("escalated_at")]
        public DateTime? EscalatedAt { get; set; }

        #endregion

        #region Participant Information

        /// <summary>Source vault ID</summary>
        [Column("source_vault_id")]
        [MaxLength(100)]
        public string? SourceVaultId { get; set; }

        /// <summary>Target vault ID</summary>
        [Column("target_vault_id")]
        [MaxLength(100)]
        public string? TargetVaultId { get; set; }

        /// <summary>Sender institution SWIFT/BIC</summary>
        [Column("sender_institution")]
        [MaxLength(11)]
        public string? SenderInstitution { get; set; }

        /// <summary>Receiver institution SWIFT/BIC</summary>
        [Column("receiver_institution")]
        [MaxLength(11)]
        public string? ReceiverInstitution { get; set; }

        /// <summary>Beneficiary name</summary>
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        /// <summary>Beneficiary account (masked)</summary>
        [Column("beneficiary_account")]
        [MaxLength(100)]
        public string? BeneficiaryAccount { get; set; }

        /// <summary>Customer ID for portal visibility and ownership</summary>
        [Column("customer_id")]
        [MaxLength(100)]
        public string? CustomerId { get; set; }

        #endregion

        #region Settlement Artifact Data

        /// <summary>Settlement artifact raw data</summary>
        [Column("settlement_artifact_data")]
        public byte[]? SettlementArtifactData { get; set; }

        /// <summary>Fedwire IMAD (Input Message Accountability Data)</summary>
        [Column("imad")]
        [MaxLength(50)]
        public string? IMAD { get; set; }

        /// <summary>Fedwire OMAD (Output Message Accountability Data)</summary>
        [Column("omad")]
        [MaxLength(50)]
        public string? OMAD { get; set; }

        /// <summary>CHIPS reference number</summary>
        [Column("chips_ref")]
        [MaxLength(50)]
        public string? ChipsRef { get; set; }

        /// <summary>Legal basis for ownership</summary>
        [Column("legal_basis")]
        [MaxLength(100)]
        public string? LegalBasis { get; set; }

        /// <summary>Portal visibility flag</summary>
        [Column("is_visible_in_portal")]
        public bool? IsVisibleInPortal { get; set; } = false;

        /// <summary>Portal visibility updated timestamp</summary>
        [Column("portal_visibility_updated_at")]
        public DateTime? PortalVisibilityUpdatedAt { get; set; }

        #endregion

        #region Audit and Metadata

        /// <summary>State transition count</summary>
        [Column("transition_count")]
        public int TransitionCount { get; set; } = 0;

        /// <summary>Evidence pack ID</summary>
        [Column("evidence_pack_id")]
        public Guid? EvidencePackId { get; set; }

        /// <summary>Booking instruction ID</summary>
        [Column("booking_instruction_id")]
        public Guid? BookingInstructionId { get; set; }

        /// <summary>Reconciliation record ID</summary>
        [Column("reconciliation_record_id")]
        public Guid? ReconciliationRecordId { get; set; }

        /// <summary>Audit hash for integrity verification</summary>
        [Column("audit_hash")]
        [MaxLength(128)]
        public string? AuditHash { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>User/system that created this record</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>User/system that last updated this record</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        #endregion
    }

    /// <summary>
    /// Mandatory 9-state Payment Finality State Machine.
    /// No skipping states. No "success" before ECONOMICALLY_FINAL.
    /// </summary>
    public static class PaymentFinalityStates
    {
        /// <summary>Payment instruction created</summary>
        public const string INITIATED = "INITIATED";

        /// <summary>Instruction accepted by payment processor</summary>
        public const string INSTRUCTION_ACCEPTED = "INSTRUCTION_ACCEPTED";

        /// <summary>Interbank settlement confirmed (MT202/CHIPS/Fedwire)</summary>
        public const string INTERBANK_SETTLED = "INTERBANK_SETTLED";

        /// <summary>Nostro account credit confirmed</summary>
        public const string NOSTRO_CONFIRMED = "NOSTRO_CONFIRMED";

        /// <summary>Treasury booking completed</summary>
        public const string TREASURY_BOOKED = "TREASURY_BOOKED";

        /// <summary>General Ledger posting completed</summary>
        public const string GL_POSTED = "GL_POSTED";

        /// <summary>Customer sub-ledger posting completed</summary>
        public const string SUBLEDGER_POSTED = "SUBLEDGER_POSTED";

        /// <summary>All balances reconciled</summary>
        public const string RECONCILED = "RECONCILED";

        /// <summary>
        /// ECONOMICALLY_FINAL: The only state where money is real.
        /// Client can withdraw, pledge, and legally owns the funds.
        /// </summary>
        public const string ECONOMICALLY_FINAL = "ECONOMICALLY_FINAL";

        // ── Terminal non-settlement states ──────────────────────────────────
        // Side exits off the strict linear chain, reachable ONLY from INITIATED
        // or INSTRUCTION_ACCEPTED while interbank_settled == false, and ONLY via
        // the termination endpoint with a non-empty evidence reference. They are
        // the honest recording of non-settlement — they never fabricate
        // settlement and are never re-monitored, re-projected or resurrected.

        /// <summary>Terminal: cancelled before any bank-side processing (e.g. test traffic)</summary>
        public const string CANCELLED = "CANCELLED";

        /// <summary>Terminal: expired — the instruction can never be delivered, no settlement will ever occur</summary>
        public const string EXPIRED = "EXPIRED";

        /// <summary>Terminal: failed before dispatch — the instruction never reached the bank</summary>
        public const string FAILED = "FAILED";

        /// <summary>Terminal: rejected or returned before settlement — no value was ever transferred</summary>
        public const string REJECTED_OR_RETURNED = "REJECTED_OR_RETURNED";

        /// <summary>
        /// Terminal non-settlement states. These are side exits off the linear
        /// chain — deliberately NOT part of <see cref="AllStates"/>/<see cref="StateOrder"/>
        /// so the strict +1 forward progression is unchanged.
        /// </summary>
        public static readonly string[] TerminalStates = new[]
        {
            CANCELLED,
            EXPIRED,
            FAILED,
            REJECTED_OR_RETURNED
        };

        /// <summary>True when the state is a terminal non-settlement state.</summary>
        public static bool IsTerminalState(string state) => TerminalStates.Contains(state);

        /// <summary>All valid states in order</summary>
        public static readonly string[] AllStates = new[]
        {
            INITIATED,
            INSTRUCTION_ACCEPTED,
            INTERBANK_SETTLED,
            NOSTRO_CONFIRMED,
            TREASURY_BOOKED,
            GL_POSTED,
            SUBLEDGER_POSTED,
            RECONCILED,
            ECONOMICALLY_FINAL
        };

        /// <summary>State order for validation</summary>
        public static readonly Dictionary<string, int> StateOrder = new()
        {
            { INITIATED, 0 },
            { INSTRUCTION_ACCEPTED, 1 },
            { INTERBANK_SETTLED, 2 },
            { NOSTRO_CONFIRMED, 3 },
            { TREASURY_BOOKED, 4 },
            { GL_POSTED, 5 },
            { SUBLEDGER_POSTED, 6 },
            { RECONCILED, 7 },
            { ECONOMICALLY_FINAL, 8 }
        };

        public static bool IsValidState(string state) => StateOrder.ContainsKey(state) || IsTerminalState(state);

        public static bool CanTransition(string fromState, string toState)
        {
            if (!StateOrder.TryGetValue(fromState, out var fromOrder) ||
                !StateOrder.TryGetValue(toState, out var toOrder))
                return false;

            // Can only move forward by exactly one state (no skipping)
            return toOrder == fromOrder + 1;
        }

        public static string? GetNextState(string currentState)
        {
            if (!StateOrder.TryGetValue(currentState, out var order))
                return null;

            var nextOrder = order + 1;
            return AllStates.FirstOrDefault(s => StateOrder[s] == nextOrder);
        }

        public static bool IsFinalState(string state) => state == ECONOMICALLY_FINAL || IsTerminalState(state);
    }

    /// <summary>
    /// Booking classification for explicit treasury booking.
    /// Every inbound payment must be classified. No implicit defaults.
    /// </summary>
    public static class BookingClassification
    {
        /// <summary>Customer deposit - goes to Retail GL</summary>
        public const string CUSTOMER_DEPOSIT = "CUSTOMER_DEPOSIT";

        /// <summary>Escrow - goes to Trust GL</summary>
        public const string ESCROW = "ESCROW";

        /// <summary>Treasury investment - goes to Treasury GL</summary>
        public const string TREASURY_INVESTMENT = "TREASURY_INVESTMENT";

        /// <summary>Intercompany transfer - goes to House GL</summary>
        public const string INTERCOMPANY = "INTERCOMPANY";

        /// <summary>Unknown - goes to Suspense (HARD ALERT)</summary>
        public const string UNKNOWN = "UNKNOWN";

        public static readonly string[] AllClasses = new[]
        {
            CUSTOMER_DEPOSIT,
            ESCROW,
            TREASURY_INVESTMENT,
            INTERCOMPANY,
            UNKNOWN
        };

        public static bool IsValidClass(string bookingClass) => AllClasses.Contains(bookingClass);

        /// <summary>
        /// Get the target GL account for a booking class.
        /// </summary>
        public static string GetTargetGL(string bookingClass) => bookingClass switch
        {
            CUSTOMER_DEPOSIT => "GL-RETAIL-DEPOSITS",
            ESCROW => "GL-TRUST-ESCROW",
            TREASURY_INVESTMENT => "GL-TREASURY-INVESTMENTS",
            INTERCOMPANY => "GL-HOUSE-INTERCOMPANY",
            UNKNOWN => "GL-SUSPENSE-UNCLASSIFIED",
            _ => "GL-SUSPENSE-UNCLASSIFIED"
        };
    }

    /// <summary>
    /// Payment rails supported by the finality orchestrator.
    /// </summary>
    public static class PaymentRails
    {
        public const string USETTL = "USETTL";
        public const string SWIFT = "SWIFT";
        public const string FEDWIRE = "FEDWIRE";
        public const string CHIPS = "CHIPS";
        public const string SEPA = "SEPA";
        public const string TARGET2 = "TARGET2";
        public const string RTGS = "RTGS";
        public const string ACH = "ACH";
        public const string CRYPTO = "CRYPTO";

        public static readonly string[] AllRails = new[]
        {
            USETTL, SWIFT, FEDWIRE, CHIPS, SEPA, TARGET2, RTGS, ACH, CRYPTO
        };

        public static bool IsValidRail(string rail) => AllRails.Contains(rail);
    }
}
