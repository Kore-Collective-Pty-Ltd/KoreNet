using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace RailSync.Module.Entities
{
    /// <summary>
    /// External Event Entity - Append-only log of all external events from payment rails.
    /// Preserves raw payloads for forensics while providing normalized fields for processing.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [Table("external_event", Schema = "railsync")]
    [Index(nameof(IdempotencyKey), IsUnique = true)]
    [Index(nameof(Source))]
    [Index(nameof(EventType))]
    [Index(nameof(ReceivedAt))]
    [Index(nameof(EventTimeRaw))]
    [Index(nameof(Processed))]
    [Index(nameof(Source), nameof(EventType))]
    [Index(nameof(Source), nameof(ReceivedAt))]
    public class ExternalEventEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Hash-based external event ID for deduplication</summary>
        [Required]
        [Column("external_event_id")]
        [MaxLength(128)]
        public string ExternalEventId { get; set; } = string.Empty;

        /// <summary>Source system of the event</summary>
        [Required]
        [Column("source")]
        [MaxLength(50)]
        public string Source { get; set; } = string.Empty;

        /// <summary>Type of event from the source</summary>
        [Required]
        [Column("event_type")]
        [MaxLength(100)]
        public string EventType { get; set; } = string.Empty;

        /// <summary>System timestamp when event was received</summary>
        [Required]
        [Column("received_at")]
        public DateTime ReceivedAt { get; set; }

        /// <summary>Event timestamp as reported by the source (may differ from received_at)</summary>
        [Column("event_time_raw")]
        public DateTime? EventTimeRaw { get; set; }

        /// <summary>Raw payload as received (immutable, for forensics)</summary>
        [Required]
        [Column("raw_payload", TypeName = "jsonb")]
        public string RawPayload { get; set; } = "{}";

        /// <summary>Normalized payload with canonical fields extracted</summary>
        [Column("normalized_payload", TypeName = "jsonb")]
        public string? NormalizedPayload { get; set; }

        /// <summary>Deterministic idempotency key for deduplication</summary>
        [Required]
        [Column("idempotency_key")]
        [MaxLength(255)]
        public string IdempotencyKey { get; set; } = string.Empty;

        /// <summary>Hash of the raw payload for integrity verification</summary>
        [Required]
        [Column("payload_hash")]
        [MaxLength(128)]
        public string PayloadHash { get; set; } = string.Empty;

        /// <summary>UETR extracted from the event (if applicable)</summary>
        [Column("uetr")]
        public Guid? Uetr { get; set; }

        /// <summary>Transaction reference extracted from the event</summary>
        [Column("transaction_reference")]
        [MaxLength(100)]
        public string? TransactionReference { get; set; }

        /// <summary>Amount extracted from the event</summary>
        [Column("amount")]
        [Precision(20, 4)]
        public decimal? Amount { get; set; }

        /// <summary>Currency extracted from the event</summary>
        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        /// <summary>Value date extracted from the event</summary>
        [Column("value_date")]
        public DateTime? ValueDate { get; set; }

        /// <summary>Sender BIC extracted from the event</summary>
        [Column("sender_bic")]
        [MaxLength(11)]
        public string? SenderBic { get; set; }

        /// <summary>Receiver BIC extracted from the event</summary>
        [Column("receiver_bic")]
        [MaxLength(11)]
        public string? ReceiverBic { get; set; }

        /// <summary>Account number extracted from the event</summary>
        [Column("account_number")]
        [MaxLength(50)]
        public string? AccountNumber { get; set; }

        /// <summary>Statement ID (for statement events)</summary>
        [Column("statement_id")]
        [MaxLength(100)]
        public string? StatementId { get; set; }

        /// <summary>Statement line index (for statement line events)</summary>
        [Column("statement_line_index")]
        public int? StatementLineIndex { get; set; }

        /// <summary>Whether this event has been processed</summary>
        [Required]
        [Column("processed")]
        public bool Processed { get; set; } = false;

        /// <summary>Timestamp when event was processed</summary>
        [Column("processed_at")]
        public DateTime? ProcessedAt { get; set; }

        /// <summary>Processing result status</summary>
        [Column("processing_result")]
        [MaxLength(50)]
        public string? ProcessingResult { get; set; }

        /// <summary>Processing error message if failed</summary>
        [Column("processing_error")]
        [MaxLength(2000)]
        public string? ProcessingError { get; set; }

        /// <summary>Number of times this event was seen (for duplicate tracking)</summary>
        [Required]
        [Column("occurrence_count")]
        public int OccurrenceCount { get; set; } = 1;

        /// <summary>Last time this event was seen (for duplicate tracking)</summary>
        [Column("last_seen_at")]
        public DateTime? LastSeenAt { get; set; }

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

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to artifact links</summary>
        public virtual ICollection<ArtifactLinkEntity> ArtifactLinks { get; set; } = new List<ArtifactLinkEntity>();
    }

    /// <summary>External event source constants</summary>
    public static class ExternalEventSource
    {
        public const string SWIFT = "SWIFT";
        public const string FEDWIRE = "FEDWIRE";
        public const string CHIPS = "CHIPS";
        public const string SEPA = "SEPA";
        public const string RTGS = "RTGS";
        public const string NOSTRO_STATEMENT = "NOSTRO_STATEMENT";
        public const string CORE_BANK = "CORE_BANK";
        public const string GL = "GL";
        public const string SUBLEDGER = "SUBLEDGER";
        public const string GPI_TRACKER = "GPI_TRACKER";
        public const string PASA = "PASA";
        public const string TARGET2 = "TARGET2";
        public const string ACH = "ACH";
        public const string FASTER_PAYMENTS = "FASTER_PAYMENTS";
    }

    /// <summary>External event type constants</summary>
    public static class ExternalEventType
    {
        // SWIFT message types
        public const string MT103 = "MT103";
        public const string MT103_STP = "MT103_STP";
        public const string MT199 = "MT199";
        public const string MT202 = "MT202";
        public const string MT202_COV = "MT202_COV";
        public const string MT900 = "MT900";
        public const string MT910 = "MT910";
        public const string MT940 = "MT940";
        public const string MT950 = "MT950";
        public const string MT950_LINE = "MT950_LINE";
        public const string PACS_008 = "PACS_008";
        public const string PACS_002 = "PACS_002";
        public const string PACS_004 = "PACS_004";
        public const string CAMT_053 = "CAMT_053";
        public const string CAMT_054 = "CAMT_054";

        // Acknowledgment types
        public const string ACK = "ACK";
        public const string NAK = "NAK";
        public const string REJECT = "REJECT";
        public const string RETURN = "RETURN";

        // Settlement types
        public const string SETTLEMENT_REPORT = "SETTLEMENT_REPORT";
        public const string SETTLEMENT_CONFIRMATION = "SETTLEMENT_CONFIRMATION";
        public const string SETTLEMENT_ADVICE = "SETTLEMENT_ADVICE";

        // Statement types
        public const string STATEMENT_OPENING = "STATEMENT_OPENING";
        public const string STATEMENT_CLOSING = "STATEMENT_CLOSING";
        public const string STATEMENT_LINE_CREDIT = "STATEMENT_LINE_CREDIT";
        public const string STATEMENT_LINE_DEBIT = "STATEMENT_LINE_DEBIT";

        // Internal types
        public const string GL_POSTING = "GL_POSTING";
        public const string SUBLEDGER_POSTING = "SUBLEDGER_POSTING";
        public const string NOSTRO_CREDIT = "NOSTRO_CREDIT";
        public const string NOSTRO_DEBIT = "NOSTRO_DEBIT";

        // GPI types
        public const string GPI_STATUS_UPDATE = "GPI_STATUS_UPDATE";
        public const string GPI_CONFIRMATION = "GPI_CONFIRMATION";
    }

    /// <summary>Processing result constants</summary>
    public static class ProcessingResult
    {
        public const string SUCCESS = "SUCCESS";
        public const string MATCHED = "MATCHED";
        public const string UNMATCHED = "UNMATCHED";
        public const string DUPLICATE = "DUPLICATE";
        public const string FAILED = "FAILED";
        public const string PENDING = "PENDING";
        public const string REQUIRES_MANUAL = "REQUIRES_MANUAL";
    }
}
