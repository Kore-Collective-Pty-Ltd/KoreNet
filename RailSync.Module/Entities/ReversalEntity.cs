using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace RailSync.Module.Entities
{
    /// <summary>
    /// Reversal Entity - Tracks reversals, returns, and recalls with canonical types.
    /// Ensures reversals are not netted off until funds recovery evidence exists.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [Table("reversal", Schema = "railsync")]
    [Index(nameof(OriginalPaymentId))]
    [Index(nameof(ReversalType))]
    [Index(nameof(Status))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(RecoveryConfirmed))]
    public class ReversalEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Human-readable reversal ID</summary>
        [Required]
        [Column("reversal_id")]
        [MaxLength(50)]
        public string ReversalId { get; set; } = string.Empty;

        /// <summary>Reference to the original payment being reversed</summary>
        [Required]
        [Column("original_payment_id")]
        public Guid OriginalPaymentId { get; set; }

        /// <summary>KoreID of the original payment</summary>
        [Required]
        [Column("original_kore_id")]
        [MaxLength(100)]
        public string OriginalKoreId { get; set; } = string.Empty;

        /// <summary>Canonical reversal type</summary>
        [Required]
        [Column("reversal_type")]
        [MaxLength(50)]
        public string ReversalType { get; set; } = ReversalTypes.RETURN_POST_SETTLEMENT;

        /// <summary>Current status of the reversal</summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = ReversalStatus.INITIATED;

        /// <summary>Original amount being reversed</summary>
        [Required]
        [Column("original_amount")]
        [Precision(20, 4)]
        public decimal OriginalAmount { get; set; }

        /// <summary>Amount actually recovered (may differ due to fees)</summary>
        [Column("recovered_amount")]
        [Precision(20, 4)]
        public decimal? RecoveredAmount { get; set; }

        /// <summary>Currency</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        /// <summary>Reason for the reversal</summary>
        [Required]
        [Column("reason")]
        [MaxLength(500)]
        public string Reason { get; set; } = string.Empty;

        /// <summary>Reason code (SWIFT/ISO standard)</summary>
        [Column("reason_code")]
        [MaxLength(20)]
        public string? ReasonCode { get; set; }

        /// <summary>Whether funds recovery has been confirmed</summary>
        [Required]
        [Column("recovery_confirmed")]
        public bool RecoveryConfirmed { get; set; } = false;

        /// <summary>Timestamp when recovery was confirmed</summary>
        [Column("recovery_confirmed_at")]
        public DateTime? RecoveryConfirmedAt { get; set; }

        /// <summary>Evidence of recovery (statement line, credit advice, etc.)</summary>
        [Column("recovery_evidence_json", TypeName = "jsonb")]
        public string? RecoveryEvidenceJson { get; set; }

        /// <summary>External event ID that triggered the reversal</summary>
        [Column("trigger_event_id")]
        public Guid? TriggerEventId { get; set; }

        /// <summary>External event ID that confirmed recovery</summary>
        [Column("recovery_event_id")]
        public Guid? RecoveryEventId { get; set; }

        /// <summary>UETR of the reversal message (if applicable)</summary>
        [Column("reversal_uetr")]
        public Guid? ReversalUetr { get; set; }

        /// <summary>Reference from the reversing party</summary>
        [Column("reversal_reference")]
        [MaxLength(100)]
        public string? ReversalReference { get; set; }

        /// <summary>Party initiating the reversal</summary>
        [Column("initiating_party")]
        [MaxLength(255)]
        public string? InitiatingParty { get; set; }

        /// <summary>Whether ledger has been updated for this reversal</summary>
        [Required]
        [Column("ledger_updated")]
        public bool LedgerUpdated { get; set; } = false;

        /// <summary>Timestamp when ledger was updated</summary>
        [Column("ledger_updated_at")]
        public DateTime? LedgerUpdatedAt { get; set; }

        /// <summary>Break ID if a break was created for missing recovery</summary>
        [Column("break_id")]
        public Guid? BreakId { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to original payment</summary>
        [ForeignKey(nameof(OriginalPaymentId))]
        public virtual CanonicalPaymentEntity? OriginalPayment { get; set; }

        /// <summary>Navigation property to break (if any)</summary>
        [ForeignKey(nameof(BreakId))]
        public virtual ReconciliationBreakEntity? Break { get; set; }
    }

    /// <summary>Canonical reversal type constants</summary>
    public static class ReversalTypes
    {
        /// <summary>Rejection before settlement (funds never left)</summary>
        public const string REJECT_PRE_SETTLEMENT = "REJECT_PRE_SETTLEMENT";

        /// <summary>Return after settlement (funds being returned)</summary>
        public const string RETURN_POST_SETTLEMENT = "RETURN_POST_SETTLEMENT";

        /// <summary>Recall requested (awaiting response)</summary>
        public const string RECALL_REQUESTED = "RECALL_REQUESTED";

        /// <summary>Funds recovered (confirmed credit received)</summary>
        public const string FUNDS_RECOVERED = "FUNDS_RECOVERED";

        /// <summary>Partial return (only portion of funds returned)</summary>
        public const string PARTIAL_RETURN = "PARTIAL_RETURN";

        /// <summary>Chargeback (card-based reversal)</summary>
        public const string CHARGEBACK = "CHARGEBACK";

        /// <summary>Cancellation (before execution)</summary>
        public const string CANCELLATION = "CANCELLATION";
    }

    /// <summary>Reversal status constants</summary>
    public static class ReversalStatus
    {
        public const string INITIATED = "INITIATED";
        public const string PENDING_RECOVERY = "PENDING_RECOVERY";
        public const string RECOVERY_IN_PROGRESS = "RECOVERY_IN_PROGRESS";
        public const string RECOVERED = "RECOVERED";
        public const string PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED";
        public const string RECOVERY_FAILED = "RECOVERY_FAILED";
        public const string DISPUTED = "DISPUTED";
        public const string CLOSED = "CLOSED";
    }

    /// <summary>Standard reversal reason codes (SWIFT/ISO)</summary>
    public static class ReversalReasonCodes
    {
        public const string AC01 = "AC01"; // Incorrect Account Number
        public const string AC04 = "AC04"; // Closed Account Number
        public const string AC06 = "AC06"; // Blocked Account
        public const string AG01 = "AG01"; // Transaction Forbidden
        public const string AG02 = "AG02"; // Invalid Bank Operation Code
        public const string AM01 = "AM01"; // Zero Amount
        public const string AM02 = "AM02"; // Not Allowed Amount
        public const string AM04 = "AM04"; // Insufficient Funds
        public const string AM05 = "AM05"; // Duplication
        public const string AM09 = "AM09"; // Wrong Amount
        public const string BE01 = "BE01"; // Inconsistent With End Customer
        public const string BE04 = "BE04"; // Missing Creditor Address
        public const string CUST = "CUST"; // Requested By Customer
        public const string DUPL = "DUPL"; // Duplicate Payment
        public const string FRAD = "FRAD"; // Fraudulent Origin
        public const string MS02 = "MS02"; // Not Specified Reason Customer Generated
        public const string MS03 = "MS03"; // Not Specified Reason Agent Generated
        public const string RC01 = "RC01"; // Bank Identifier Incorrect
        public const string RR01 = "RR01"; // Missing Debtor Account Or Identification
        public const string RR02 = "RR02"; // Missing Debtor Name Or Address
        public const string RR03 = "RR03"; // Missing Creditor Name Or Address
        public const string RR04 = "RR04"; // Regulatory Reason
        public const string TECH = "TECH"; // Technical Problem
    }
}
