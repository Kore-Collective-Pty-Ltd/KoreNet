using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace PaymentFinality.Module.Entities
{
    /// <summary>
    /// Formal booking instruction object for explicit treasury booking.
    /// Every inbound payment must require a formal booking instruction specifying:
    /// - Posting GL account
    /// - Sub-ledger target
    /// - Asset classification
    /// - Legal ownership class
    /// - Compliance state
    /// 
    /// No implicit defaults. No silent routing to suspense.
    /// </summary>
    [Table("booking_instruction", Schema = "finality")]
    [Index(nameof(PaymentFinalityId))]
    [Index(nameof(KoreId))]
    [Index(nameof(Status))]
    [Index(nameof(CreatedAt))]
    public class BookingInstructionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment finality record</summary>
        [Required]
        [Column("payment_finality_id")]
        public Guid PaymentFinalityId { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Correlation ID for distributed tracing</summary>
        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        #region Booking Specification (Mandatory Fields)

        /// <summary>
        /// Target GL account for posting.
        /// REQUIRED - no implicit defaults.
        /// </summary>
        [Required]
        [Column("posting_gl_account")]
        [MaxLength(50)]
        public string PostingGLAccount { get; set; } = string.Empty;

        /// <summary>
        /// Target sub-ledger for customer credit.
        /// REQUIRED - no implicit defaults.
        /// </summary>
        [Required]
        [Column("subledger_target")]
        [MaxLength(100)]
        public string SubledgerTarget { get; set; } = string.Empty;

        /// <summary>
        /// Asset classification: DEPOSIT, ESCROW, TRUST, INVESTMENT, INTERCOMPANY
        /// REQUIRED - no implicit defaults.
        /// </summary>
        [Required]
        [Column("asset_classification")]
        [MaxLength(30)]
        public string AssetClassification { get; set; } = string.Empty;

        /// <summary>
        /// Legal ownership class.
        /// REQUIRED - no implicit defaults.
        /// </summary>
        [Required]
        [Column("legal_ownership_class")]
        [MaxLength(50)]
        public string LegalOwnershipClass { get; set; } = string.Empty;

        /// <summary>
        /// Compliance state: PENDING, CLEARED, BLOCKED, REVIEW_REQUIRED
        /// REQUIRED - no implicit defaults.
        /// </summary>
        [Required]
        [Column("compliance_state")]
        [MaxLength(30)]
        public string ComplianceState { get; set; } = "PENDING";

        #endregion

        #region Booking Classification

        /// <summary>
        /// Booking classification: CUSTOMER_DEPOSIT, ESCROW, TREASURY_INVESTMENT, INTERCOMPANY, UNKNOWN
        /// </summary>
        [Required]
        [Column("booking_class")]
        [MaxLength(30)]
        public string BookingClass { get; set; } = BookingClassification.UNKNOWN;

        /// <summary>
        /// Whether this booking requires human review.
        /// True if classification is UNKNOWN or compliance state is REVIEW_REQUIRED.
        /// </summary>
        [Column("requires_human_review")]
        public bool RequiresHumanReview { get; set; } = false;

        /// <summary>Human review completed</summary>
        [Column("human_review_completed")]
        public bool HumanReviewCompleted { get; set; } = false;

        /// <summary>Human reviewer ID</summary>
        [Column("reviewed_by")]
        [MaxLength(100)]
        public string? ReviewedBy { get; set; }

        /// <summary>Human review timestamp</summary>
        [Column("reviewed_at")]
        public DateTime? ReviewedAt { get; set; }

        /// <summary>Human review notes</summary>
        [Column("review_notes")]
        [MaxLength(1000)]
        public string? ReviewNotes { get; set; }

        /// <summary>Reason for human review requirement</summary>
        [Column("human_review_reason")]
        [MaxLength(500)]
        public string? HumanReviewReason { get; set; }

        #endregion

        #region Amount and Currency

        /// <summary>Booking amount</summary>
        [Required]
        [Column("amount")]
        [Precision(38, 4)]
        public decimal Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "USD";

        /// <summary>Value date for booking</summary>
        [Column("value_date")]
        public DateTime? ValueDate { get; set; }

        #endregion

        #region Status and Validation

        /// <summary>
        /// Booking instruction status: PENDING, VALIDATED, APPROVED, REJECTED, EXECUTED
        /// </summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = BookingInstructionStatus.PENDING;

        /// <summary>Validation completed</summary>
        [Column("validated")]
        public bool Validated { get; set; } = false;

        /// <summary>Validation timestamp</summary>
        [Column("validated_at")]
        public DateTime? ValidatedAt { get; set; }

        /// <summary>Validation errors as JSON array</summary>
        [Column("validation_errors", TypeName = "jsonb")]
        public string? ValidationErrors { get; set; }

        /// <summary>Approval completed</summary>
        [Column("approved")]
        public bool Approved { get; set; } = false;

        /// <summary>Approver ID</summary>
        [Column("approved_by")]
        [MaxLength(100)]
        public string? ApprovedBy { get; set; }

        /// <summary>Approval timestamp</summary>
        [Column("approved_at")]
        public DateTime? ApprovedAt { get; set; }

        /// <summary>Rejection reason if rejected</summary>
        [Column("rejection_reason")]
        [MaxLength(500)]
        public string? RejectionReason { get; set; }

        #endregion

        #region Execution

        /// <summary>Booking executed</summary>
        [Column("executed")]
        public bool Executed { get; set; } = false;

        /// <summary>Execution timestamp</summary>
        [Column("executed_at")]
        public DateTime? ExecutedAt { get; set; }

        /// <summary>GL posting reference from execution</summary>
        [Column("gl_posting_ref")]
        [MaxLength(100)]
        public string? GLPostingRef { get; set; }

        /// <summary>Sub-ledger posting reference from execution</summary>
        [Column("subledger_posting_ref")]
        [MaxLength(100)]
        public string? SubledgerPostingRef { get; set; }

        #endregion

        #region Source Information

        /// <summary>Source of the booking instruction</summary>
        [Column("source")]
        [MaxLength(50)]
        public string? Source { get; set; }

        /// <summary>Source reference</summary>
        [Column("source_reference")]
        [MaxLength(100)]
        public string? SourceReference { get; set; }

        /// <summary>Originator name</summary>
        [Column("originator_name")]
        [MaxLength(255)]
        public string? OriginatorName { get; set; }

        /// <summary>Originator account</summary>
        [Column("originator_account")]
        [MaxLength(100)]
        public string? OriginatorAccount { get; set; }

        /// <summary>Beneficiary name</summary>
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        /// <summary>Beneficiary account</summary>
        [Column("beneficiary_account")]
        [MaxLength(100)]
        public string? BeneficiaryAccount { get; set; }

        #endregion

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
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

        /// <summary>Navigation property to PaymentFinality</summary>
        [ForeignKey(nameof(PaymentFinalityId))]
        public virtual PaymentFinalityEntity? PaymentFinality { get; set; }
    }

    /// <summary>
    /// Booking instruction status values.
    /// </summary>
    public static class BookingInstructionStatus
    {
        public const string PENDING = "PENDING";
        public const string VALIDATED = "VALIDATED";
        public const string APPROVED = "APPROVED";
        public const string REJECTED = "REJECTED";
        public const string EXECUTED = "EXECUTED";

        public static readonly string[] AllStatuses = new[]
        {
            PENDING, VALIDATED, APPROVED, REJECTED, EXECUTED
        };

        public static bool IsValidStatus(string status) => AllStatuses.Contains(status);
    }

    /// <summary>
    /// Asset classification values for booking instructions.
    /// </summary>
    public static class AssetClassifications
    {
        public const string DEPOSIT = "DEPOSIT";
        public const string ESCROW = "ESCROW";
        public const string TRUST = "TRUST";
        public const string INVESTMENT = "INVESTMENT";
        public const string INTERCOMPANY = "INTERCOMPANY";

        public static readonly string[] AllClassifications = new[]
        {
            DEPOSIT, ESCROW, TRUST, INVESTMENT, INTERCOMPANY
        };

        public static bool IsValidClassification(string classification) => AllClassifications.Contains(classification);
    }

    /// <summary>
    /// Legal ownership class values.
    /// </summary>
    public static class LegalOwnershipClasses
    {
        public const string CUSTOMER_OWNED = "CUSTOMER_OWNED";
        public const string ESCROW_HELD = "ESCROW_HELD";
        public const string TRUST_HELD = "TRUST_HELD";
        public const string COMPANY_OWNED = "COMPANY_OWNED";
        public const string PENDING_DETERMINATION = "PENDING_DETERMINATION";

        // Aliases for service compatibility
        public const string CUSTOMER = "CUSTOMER_OWNED";
        public const string TRUST = "TRUST_HELD";
        public const string CORPORATE = "COMPANY_OWNED";
        public const string PENDING = "PENDING_DETERMINATION";

        public static readonly string[] AllClasses = new[]
        {
            CUSTOMER_OWNED, ESCROW_HELD, TRUST_HELD, COMPANY_OWNED, PENDING_DETERMINATION
        };

        public static bool IsValidClass(string ownershipClass) => AllClasses.Contains(ownershipClass);
    }

    /// <summary>
    /// Compliance state values.
    /// </summary>
    public static class ComplianceStates
    {
        public const string PENDING = "PENDING";
        public const string CLEARED = "CLEARED";
        public const string BLOCKED = "BLOCKED";
        public const string REVIEW_REQUIRED = "REVIEW_REQUIRED";

        public static readonly string[] AllStates = new[]
        {
            PENDING, CLEARED, BLOCKED, REVIEW_REQUIRED
        };

        public static bool IsValidState(string state) => AllStates.Contains(state);
    }
}
