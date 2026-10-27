using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for tracking transaction state history.
    /// Provides immutable audit trail of all state transitions.
    /// Per Section A of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("txn_state_history", Schema = "ops")]
    public class TxnStateHistoryEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("txn_state_id")]
        public Guid TxnStateId { get; set; }

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        [Required]
        [Column("from_state")]
        [MaxLength(50)]
        public string FromState { get; set; } = string.Empty;

        [Required]
        [Column("to_state")]
        [MaxLength(50)]
        public string ToState { get; set; } = string.Empty;

        [Required]
        [Column("trigger_event_type")]
        [MaxLength(100)]
        public string TriggerEventType { get; set; } = string.Empty;

        [Required]
        [Column("trigger_event_id")]
        public Guid TriggerEventId { get; set; }

        [Required]
        [Column("transition_at")]
        public DateTime TransitionAt { get; set; }

        [Column("transition_duration_ms")]
        public long? TransitionDurationMs { get; set; }

        [Column("is_valid_transition")]
        public bool IsValidTransition { get; set; } = true;

        [Column("rejection_reason")]
        [MaxLength(500)]
        public string? RejectionReason { get; set; }

        [Column("sla_status_at_transition")]
        [MaxLength(50)]
        public string? SlaStatusAtTransition { get; set; }

        [Column("escalation_level_at_transition")]
        public int EscalationLevelAtTransition { get; set; } = 0;

        [Column("triggered_by_system")]
        [MaxLength(100)]
        public string? TriggeredBySystem { get; set; }

        [Column("triggered_by_component")]
        [MaxLength(100)]
        public string? TriggeredByComponent { get; set; }

        [Column("triggered_by_user")]
        [MaxLength(100)]
        public string? TriggeredByUser { get; set; }

        [Column("rule_id")]
        public Guid? RuleId { get; set; }

        [Column("rule_name")]
        [MaxLength(255)]
        public string? RuleName { get; set; }

        [Column("snapshot_json")]
        public string? SnapshotJson { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [ForeignKey("TxnStateId")]
        public virtual TxnStateEntity? TxnState { get; set; }
    }
}
