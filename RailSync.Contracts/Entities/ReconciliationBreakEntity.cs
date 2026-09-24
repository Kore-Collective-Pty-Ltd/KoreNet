using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace RailSync.Module.Entities
{
    /// <summary>
    /// Reconciliation Break Entity - Tracks all breaks/exceptions requiring investigation.
    /// Implements aging, ownership, SLA tracking, and immutable audit trail.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [Table("reconciliation_break", Schema = "railsync")]
    [Index(nameof(BreakType))]
    [Index(nameof(Severity))]
    [Index(nameof(Status))]
    [Index(nameof(OwnerQueue))]
    [Index(nameof(OpenedAt))]
    [Index(nameof(SlaDeadline))]
    [Index(nameof(AgeBucket))]
    [Index(nameof(PaymentId))]
    [Index(nameof(Status), nameof(Severity))]
    [Index(nameof(Status), nameof(SlaDeadline))]
    [Index(nameof(OwnerQueue), nameof(Status))]
    public class ReconciliationBreakEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Human-readable break ID</summary>
        [Required]
        [Column("break_id")]
        [MaxLength(50)]
        public string BreakId { get; set; } = string.Empty;

        /// <summary>Type of reconciliation break</summary>
        [Required]
        [Column("break_type")]
        [MaxLength(50)]
        public string BreakType { get; set; } = string.Empty;

        /// <summary>Reference to canonical payment (optional - some breaks start unassigned)</summary>
        [Column("payment_id")]
        public Guid? PaymentId { get; set; }

        /// <summary>KoreID of the associated payment</summary>
        [Column("kore_id")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        /// <summary>Severity level (P0-P3)</summary>
        [Required]
        [Column("severity")]
        [MaxLength(10)]
        public string Severity { get; set; } = BreakSeverity.P2;

        /// <summary>Current status of the break</summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = BreakStatus.OPEN;

        /// <summary>Previous status (for audit)</summary>
        [Column("previous_status")]
        [MaxLength(30)]
        public string? PreviousStatus { get; set; }

        /// <summary>Owner queue responsible for resolution</summary>
        [Required]
        [Column("owner_queue")]
        [MaxLength(50)]
        public string OwnerQueue { get; set; } = OwnerQueues.OPS;

        /// <summary>Assigned user (if any)</summary>
        [Column("assigned_to")]
        [MaxLength(100)]
        public string? AssignedTo { get; set; }

        /// <summary>Timestamp when break was opened</summary>
        [Required]
        [Column("opened_at")]
        public DateTime OpenedAt { get; set; }

        /// <summary>SLA deadline for resolution</summary>
        [Required]
        [Column("sla_deadline")]
        public DateTime SlaDeadline { get; set; }

        /// <summary>Whether SLA has been breached</summary>
        [Required]
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>Timestamp when SLA was breached</summary>
        [Column("sla_breached_at")]
        public DateTime? SlaBreachedAt { get; set; }

        /// <summary>Age bucket for reporting</summary>
        [Required]
        [Column("age_bucket")]
        [MaxLength(20)]
        public string AgeBucket { get; set; } = AgeBuckets.LESS_THAN_1H;

        /// <summary>Break title/summary</summary>
        [Required]
        [Column("title")]
        [MaxLength(500)]
        public string Title { get; set; } = string.Empty;

        /// <summary>Detailed description of the break</summary>
        [Column("description")]
        [MaxLength(4000)]
        public string? Description { get; set; }

        /// <summary>Evidence bundle - artifact IDs, statement lines, message refs (JSON)</summary>
        [Column("evidence_bundle_json", TypeName = "jsonb")]
        public string? EvidenceBundleJson { get; set; }

        /// <summary>Expected amount</summary>
        [Column("expected_amount")]
        [Precision(20, 4)]
        public decimal? ExpectedAmount { get; set; }

        /// <summary>Actual amount observed</summary>
        [Column("actual_amount")]
        [Precision(20, 4)]
        public decimal? ActualAmount { get; set; }

        /// <summary>Amount variance</summary>
        [Column("amount_variance")]
        [Precision(20, 4)]
        public decimal? AmountVariance { get; set; }

        /// <summary>Currency</summary>
        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        /// <summary>Nostro account reference (if applicable)</summary>
        [Column("nostro_account_ref")]
        [MaxLength(100)]
        public string? NostroAccountRef { get; set; }

        /// <summary>GL account reference (if applicable)</summary>
        [Column("gl_account_ref")]
        [MaxLength(100)]
        public string? GlAccountRef { get; set; }

        /// <summary>Sub-ledger account reference (if applicable)</summary>
        [Column("subledger_account_ref")]
        [MaxLength(100)]
        public string? SubledgerAccountRef { get; set; }

        /// <summary>External event IDs related to this break (JSON array)</summary>
        [Column("external_event_ids_json")]
        public string? ExternalEventIdsJson { get; set; }

        /// <summary>Resolution notes (immutable audit trail)</summary>
        [Column("resolution_notes")]
        [MaxLength(4000)]
        public string? ResolutionNotes { get; set; }

        /// <summary>Resolution type</summary>
        [Column("resolution_type")]
        [MaxLength(50)]
        public string? ResolutionType { get; set; }

        /// <summary>Resolution reference (e.g., ticket ID, adjustment ID)</summary>
        [Column("resolution_reference")]
        [MaxLength(100)]
        public string? ResolutionReference { get; set; }

        /// <summary>Timestamp when break was resolved</summary>
        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        /// <summary>User who resolved the break</summary>
        [Column("resolved_by")]
        [MaxLength(100)]
        public string? ResolvedBy { get; set; }

        /// <summary>Escalation count</summary>
        [Required]
        [Column("escalation_count")]
        public int EscalationCount { get; set; } = 0;

        /// <summary>Last escalation timestamp</summary>
        [Column("last_escalated_at")]
        public DateTime? LastEscalatedAt { get; set; }

        /// <summary>Escalation history (JSON array)</summary>
        [Column("escalation_history_json")]
        public string? EscalationHistoryJson { get; set; }

        /// <summary>Audit trail of all status changes (JSON array)</summary>
        [Column("audit_trail_json", TypeName = "jsonb")]
        public string? AuditTrailJson { get; set; }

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

        /// <summary>Created by (system or user)</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>Updated by (system or user)</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to canonical payment</summary>
        [ForeignKey(nameof(PaymentId))]
        public virtual CanonicalPaymentEntity? Payment { get; set; }
    }

    /// <summary>Break type constants</summary>
    public static class BreakTypes
    {
        public const string NOSTRO_GL = "NOSTRO_GL";
        public const string GL_SUBLEDGER = "GL_SUBLEDGER";
        public const string RAIL_LEDGER = "RAIL_LEDGER";
        public const string AMOUNT_VARIANCE = "AMOUNT_VARIANCE";
        public const string UNMATCHED_ARTIFACT = "UNMATCHED_ARTIFACT";
        public const string DUPLICATE_SUSPECT = "DUPLICATE_SUSPECT";
        public const string REVERSAL_MISMATCH = "REVERSAL_MISMATCH";
        public const string MISSING_SETTLEMENT = "MISSING_SETTLEMENT";
        public const string MISSING_NOSTRO_CREDIT = "MISSING_NOSTRO_CREDIT";
        public const string MISSING_GL_POSTING = "MISSING_GL_POSTING";
        public const string MISSING_SUBLEDGER_POSTING = "MISSING_SUBLEDGER_POSTING";
        public const string SLA_BREACH = "SLA_BREACH";
        public const string UETR_MISMATCH = "UETR_MISMATCH";
        public const string VALUE_DATE_MISMATCH = "VALUE_DATE_MISMATCH";
        public const string BENEFICIARY_MISMATCH = "BENEFICIARY_MISMATCH";
    }

    /// <summary>Break severity constants (P0 = most critical)</summary>
    public static class BreakSeverity
    {
        public const string P0 = "P0";
        public const string P1 = "P1";
        public const string P2 = "P2";
        public const string P3 = "P3";

        public static int GetSlaHours(string severity) => severity switch
        {
            P0 => 1,
            P1 => 4,
            P2 => 24,
            P3 => 72,
            _ => 24
        };

        public static bool IsPagerWorthy(string severity) => severity == P0 || severity == P1;
    }

    /// <summary>Break status constants</summary>
    public static class BreakStatus
    {
        public const string OPEN = "OPEN";
        public const string IN_PROGRESS = "IN_PROGRESS";
        public const string PENDING_INFO = "PENDING_INFO";
        public const string RESOLVED = "RESOLVED";
        public const string WAIVED = "WAIVED";
        public const string ESCALATED = "ESCALATED";

        public static bool IsTerminal(string status) => status == RESOLVED || status == WAIVED;
    }

    /// <summary>Owner queue constants</summary>
    public static class OwnerQueues
    {
        public const string OPS = "OPS";
        public const string TREASURY = "TREASURY";
        public const string ENGINEERING = "ENGINEERING";
        public const string COMPLIANCE = "COMPLIANCE";
        public const string FINANCE = "FINANCE";
        public const string EXECUTIVE = "EXECUTIVE";
    }

    /// <summary>Age bucket constants for reporting</summary>
    public static class AgeBuckets
    {
        public const string LESS_THAN_1H = "<1H";
        public const string ONE_TO_4H = "1-4H";
        public const string FOUR_TO_24H = "4-24H";
        public const string ONE_TO_3D = "1-3D";
        public const string THREE_TO_7D = "3-7D";
        public const string GREATER_THAN_7D = ">7D";

        public static string GetBucket(TimeSpan age)
        {
            if (age.TotalHours < 1) return LESS_THAN_1H;
            if (age.TotalHours < 4) return ONE_TO_4H;
            if (age.TotalHours < 24) return FOUR_TO_24H;
            if (age.TotalDays < 3) return ONE_TO_3D;
            if (age.TotalDays < 7) return THREE_TO_7D;
            return GREATER_THAN_7D;
        }
    }

    /// <summary>Resolution type constants</summary>
    public static class ResolutionTypes
    {
        public const string MATCHED = "MATCHED";
        public const string ADJUSTED = "ADJUSTED";
        public const string WRITTEN_OFF = "WRITTEN_OFF";
        public const string REVERSED = "REVERSED";
        public const string DUPLICATE_CONFIRMED = "DUPLICATE_CONFIRMED";
        public const string FALSE_POSITIVE = "FALSE_POSITIVE";
        public const string MANUAL_OVERRIDE = "MANUAL_OVERRIDE";
        public const string SYSTEM_CORRECTED = "SYSTEM_CORRECTED";
    }
}
