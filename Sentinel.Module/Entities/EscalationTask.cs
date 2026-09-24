using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// Tracks escalation tasks for transactions.
/// Tasks are created when SLA breaches occur or manual escalation is triggered.
/// </summary>
[Table("escalation_task", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(TaskType))]
[Index(nameof(Status))]
[Index(nameof(Severity))]
[Index(nameof(CreatedAt))]
[Index(nameof(DueByUtc))]
public class EscalationTask
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of escalation task</summary>
    [Required]
    [Column("task_type")]
    public EscalationTaskType TaskType { get; set; }

    /// <summary>Current status of the task</summary>
    [Required]
    [Column("status")]
    public EscalationTaskStatus Status { get; set; } = EscalationTaskStatus.PENDING;

    /// <summary>Severity of the escalation</summary>
    [Required]
    [Column("severity")]
    public Severity Severity { get; set; }

    /// <summary>Escalation tier (0-5)</summary>
    [Required]
    [Column("escalation_tier")]
    public int EscalationTier { get; set; }

    /// <summary>Task description</summary>
    [Required]
    [Column("description")]
    [MaxLength(2000)]
    public string Description { get; set; } = string.Empty;

    /// <summary>When the task is due</summary>
    [Column("due_by_utc")]
    public DateTime? DueByUtc { get; set; }

    /// <summary>Assigned owner (ops team, bank, provider)</summary>
    [Column("assigned_to")]
    [MaxLength(255)]
    public string? AssignedTo { get; set; }

    /// <summary>Target entity for escalation (bank name, provider name)</summary>
    [Column("target_entity")]
    [MaxLength(255)]
    public string? TargetEntity { get; set; }

    /// <summary>Target contact email</summary>
    [Column("target_contact_email")]
    [MaxLength(255)]
    public string? TargetContactEmail { get; set; }

    /// <summary>Reference to the triggering evidence</summary>
    [Column("trigger_evidence_id")]
    public Guid? TriggerEvidenceId { get; set; }

    /// <summary>Reference to the triggering expected evidence (SLA breach)</summary>
    [Column("trigger_expected_evidence_id")]
    public Guid? TriggerExpectedEvidenceId { get; set; }

    /// <summary>Reference to generated incident pack if applicable</summary>
    [Column("incident_pack_id")]
    public Guid? IncidentPackId { get; set; }

    /// <summary>When the task was started</summary>
    [Column("started_at")]
    public DateTime? StartedAt { get; set; }

    /// <summary>When the task was completed</summary>
    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }

    /// <summary>Completion notes</summary>
    [Column("completion_notes")]
    [MaxLength(2000)]
    public string? CompletionNotes { get; set; }

    /// <summary>Failure reason if task failed</summary>
    [Column("failure_reason")]
    [MaxLength(1000)]
    public string? FailureReason { get; set; }

    /// <summary>Number of retry attempts</summary>
    [Column("retry_count")]
    public int RetryCount { get; set; } = 0;

    /// <summary>Maximum retry attempts allowed</summary>
    [Column("max_retries")]
    public int MaxRetries { get; set; } = 3;

    /// <summary>Whether human approval is required</summary>
    [Column("requires_approval")]
    public bool RequiresApproval { get; set; } = false;

    /// <summary>Who approved the task (if approval required)</summary>
    [Column("approved_by")]
    [MaxLength(255)]
    public string? ApprovedBy { get; set; }

    /// <summary>When the task was approved</summary>
    [Column("approved_at")]
    public DateTime? ApprovedAt { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "jsonb")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }

    /// <summary>Navigation property to trigger evidence</summary>
    [ForeignKey(nameof(TriggerEvidenceId))]
    public virtual ExternalObservation? TriggerEvidence { get; set; }

    /// <summary>Navigation property to trigger expected evidence</summary>
    [ForeignKey(nameof(TriggerExpectedEvidenceId))]
    public virtual ExpectedEvidence? TriggerExpectedEvidence { get; set; }

    /// <summary>Navigation property to incident pack</summary>
    [ForeignKey(nameof(IncidentPackId))]
    public virtual IncidentPack? IncidentPack { get; set; }
}
