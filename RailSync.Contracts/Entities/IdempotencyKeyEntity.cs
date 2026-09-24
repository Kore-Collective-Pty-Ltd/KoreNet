using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace RailSync.Module.Entities
{
    /// <summary>
    /// Idempotency Key Entity - Persistent dedupe store for bulletproof idempotency.
    /// Keyed by deterministic idempotency_key, supports high write throughput.
    /// On collision: treat as duplicate, attach as additional evidence (do not re-trigger effects).
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [Table("idempotency_key", Schema = "railsync")]
    [Index(nameof(IdempotencyKey), IsUnique = true)]
    [Index(nameof(Source))]
    [Index(nameof(EventType))]
    [Index(nameof(FirstSeenAt))]
    [Index(nameof(Source), nameof(EventType))]
    public class IdempotencyKeyEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Deterministic idempotency key (hash-based)</summary>
        [Required]
        [Column("idempotency_key")]
        [MaxLength(255)]
        public string IdempotencyKey { get; set; } = string.Empty;

        /// <summary>Source system that generated the event</summary>
        [Required]
        [Column("source")]
        [MaxLength(50)]
        public string Source { get; set; } = string.Empty;

        /// <summary>Type of event</summary>
        [Required]
        [Column("event_type")]
        [MaxLength(100)]
        public string EventType { get; set; } = string.Empty;

        /// <summary>Reference to the first external event with this key</summary>
        [Required]
        [Column("first_event_id")]
        public Guid FirstEventId { get; set; }

        /// <summary>Timestamp when first seen</summary>
        [Required]
        [Column("first_seen_at")]
        public DateTime FirstSeenAt { get; set; }

        /// <summary>Timestamp when last seen (for duplicate tracking)</summary>
        [Required]
        [Column("last_seen_at")]
        public DateTime LastSeenAt { get; set; }

        /// <summary>Number of times this key has been seen</summary>
        [Required]
        [Column("occurrence_count")]
        public int OccurrenceCount { get; set; } = 1;

        /// <summary>IDs of all events with this key (JSON array)</summary>
        [Column("all_event_ids_json")]
        public string? AllEventIdsJson { get; set; }

        /// <summary>Hash of the first payload for integrity verification</summary>
        [Required]
        [Column("first_payload_hash")]
        [MaxLength(128)]
        public string FirstPayloadHash { get; set; } = string.Empty;

        /// <summary>Whether the event has been processed</summary>
        [Required]
        [Column("processed")]
        public bool Processed { get; set; } = false;

        /// <summary>Timestamp when processed</summary>
        [Column("processed_at")]
        public DateTime? ProcessedAt { get; set; }

        /// <summary>Processing result</summary>
        [Column("processing_result")]
        [MaxLength(50)]
        public string? ProcessingResult { get; set; }

        /// <summary>Reference to the canonical payment (if matched)</summary>
        [Column("payment_id")]
        public Guid? PaymentId { get; set; }

        /// <summary>Key components used to generate this idempotency key (JSON)</summary>
        [Column("key_components_json", TypeName = "jsonb")]
        public string? KeyComponentsJson { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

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
    }
}
