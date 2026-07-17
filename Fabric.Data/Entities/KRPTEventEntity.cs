using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for KRPT (Kore Repair Protocol Technology) events.
    /// Events are generated when triggers fire and track the execution of repair actions.
    /// Supports archival for cleanup procedures per 06-krpt-cleanup-procedure.md.
    /// </summary>
    [Table("krpt_events")]
    public class KRPTEventEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("event_id")]
        [MaxLength(100)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [Column("trigger_id")]
        [MaxLength(100)]
        public string TriggerId { get; set; } = string.Empty;

        [Required]
        [Column("event_type")]
        [MaxLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [Column("name")]
        [MaxLength(255)]
        public string Name { get; set; } = string.Empty;

        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = "info";

        [Column("source_system")]
        [MaxLength(100)]
        public string? SourceSystem { get; set; }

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

        [Column("result_json")]
        public string? ResultJson { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "pending";

        [Column("error_message")]
        [MaxLength(2000)]
        public string? ErrorMessage { get; set; }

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
        [Column("raised_at_utc")]
        public DateTime RaisedAtUtc { get; set; }

        [Required]
        [Column("ingested_at_utc")]
        public DateTime IngestedAtUtc { get; set; }

        [Column("processed_at_utc")]
        public DateTime? ProcessedAtUtc { get; set; }

        [Column("completed_at_utc")]
        public DateTime? CompletedAtUtc { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
