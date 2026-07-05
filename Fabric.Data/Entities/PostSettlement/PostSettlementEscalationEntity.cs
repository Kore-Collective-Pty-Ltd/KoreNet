using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Ops escalation entity for post-settlement issues.
    /// Tracks escalations to operations/compliance teams.
    /// </summary>
    [Table("post_settlement_escalation", Schema = "settlement")]
    [Index(nameof(PaymentId))]
    [Index(nameof(Level))]
    [Index(nameof(Status))]
    [Index(nameof(CreatedAt))]
    public class PostSettlementEscalationEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment</summary>
        [Required]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>Escalation level</summary>
        [Required]
        [Column("level")]
        [MaxLength(30)]
        public string Level { get; set; } = "BRANCH";

        /// <summary>Escalation status</summary>
        [Required]
        [Column("status")]
        [MaxLength(20)]
        public string Status { get; set; } = "OPEN";

        /// <summary>Communication channel used</summary>
        [Required]
        [Column("channel")]
        [MaxLength(20)]
        public string Channel { get; set; } = "EMAIL";

        /// <summary>Recipient of the escalation</summary>
        [Required]
        [Column("recipient")]
        [MaxLength(255)]
        public string Recipient { get; set; } = string.Empty;

        /// <summary>SHA-256 hash of the message sent</summary>
        [Column("message_hash")]
        [MaxLength(64)]
        public string? MessageHash { get; set; }

        /// <summary>Subject/title of the escalation</summary>
        [Column("subject")]
        [MaxLength(255)]
        public string? Subject { get; set; }

        /// <summary>Escalation reason</summary>
        [Required]
        [Column("reason")]
        [MaxLength(1000)]
        public string Reason { get; set; } = string.Empty;

        /// <summary>Reference to the trigger that caused this escalation</summary>
        [Column("trigger_id")]
        public Guid? TriggerId { get; set; }

        /// <summary>Ticket/case reference in external system</summary>
        [Column("external_ticket_ref")]
        [MaxLength(100)]
        public string? ExternalTicketRef { get; set; }

        /// <summary>When the escalation was acknowledged</summary>
        [Column("acked_at")]
        public DateTime? AckedAt { get; set; }

        /// <summary>Who acknowledged the escalation</summary>
        [Column("acked_by")]
        [MaxLength(100)]
        public string? AckedBy { get; set; }

        /// <summary>When the escalation was closed</summary>
        [Column("closed_at")]
        public DateTime? ClosedAt { get; set; }

        /// <summary>Who closed the escalation</summary>
        [Column("closed_by")]
        [MaxLength(100)]
        public string? ClosedBy { get; set; }

        /// <summary>Resolution notes</summary>
        [Column("resolution_notes")]
        [MaxLength(2000)]
        public string? ResolutionNotes { get; set; }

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

        /// <summary>Navigation property to Trigger</summary>
        [ForeignKey(nameof(TriggerId))]
        public virtual PostSettlementTriggerEntity? Trigger { get; set; }
    }
}
