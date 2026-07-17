using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Payment state transition entity (immutable audit trail).
    /// Records every state change for a payment with full evidence.
    /// </summary>
    [Table("payment_state_transition", Schema = "settlement")]
    [Index(nameof(PaymentId))]
    [Index(nameof(At))]
    [Index(nameof(CorrelationId))]
    [Index(nameof(ToState))]
    public class PaymentStateTransitionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment</summary>
        [Required]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>State before the transition</summary>
        [Required]
        [Column("from_state")]
        [MaxLength(50)]
        public string FromState { get; set; } = string.Empty;

        /// <summary>State after the transition</summary>
        [Required]
        [Column("to_state")]
        [MaxLength(50)]
        public string ToState { get; set; } = string.Empty;

        /// <summary>What triggered this transition</summary>
        [Required]
        [Column("trigger")]
        [MaxLength(100)]
        public string Trigger { get; set; } = string.Empty;

        /// <summary>Actor that caused the transition (system/module/user)</summary>
        [Required]
        [Column("actor")]
        [MaxLength(255)]
        public string Actor { get; set; } = "SYSTEM";

        /// <summary>Timestamp of the transition</summary>
        [Required]
        [Column("at")]
        public DateTime At { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        /// <summary>Evidence references (ack IDs, settlement IDs, etc.) as JSON array</summary>
        [Column("evidence_refs", TypeName = "jsonb")]
        public string? EvidenceRefs { get; set; }

        /// <summary>Additional context/reason for the transition</summary>
        [Column("reason")]
        [MaxLength(500)]
        public string? Reason { get; set; }

        /// <summary>IP address of the actor (if applicable)</summary>
        [Column("actor_ip")]
        [MaxLength(45)]
        public string? ActorIp { get; set; }

        /// <summary>User agent of the actor (if applicable)</summary>
        [Column("actor_user_agent")]
        [MaxLength(500)]
        public string? ActorUserAgent { get; set; }

        /// <summary>LICK signature ID if this was a verified action</summary>
        [Column("lick_signature_id")]
        public Guid? LickSignatureId { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Navigation property to Payment</summary>
        [ForeignKey(nameof(PaymentId))]
        public virtual PaymentEntity? Payment { get; set; }
    }
}
