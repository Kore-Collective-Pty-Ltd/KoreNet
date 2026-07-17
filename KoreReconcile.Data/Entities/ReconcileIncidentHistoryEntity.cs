using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for tracking incident history and audit trail.
    /// </summary>
    [Table("reconcile_incident_history", Schema = "reconcile")]
    [Index(nameof(IncidentId))]
    [Index(nameof(ActionType))]
    [Index(nameof(CreatedAt))]
    public class ReconcileIncidentHistoryEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("incident_id")]
        public long IncidentId { get; set; }

        [Required]
        [Column("action_type")]
        [MaxLength(50)]
        public string ActionType { get; set; } = string.Empty;

        [Column("previous_status")]
        [MaxLength(30)]
        public string? PreviousStatus { get; set; }

        [Column("new_status")]
        [MaxLength(30)]
        public string? NewStatus { get; set; }

        [Column("previous_severity")]
        [MaxLength(20)]
        public string? PreviousSeverity { get; set; }

        [Column("new_severity")]
        [MaxLength(20)]
        public string? NewSeverity { get; set; }

        [Column("action_detail")]
        [MaxLength(2000)]
        public string? ActionDetail { get; set; }

        [Column("notes")]
        [MaxLength(4000)]
        public string? Notes { get; set; }

        [Column("performed_by")]
        [MaxLength(100)]
        public string? PerformedBy { get; set; }

        [Column("performed_by_role")]
        [MaxLength(50)]
        public string? PerformedByRole { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [ForeignKey(nameof(IncidentId))]
        public virtual ReconcileIncidentEntity? Incident { get; set; }
    }

    /// <summary>
    /// Incident history action types.
    /// </summary>
    public static class IncidentHistoryActionTypes
    {
        public const string CREATED = "CREATED";
        public const string STATUS_CHANGED = "STATUS_CHANGED";
        public const string SEVERITY_CHANGED = "SEVERITY_CHANGED";
        public const string ACKNOWLEDGED = "ACKNOWLEDGED";
        public const string ESCALATION_SENT = "ESCALATION_SENT";
        public const string ESCALATION_FAILED = "ESCALATION_FAILED";
        public const string ESCALATION_RETRIED = "ESCALATION_RETRIED";
        public const string NOTE_ADDED = "NOTE_ADDED";
        public const string AUTOMATION_PAUSED = "AUTOMATION_PAUSED";
        public const string AUTOMATION_RESUMED = "AUTOMATION_RESUMED";
        public const string RESOLUTION_STARTED = "RESOLUTION_STARTED";
        public const string RESOLUTION_COMPLETED = "RESOLUTION_COMPLETED";
        public const string CLOSED = "CLOSED";
        public const string REOPENED = "REOPENED";
        public const string MERGED = "MERGED";
        public const string LINKED = "LINKED";
    }
}
