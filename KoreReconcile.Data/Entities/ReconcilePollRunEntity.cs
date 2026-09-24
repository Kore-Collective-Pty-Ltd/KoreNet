using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for tracking poll runs and their outcomes.
    /// Each poll run queries bank connectors for status updates.
    /// </summary>
    [Table("reconcile_poll_run", Schema = "reconcile")]
    [Index(nameof(TransactionId))]
    [Index(nameof(StartedAt))]
    [Index(nameof(Outcome))]
    [Index(nameof(ConnectorName))]
    [Index(nameof(TransactionId), nameof(StartedAt))]
    public class ReconcilePollRunEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("transaction_id")]
        public long TransactionId { get; set; }

        [Column("leg_id")]
        public long? LegId { get; set; }

        [Required]
        [Column("poll_type")]
        [MaxLength(50)]
        public string PollType { get; set; } = string.Empty;

        [Required]
        [Column("connector_name")]
        [MaxLength(100)]
        public string ConnectorName { get; set; } = string.Empty;

        [Column("connector_endpoint")]
        [MaxLength(500)]
        public string? ConnectorEndpoint { get; set; }

        [Required]
        [Column("started_at")]
        public DateTime StartedAt { get; set; }

        [Column("finished_at")]
        public DateTime? FinishedAt { get; set; }

        [Column("duration_ms")]
        public int? DurationMs { get; set; }

        [Required]
        [Column("outcome")]
        [MaxLength(30)]
        public string Outcome { get; set; } = "PENDING";

        [Column("outcome_detail")]
        [MaxLength(500)]
        public string? OutcomeDetail { get; set; }

        [Column("http_status_code")]
        public int? HttpStatusCode { get; set; }

        [Column("response_size_bytes")]
        public int? ResponseSizeBytes { get; set; }

        [Column("evidence_count")]
        public int EvidenceCount { get; set; } = 0;

        [Column("state_changed")]
        public bool StateChanged { get; set; } = false;

        [Column("previous_state")]
        [MaxLength(50)]
        public string? PreviousState { get; set; }

        [Column("new_state")]
        [MaxLength(50)]
        public string? NewState { get; set; }

        [Column("event_triggered")]
        [MaxLength(50)]
        public string? EventTriggered { get; set; }

        [Column("error")]
        [MaxLength(2000)]
        public string? Error { get; set; }

        [Column("error_code")]
        [MaxLength(50)]
        public string? ErrorCode { get; set; }

        [Column("retry_count")]
        public int RetryCount { get; set; } = 0;

        [Column("retry_scheduled_at")]
        public DateTime? RetryScheduledAt { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("request_id")]
        [MaxLength(100)]
        public string? RequestId { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [ForeignKey(nameof(TransactionId))]
        public virtual ReconcileTransactionEntity? Transaction { get; set; }

        [ForeignKey(nameof(LegId))]
        public virtual ReconcileLegEntity? Leg { get; set; }

        public virtual ICollection<ReconcileEvidenceEntity> Evidence { get; set; } = new List<ReconcileEvidenceEntity>();
    }

    /// <summary>
    /// Poll types for reconciliation.
    /// </summary>
    public static class PollTypes
    {
        public const string MESSAGE_ACK = "MESSAGE_ACK";
        public const string NOSTRO_STATUS = "NOSTRO_STATUS";
        public const string GPI_STATUS = "GPI_STATUS";
        public const string INBOUND_VISIBILITY = "INBOUND_VISIBILITY";
        public const string CREDIT_STATUS = "CREDIT_STATUS";
        public const string CORRESPONDENT_STATUS = "CORRESPONDENT_STATUS";
        public const string FULL_RECONCILE = "FULL_RECONCILE";
        public const string MANUAL_POLL = "MANUAL_POLL";
    }

    /// <summary>
    /// Poll outcomes for reconciliation.
    /// </summary>
    public static class PollOutcomes
    {
        public const string PENDING = "PENDING";
        public const string SUCCESS = "SUCCESS";
        public const string SUCCESS_NO_CHANGE = "SUCCESS_NO_CHANGE";
        public const string SUCCESS_STATE_CHANGED = "SUCCESS_STATE_CHANGED";
        public const string SUCCESS_EVIDENCE_ADDED = "SUCCESS_EVIDENCE_ADDED";
        public const string FAILED = "FAILED";
        public const string FAILED_TIMEOUT = "FAILED_TIMEOUT";
        public const string FAILED_CONNECTION = "FAILED_CONNECTION";
        public const string FAILED_AUTH = "FAILED_AUTH";
        public const string FAILED_PARSE = "FAILED_PARSE";
        public const string FAILED_VALIDATION = "FAILED_VALIDATION";
        public const string SKIPPED = "SKIPPED";
        public const string SKIPPED_CIRCUIT_OPEN = "SKIPPED_CIRCUIT_OPEN";
        public const string CANCELLED = "CANCELLED";
    }
}
