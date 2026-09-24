using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// Append-only record of transaction state transitions.
/// Every state change creates a new immutable record with evidence reference.
/// </summary>
[Table("transaction_state_transition", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(TransitionedAt))]
[Index(nameof(ToState))]
[Index(nameof(EvidenceId))]
[Index(nameof(CorrelationId))]
public class TransactionStateTransition
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>State before the transition</summary>
    [Required]
    [Column("from_state")]
    public TransactionState FromState { get; set; }

    /// <summary>State after the transition</summary>
    [Required]
    [Column("to_state")]
    public TransactionState ToState { get; set; }

    /// <summary>State version after this transition</summary>
    [Required]
    [Column("state_version")]
    public int StateVersion { get; set; }

    /// <summary>Reference to the evidence that triggered this transition (required unless timeout)</summary>
    [Column("evidence_id")]
    public Guid? EvidenceId { get; set; }

    /// <summary>Reference to timeout evidence if this was a timeout-triggered transition</summary>
    [Column("timeout_evidence_id")]
    public Guid? TimeoutEvidenceId { get; set; }

    /// <summary>Trigger that caused this transition</summary>
    [Required]
    [Column("trigger")]
    [MaxLength(100)]
    public string Trigger { get; set; } = string.Empty;

    /// <summary>Actor that caused the transition (system/module/user)</summary>
    [Required]
    [Column("actor")]
    [MaxLength(255)]
    public string Actor { get; set; } = "SYSTEM";

    /// <summary>Timestamp of the transition (immutable)</summary>
    [Required]
    [Column("transitioned_at")]
    public DateTime TransitionedAt { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Reason for the transition</summary>
    [Column("reason")]
    [MaxLength(1000)]
    public string? Reason { get; set; }

    /// <summary>SHA-256 hash of the transition record for integrity</summary>
    [Required]
    [Column("record_hash")]
    [MaxLength(64)]
    public string RecordHash { get; set; } = string.Empty;

    /// <summary>Hash of the previous transition record (chain integrity)</summary>
    [Column("previous_record_hash")]
    [MaxLength(64)]
    public string? PreviousRecordHash { get; set; }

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

    /// <summary>Navigation property to timeout evidence</summary>
    [ForeignKey(nameof(TimeoutEvidenceId))]
    public virtual ExternalObservation? TimeoutEvidence { get; set; }
}
