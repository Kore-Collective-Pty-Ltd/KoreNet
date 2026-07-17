using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for the event inbox.
    /// Stores incoming events for processing by Sentinel.
    /// Per Section F of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("event_inbox", Schema = "ops")]
    public class EventInboxEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("event_id")]
        public Guid EventId { get; set; }

        [Required]
        [Column("event_type")]
        [MaxLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [Column("event_version")]
        [MaxLength(20)]
        public string EventVersion { get; set; } = "1.0.0";

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        [Required]
        [Column("timestamp_utc")]
        public DateTime TimestampUtc { get; set; }

        [Required]
        [Column("source_system")]
        [MaxLength(100)]
        public string SourceSystem { get; set; } = string.Empty;

        [Required]
        [Column("source_component")]
        [MaxLength(100)]
        public string SourceComponent { get; set; } = string.Empty;

        [Column("source_instance")]
        [MaxLength(100)]
        public string? SourceInstance { get; set; }

        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = "INFO";

        [Column("state_hint")]
        [MaxLength(50)]
        public string? StateHint { get; set; }

        [Required]
        [Column("payload_json")]
        public string PayloadJson { get; set; } = "{}";

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Column("idempotency_key")]
        [MaxLength(255)]
        public string? IdempotencyKey { get; set; }

        [Column("causation_id")]
        public Guid? CausationId { get; set; }

        [Column("trace_id")]
        [MaxLength(100)]
        public string? TraceId { get; set; }

        [Column("span_id")]
        [MaxLength(100)]
        public string? SpanId { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(20)]
        public string Status { get; set; } = "PENDING";

        [Column("processed_at")]
        public DateTime? ProcessedAt { get; set; }

        [Column("processing_attempts")]
        public int ProcessingAttempts { get; set; } = 0;

        [Column("last_attempt_at")]
        public DateTime? LastAttemptAt { get; set; }

        [Column("last_error")]
        [MaxLength(2000)]
        public string? LastError { get; set; }

        [Column("next_retry_at")]
        public DateTime? NextRetryAt { get; set; }

        [Column("dead_lettered")]
        public bool DeadLettered { get; set; } = false;

        [Column("dead_lettered_at")]
        public DateTime? DeadLetteredAt { get; set; }

        [Column("dead_letter_reason")]
        [MaxLength(500)]
        public string? DeadLetterReason { get; set; }

        [Required]
        [Column("received_at")]
        public DateTime ReceivedAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Event inbox status values.
    /// </summary>
    public static class EventInboxStatus
    {
        public const string PENDING = "PENDING";
        public const string PROCESSING = "PROCESSING";
        public const string PROCESSED = "PROCESSED";
        public const string FAILED = "FAILED";
        public const string DEAD_LETTERED = "DEAD_LETTERED";
    }
}
