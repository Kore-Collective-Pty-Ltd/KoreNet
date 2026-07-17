using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for archived KRPT records.
    /// Stores triggers, events, and queue items that have been archived during cleanup procedures.
    /// Per 06-krpt-cleanup-procedure.md: Move stale events to an archive table/collection.
    /// </summary>
    [Table("krpt_archive")]
    public class KRPTArchiveEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("archive_id")]
        [MaxLength(100)]
        public string ArchiveId { get; set; } = string.Empty;

        [Required]
        [Column("original_id")]
        public Guid OriginalId { get; set; }

        [Required]
        [Column("original_record_id")]
        [MaxLength(100)]
        public string OriginalRecordId { get; set; } = string.Empty;

        [Required]
        [Column("record_type")]
        [MaxLength(50)]
        public string RecordType { get; set; } = string.Empty;

        [Required]
        [Column("original_data_json")]
        public string OriginalDataJson { get; set; } = "{}";

        [Column("trigger_id")]
        [MaxLength(100)]
        public string? TriggerId { get; set; }

        [Column("event_id")]
        [MaxLength(100)]
        public string? EventId { get; set; }

        [Column("queue_item_id")]
        [MaxLength(100)]
        public string? QueueItemId { get; set; }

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

        [Required]
        [Column("archive_reason")]
        [MaxLength(500)]
        public string ArchiveReason { get; set; } = string.Empty;

        [Required]
        [Column("archive_category")]
        [MaxLength(50)]
        public string ArchiveCategory { get; set; } = string.Empty;

        [Column("stale_days")]
        public int? StaleDays { get; set; }

        [Column("original_created_at")]
        public DateTime OriginalCreatedAt { get; set; }

        [Column("original_updated_at")]
        public DateTime? OriginalUpdatedAt { get; set; }

        [Required]
        [Column("archived_at")]
        public DateTime ArchivedAt { get; set; }

        [Required]
        [Column("archived_by")]
        [MaxLength(100)]
        public string ArchivedBy { get; set; } = string.Empty;

        [Column("archived_by_role")]
        [MaxLength(100)]
        public string? ArchivedByRole { get; set; }

        [Required]
        [Column("cleanup_job_id")]
        [MaxLength(100)]
        public string CleanupJobId { get; set; } = string.Empty;

        [Column("is_dry_run")]
        public bool IsDryRun { get; set; } = false;

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
