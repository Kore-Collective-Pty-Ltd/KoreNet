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
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("TxnStateId")]
        public Guid TxnStateId { get; set; }

        [Required]
        [Column("KoreId")]
        [MaxLength(50)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("CorrelationId")]
        [MaxLength(100)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [Column("FromState")]
        [MaxLength(50)]
        public string FromState { get; set; } = string.Empty;

        [Required]
        [Column("ToState")]
        [MaxLength(50)]
        public string ToState { get; set; } = string.Empty;

        [Required]
        [Column("TriggerEventType")]
        [MaxLength(100)]
        public string TriggerEventType { get; set; } = string.Empty;

        [Required]
        [Column("TriggerEventId")]
        [MaxLength(100)]
        public string TriggerEventId { get; set; } = string.Empty;

        [Required]
        [Column("TransitionAt")]
        public DateTime TransitionAt { get; set; }

        [Column("TransitionDurationMs")]
        public long? TransitionDurationMs { get; set; }

        [Column("IsValidTransition")]
        public bool IsValidTransition { get; set; } = true;

        [Column("RejectionReason")]
        [MaxLength(500)]
        public string? RejectionReason { get; set; }

        [Column("SlaStatusAtTransition")]
        [MaxLength(50)]
        public string? SlaStatusAtTransition { get; set; }

        [Column("EscalationLevelAtTransition")]
        public int EscalationLevelAtTransition { get; set; } = 0;

        [Column("TriggeredBySystem")]
        [MaxLength(100)]
        public string? TriggeredBySystem { get; set; }

        [Column("TriggeredByComponent")]
        [MaxLength(100)]
        public string? TriggeredByComponent { get; set; }

        [Column("TriggeredByUser")]
        [MaxLength(100)]
        public string? TriggeredByUser { get; set; }

        [Column("RuleId")]
        public Guid? RuleId { get; set; }

        [Column("RuleName")]
        [MaxLength(255)]
        public string? RuleName { get; set; }

        [Column("SnapshotJson")]
        public string? SnapshotJson { get; set; }

        [Column("MetadataJson")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [ForeignKey("TxnStateId")]
        public virtual TxnStateEntity? TxnState { get; set; }
    }
}
