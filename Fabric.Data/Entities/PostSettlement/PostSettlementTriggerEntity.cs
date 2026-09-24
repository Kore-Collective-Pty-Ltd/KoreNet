using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Sentinel trigger entity for post-settlement monitoring.
    /// Tracks monitoring triggers for payments requiring attention.
    /// </summary>
    [Table("post_settlement_trigger", Schema = "settlement")]
    [Index(nameof(PaymentId))]
    [Index(nameof(TriggerType))]
    [Index(nameof(Status))]
    [Index(nameof(ArmedAt))]
    [Index(nameof(FiredAt))]
    public class PostSettlementTriggerEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment (nullable for system-wide triggers)</summary>
        [Column("payment_id")]
        public Guid? PaymentId { get; set; }

        /// <summary>Type of trigger</summary>
        [Required]
        [Column("trigger_type")]
        [MaxLength(50)]
        public string TriggerType { get; set; } = string.Empty;

        /// <summary>Current status of the trigger</summary>
        [Required]
        [Column("status")]
        [MaxLength(20)]
        public string Status { get; set; } = "ARMED";

        /// <summary>When the trigger was armed</summary>
        [Required]
        [Column("armed_at")]
        public DateTime ArmedAt { get; set; }

        /// <summary>When the trigger fired</summary>
        [Column("fired_at")]
        public DateTime? FiredAt { get; set; }

        /// <summary>When the trigger was resolved</summary>
        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        /// <summary>Severity level</summary>
        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = "MEDIUM";

        /// <summary>Trigger payload/configuration as JSON</summary>
        [Column("payload", TypeName = "jsonb")]
        public string? Payload { get; set; }

        /// <summary>Whether LICK verification was performed</summary>
        [Required]
        [Column("lick_verified")]
        public bool LickVerified { get; set; } = false;

        /// <summary>LICK signature ID if verified</summary>
        [Column("lick_signature_id")]
        public Guid? LickSignatureId { get; set; }

        /// <summary>SLA deadline for this trigger</summary>
        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        /// <summary>Whether SLA was breached</summary>
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>Escalation level if escalated</summary>
        [Column("escalation_level")]
        public int? EscalationLevel { get; set; }

        /// <summary>Resolution notes</summary>
        [Column("resolution_notes")]
        [MaxLength(1000)]
        public string? ResolutionNotes { get; set; }

        /// <summary>Who resolved the trigger</summary>
        [Column("resolved_by")]
        [MaxLength(100)]
        public string? ResolvedBy { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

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

        /// <summary>Navigation property to Payment</summary>
        [ForeignKey(nameof(PaymentId))]
        public virtual PaymentEntity? Payment { get; set; }
    }
}
