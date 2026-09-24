using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// Append-only record of Sentinel system events.
/// Provides complete audit trail of all system activities.
/// </summary>
[Table("sentinel_event", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(EventType))]
[Index(nameof(Severity))]
[Index(nameof(OccurredAt))]
[Index(nameof(CorrelationId))]
public class SentinelEvent
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction (optional for system-wide events)</summary>
    [Column("transaction_id")]
    public Guid? TransactionId { get; set; }

    /// <summary>Type of event</summary>
    [Required]
    [Column("event_type")]
    public SentinelEventType EventType { get; set; }

    /// <summary>Severity of the event</summary>
    [Required]
    [Column("severity")]
    public Severity Severity { get; set; }

    /// <summary>Timestamp when event occurred</summary>
    [Required]
    [Column("occurred_at")]
    public DateTime OccurredAt { get; set; }

    /// <summary>Event description</summary>
    [Required]
    [Column("description")]
    [MaxLength(2000)]
    public string Description { get; set; } = string.Empty;

    /// <summary>Actor that caused the event (system/module/user)</summary>
    [Required]
    [Column("actor")]
    [MaxLength(255)]
    public string Actor { get; set; } = "SYSTEM";

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Reference to related evidence if applicable</summary>
    [Column("evidence_id")]
    public Guid? EvidenceId { get; set; }

    /// <summary>Reference to related state transition if applicable</summary>
    [Column("state_transition_id")]
    public Guid? StateTransitionId { get; set; }

    /// <summary>Reference to related escalation task if applicable</summary>
    [Column("escalation_task_id")]
    public Guid? EscalationTaskId { get; set; }

    /// <summary>KoreId for the transaction (denormalized for querying)</summary>
    [Column("kore_id")]
    [MaxLength(100)]
    public string? KoreId { get; set; }

    /// <summary>Previous state if this is a state change event</summary>
    [Column("previous_state")]
    public TransactionState? PreviousState { get; set; }

    /// <summary>New state if this is a state change event</summary>
    [Column("new_state")]
    public TransactionState? NewState { get; set; }

    /// <summary>Escalation tier if this is an escalation event</summary>
    [Column("escalation_tier")]
    public int? EscalationTier { get; set; }

    /// <summary>SHA-256 hash of the event record for integrity</summary>
    [Required]
    [Column("event_hash")]
    [MaxLength(64)]
    public string EventHash { get; set; } = string.Empty;

    /// <summary>Additional event data as JSON</summary>
    [Column("event_data_json", TypeName = "jsonb")]
    public string? EventDataJson { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "jsonb")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }

    /// <summary>Navigation property to evidence</summary>
    [ForeignKey(nameof(EvidenceId))]
    public virtual ExternalObservation? Evidence { get; set; }

    /// <summary>Navigation property to state transition</summary>
    [ForeignKey(nameof(StateTransitionId))]
    public virtual TransactionStateTransition? StateTransition { get; set; }
}
