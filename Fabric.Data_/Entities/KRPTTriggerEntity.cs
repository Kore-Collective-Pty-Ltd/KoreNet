using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for KRPT (Kore Repair Protocol Technology) triggers.
    /// Triggers are created when specific conditions are met that require automated repair actions.
    /// Supports archival for cleanup procedures per 06-krpt-cleanup-procedure.md.
    /// </summary>
    [Table("krpt_triggers")]
    public class KRPTTriggerEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("trigger_id")]
        [MaxLength(100)]
        public string TriggerId { get; set; } = string.Empty;

        [Required]
        [Column("name")]
        [MaxLength(255)]
        public string Name { get; set; } = string.Empty;

        [Required]
        [Column("trigger_type")]
        [MaxLength(50)]
        public string TriggerType { get; set; } = string.Empty;

        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = "info";

        [Column("description")]
        [MaxLength(1000)]
        public string? Description { get; set; }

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

        [Column("condition_expression")]
        public string? ConditionExpression { get; set; }

        [Column("action_payload")]
        public string? ActionPayload { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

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

        [Column("last_fired_at")]
        public DateTime? LastFiredAt { get; set; }

        [Column("fire_count")]
        public int FireCount { get; set; } = 0;

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
