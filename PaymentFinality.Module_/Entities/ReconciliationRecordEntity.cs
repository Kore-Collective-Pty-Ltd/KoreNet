using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace PaymentFinality.Module.Entities
{
    /// <summary>
    /// Reconciliation record for continuous balance verification.
    /// Ensures:
    /// - Nostro balance = GL balance
    /// - GL balance = Sum of sub-ledgers
    /// - No aged breaks > defined SLA
    /// 
    /// All mismatches produce exception records, aging timers, and immutable audit logs.
    /// </summary>
    [Table("reconciliation_record", Schema = "finality")]
    [Index(nameof(PaymentFinalityId))]
    [Index(nameof(KoreId))]
    [Index(nameof(ReconciliationType))]
    [Index(nameof(Status))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(HasMismatch))]
    public class ReconciliationRecordEntity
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

        /// <summary>
        /// Reconciliation type: NOSTRO_GL, GL_SUBLEDGER, FULL_CHAIN
        /// </summary>
        [Required]
        [Column("reconciliation_type")]
        [MaxLength(30)]
        public string ReconciliationType { get; set; } = ReconciliationTypes.FULL_CHAIN;

        #region Nostro Reconciliation

        /// <summary>Nostro account reference</summary>
        [Column("nostro_account_ref")]
        [MaxLength(100)]
        public string? NostroAccountRef { get; set; }

        /// <summary>Nostro balance at reconciliation time</summary>
        [Column("nostro_balance")]
        [Precision(38, 4)]
        public decimal? NostroBalance { get; set; }

        /// <summary>Nostro balance timestamp</summary>
        [Column("nostro_balance_at")]
        public DateTime? NostroBalanceAt { get; set; }

        /// <summary>Nostro statement reference</summary>
        [Column("nostro_statement_ref")]
        [MaxLength(100)]
        public string? NostroStatementRef { get; set; }

        #endregion

        #region GL Reconciliation

        /// <summary>GL account reference</summary>
        [Column("gl_account_ref")]
        [MaxLength(50)]
        public string? GLAccountRef { get; set; }

        /// <summary>GL balance at reconciliation time</summary>
        [Column("gl_balance")]
        [Precision(38, 4)]
        public decimal? GLBalance { get; set; }

        /// <summary>GL balance timestamp</summary>
        [Column("gl_balance_at")]
        public DateTime? GLBalanceAt { get; set; }

        /// <summary>GL posting reference</summary>
        [Column("gl_posting_ref")]
        [MaxLength(100)]
        public string? GLPostingRef { get; set; }

        #endregion

        #region Sub-ledger Reconciliation

        /// <summary>Sub-ledger account reference</summary>
        [Column("subledger_account_ref")]
        [MaxLength(100)]
        public string? SubledgerAccountRef { get; set; }

        /// <summary>Sub-ledger balance at reconciliation time</summary>
        [Column("subledger_balance")]
        [Precision(38, 4)]
        public decimal? SubledgerBalance { get; set; }

        /// <summary>Sub-ledger balance timestamp</summary>
        [Column("subledger_balance_at")]
        public DateTime? SubledgerBalanceAt { get; set; }

        /// <summary>Sub-ledger posting reference</summary>
        [Column("subledger_posting_ref")]
        [MaxLength(100)]
        public string? SubledgerPostingRef { get; set; }

        /// <summary>Sum of all sub-ledgers for GL account</summary>
        [Column("subledger_sum")]
        [Precision(38, 4)]
        public decimal? SubledgerSum { get; set; }

        #endregion

        #region Reconciliation Results

        /// <summary>
        /// Reconciliation status: PENDING, IN_PROGRESS, MATCHED, MISMATCHED, EXCEPTION
        /// </summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = ReconciliationStatus.PENDING;

        /// <summary>Whether there is a mismatch</summary>
        [Column("has_mismatch")]
        public bool HasMismatch { get; set; } = false;

        /// <summary>Nostro vs GL mismatch</summary>
        [Column("nostro_gl_mismatch")]
        public bool NostroGLMismatch { get; set; } = false;

        /// <summary>Nostro vs GL difference amount</summary>
        [Column("nostro_gl_difference")]
        [Precision(38, 4)]
        public decimal? NostroGLDifference { get; set; }

        /// <summary>GL vs Sub-ledger mismatch</summary>
        [Column("gl_subledger_mismatch")]
        public bool GLSubledgerMismatch { get; set; } = false;

        /// <summary>GL vs Sub-ledger difference amount</summary>
        [Column("gl_subledger_difference")]
        [Precision(38, 4)]
        public decimal? GLSubledgerDifference { get; set; }

        /// <summary>Reconciliation completed timestamp</summary>
        [Column("reconciled_at")]
        public DateTime? ReconciledAt { get; set; }

        #endregion

        #region Exception Handling

        /// <summary>Exception record created</summary>
        [Column("exception_created")]
        public bool ExceptionCreated { get; set; } = false;

        /// <summary>Exception record ID</summary>
        [Column("exception_id")]
        public Guid? ExceptionId { get; set; }

        /// <summary>Exception type</summary>
        [Column("exception_type")]
        [MaxLength(50)]
        public string? ExceptionType { get; set; }

        /// <summary>Exception description</summary>
        [Column("exception_description")]
        [MaxLength(500)]
        public string? ExceptionDescription { get; set; }

        /// <summary>Exception aging start time</summary>
        [Column("exception_aging_start")]
        public DateTime? ExceptionAgingStart { get; set; }

        /// <summary>Exception aging duration in minutes</summary>
        [Column("exception_aging_minutes")]
        public int? ExceptionAgingMinutes { get; set; }

        /// <summary>Exception SLA deadline</summary>
        [Column("exception_sla_deadline")]
        public DateTime? ExceptionSlaDeadline { get; set; }

        /// <summary>Exception SLA breached</summary>
        [Column("exception_sla_breached")]
        public bool ExceptionSlaBreached { get; set; } = false;

        #endregion

        #region Resolution

        /// <summary>Exception resolved</summary>
        [Column("resolved")]
        public bool Resolved { get; set; } = false;

        /// <summary>Resolution timestamp</summary>
        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        /// <summary>Resolution type: AUTO_CORRECTED, MANUAL_ADJUSTMENT, WRITE_OFF, REVERSAL</summary>
        [Column("resolution_type")]
        [MaxLength(30)]
        public string? ResolutionType { get; set; }

        /// <summary>Resolution reference</summary>
        [Column("resolution_ref")]
        [MaxLength(100)]
        public string? ResolutionRef { get; set; }

        /// <summary>Resolution notes</summary>
        [Column("resolution_notes")]
        [MaxLength(1000)]
        public string? ResolutionNotes { get; set; }

        /// <summary>Resolved by</summary>
        [Column("resolved_by")]
        [MaxLength(100)]
        public string? ResolvedBy { get; set; }

        #endregion

        #region External Settlement Artifact

        /// <summary>External settlement artifact reference</summary>
        [Column("settlement_artifact_ref")]
        [MaxLength(255)]
        public string? SettlementArtifactRef { get; set; }

        /// <summary>External settlement artifact type: MT202, IMAD, OMAD, TARGET2, etc.</summary>
        [Column("settlement_artifact_type")]
        [MaxLength(50)]
        public string? SettlementArtifactType { get; set; }

        /// <summary>External settlement artifact hash for integrity</summary>
        [Column("settlement_artifact_hash")]
        [MaxLength(64)]
        public string? SettlementArtifactHash { get; set; }

        /// <summary>Settlement artifact verified</summary>
        [Column("settlement_artifact_verified")]
        public bool SettlementArtifactVerified { get; set; } = false;

        #endregion

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "USD";

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Audit hash for integrity verification</summary>
        [Column("audit_hash")]
        [MaxLength(128)]
        public string? AuditHash { get; set; }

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
    /// Reconciliation types.
    /// </summary>
    public static class ReconciliationTypes
    {
        /// <summary>Nostro balance vs GL balance</summary>
        public const string NOSTRO_GL = "NOSTRO_GL";

        /// <summary>GL balance vs Sum of sub-ledgers</summary>
        public const string GL_SUBLEDGER = "GL_SUBLEDGER";

        /// <summary>Full chain: Nostro → GL → Sub-ledgers</summary>
        public const string FULL_CHAIN = "FULL_CHAIN";

        public static readonly string[] AllTypes = new[]
        {
            NOSTRO_GL, GL_SUBLEDGER, FULL_CHAIN
        };

        public static bool IsValidType(string type) => AllTypes.Contains(type);
    }

    /// <summary>
    /// Reconciliation status values.
    /// </summary>
    public static class ReconciliationStatus
    {
        public const string PENDING = "PENDING";
        public const string IN_PROGRESS = "IN_PROGRESS";
        public const string MATCHED = "MATCHED";
        public const string MISMATCHED = "MISMATCHED";
        public const string EXCEPTION = "EXCEPTION";

        public static readonly string[] AllStatuses = new[]
        {
            PENDING, IN_PROGRESS, MATCHED, MISMATCHED, EXCEPTION
        };

        public static bool IsValidStatus(string status) => AllStatuses.Contains(status);
    }

    /// <summary>
    /// Exception types for reconciliation mismatches.
    /// </summary>
    public static class ReconciliationExceptionTypes
    {
        public const string NOSTRO_GL_BREAK = "NOSTRO_GL_BREAK";
        public const string GL_SUBLEDGER_BREAK = "GL_SUBLEDGER_BREAK";
        public const string MISSING_SETTLEMENT_ARTIFACT = "MISSING_SETTLEMENT_ARTIFACT";
        public const string TIMING_DIFFERENCE = "TIMING_DIFFERENCE";
        public const string AMOUNT_MISMATCH = "AMOUNT_MISMATCH";
        public const string CURRENCY_MISMATCH = "CURRENCY_MISMATCH";
        public const string DUPLICATE_POSTING = "DUPLICATE_POSTING";
        public const string MISSING_POSTING = "MISSING_POSTING";

        public static readonly string[] AllTypes = new[]
        {
            NOSTRO_GL_BREAK, GL_SUBLEDGER_BREAK, MISSING_SETTLEMENT_ARTIFACT,
            TIMING_DIFFERENCE, AMOUNT_MISMATCH, CURRENCY_MISMATCH,
            DUPLICATE_POSTING, MISSING_POSTING
        };

        public static bool IsValidType(string type) => AllTypes.Contains(type);
    }

    /// <summary>
    /// Resolution types for reconciliation exceptions.
    /// </summary>
    public static class ReconciliationResolutionTypes
    {
        public const string AUTO_CORRECTED = "AUTO_CORRECTED";
        public const string MANUAL_ADJUSTMENT = "MANUAL_ADJUSTMENT";
        public const string WRITE_OFF = "WRITE_OFF";
        public const string REVERSAL = "REVERSAL";
        public const string TIMING_RESOLVED = "TIMING_RESOLVED";

        public static readonly string[] AllTypes = new[]
        {
            AUTO_CORRECTED, MANUAL_ADJUSTMENT, WRITE_OFF, REVERSAL, TIMING_RESOLVED
        };

        public static bool IsValidType(string type) => AllTypes.Contains(type);
    }
}
