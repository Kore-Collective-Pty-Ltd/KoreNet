using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for KRPT (Kore Repair Protocol Technology) queue items.
    /// Queue items represent pending repair actions waiting to be processed.
    /// Supports archival for cleanup procedures per 06-krpt-cleanup-procedure.md.
    /// </summary>
    [Table("krpt_queue")]
    public class KRPTQueueEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("queue_item_id")]
        [MaxLength(100)]
        public string QueueItemId { get; set; } = string.Empty;

        [Required]
        [Column("trigger_id")]
        [MaxLength(100)]
        public string TriggerId { get; set; } = string.Empty;

        [Column("event_id")]
        [MaxLength(100)]
        public string? EventId { get; set; }

        [Required]
        [Column("action_type")]
        [MaxLength(100)]
        public string ActionType { get; set; } = string.Empty;

        [Required]
        [Column("priority")]
        public int Priority { get; set; } = 0;

        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("environment_id")]
        [MaxLength(100)]
        public string? EnvironmentId { get; set; }

        [Column("incident_id")]
        [MaxLength(100)]
        public string? IncidentId { get; set; }

        [Column("sentinel_operator_id")]
        [MaxLength(100)]
        public string? SentinelOperatorId { get; set; }

        [Column("payload_json")]
        public string? PayloadJson { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "pending";

        [Column("retry_count")]
        public int RetryCount { get; set; } = 0;

        [Column("max_retries")]
        public int MaxRetries { get; set; } = 3;

        [Column("last_error")]
        [MaxLength(2000)]
        public string? LastError { get; set; }

        [Required]
        [Column("is_archived")]
        public bool IsArchived { get; set; } = false;

        [Column("archived_at")]
        public DateTime? ArchivedAt { get; set; }

        [Column("archived_by")]
        [MaxLength(100)]
        public string? ArchivedBy { get; set; }

        [Column("archive_reason")]
        [MaxLength(500)]
        public string? ArchiveReason { get; set; }

        [Required]
        [Column("scheduled_at")]
        public DateTime ScheduledAt { get; set; }

        [Column("started_at")]
        public DateTime? StartedAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("next_retry_at")]
        public DateTime? NextRetryAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
