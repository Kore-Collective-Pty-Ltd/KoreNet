using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for event deduplication.
    /// Ensures idempotent event processing by tracking processed events.
    /// Per Section H of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("event_dedupe", Schema = "ops")]
    public class EventDedupeEntity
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
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        [Column("idempotency_key")]
        [MaxLength(255)]
        public string? IdempotencyKey { get; set; }

        [Required]
        [Column("dedupe_hash")]
        [MaxLength(128)]
        public string DedupeHash { get; set; } = string.Empty;

        [Required]
        [Column("first_seen_at")]
        public DateTime FirstSeenAt { get; set; }

        [Column("last_seen_at")]
        public DateTime? LastSeenAt { get; set; }

        [Column("occurrence_count")]
        public int OccurrenceCount { get; set; } = 1;

        [Required]
        [Column("processed")]
        public bool Processed { get; set; } = false;

        [Column("processed_at")]
        public DateTime? ProcessedAt { get; set; }

        [Column("processing_result")]
        [MaxLength(50)]
        public string? ProcessingResult { get; set; }

        [Column("result_state")]
        [MaxLength(50)]
        public string? ResultState { get; set; }

        [Column("source_system")]
        [MaxLength(100)]
        public string? SourceSystem { get; set; }

        [Column("source_component")]
        [MaxLength(100)]
        public string? SourceComponent { get; set; }

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }
    }
}
