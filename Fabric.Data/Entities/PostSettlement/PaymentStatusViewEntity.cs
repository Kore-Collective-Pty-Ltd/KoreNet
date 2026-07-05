using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Materialized view entity for dashboard queries.
    /// Provides denormalized, query-optimized payment status data.
    /// </summary>
    [Table("payment_status_view", Schema = "settlement")]
    [Index(nameof(KoreId), IsUnique = true)]
    [Index(nameof(CurrentState))]
    [Index(nameof(VisibilityState))]
    [Index(nameof(IsFrozen))]
    [Index(nameof(SlaDeadline))]
    [Index(nameof(EscalationLevel))]
    [Index(nameof(UETR))]
    [Index(nameof(LastEvidenceAt))]
    public class PaymentStatusViewEntity
    {
        [Key]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>External KoreNet identifier</summary>
        [Required]
        [Column("kore_id")]
        public Guid KoreId { get; set; }

        /// <summary>Current payment state</summary>
        [Required]
        [Column("current_state")]
        [MaxLength(50)]
        public string CurrentState { get; set; } = "INITIATED";

        /// <summary>Customer visibility state</summary>
        [Required]
        [Column("visibility_state")]
        [MaxLength(30)]
        public string VisibilityState { get; set; } = "UNKNOWN";

        /// <summary>Whether the payment is frozen</summary>
        [Required]
        [Column("is_frozen")]
        public bool IsFrozen { get; set; } = false;

        /// <summary>Payment rail type</summary>
        [Required]
        [Column("rail")]
        [MaxLength(20)]
        public string Rail { get; set; } = "SWIFT";

        /// <summary>Payment amount</summary>
        [Required]
        [Column("amount")]
        [Precision(20, 2)]
        public decimal Amount { get; set; }

        /// <summary>Currency code</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "USD";

        /// <summary>Beneficiary name</summary>
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        /// <summary>Sender institution</summary>
        [Column("sender_institution")]
        [MaxLength(255)]
        public string? SenderInstitution { get; set; }

        /// <summary>Receiver institution</summary>
        [Column("receiver_institution")]
        [MaxLength(255)]
        public string? ReceiverInstitution { get; set; }

        /// <summary>UETR for SWIFT/ISO payments</summary>
        [Column("uetr")]
        public Guid? UETR { get; set; }

        /// <summary>Last evidence timestamp (ack, settlement, visibility update)</summary>
        [Column("last_evidence_at")]
        public DateTime? LastEvidenceAt { get; set; }

        /// <summary>Type of last evidence</summary>
        [Column("last_evidence_type")]
        [MaxLength(50)]
        public string? LastEvidenceType { get; set; }

        /// <summary>Current SLA deadline</summary>
        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        /// <summary>Whether SLA has been breached</summary>
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>Current escalation level (0 = none)</summary>
        [Column("escalation_level")]
        public int EscalationLevel { get; set; } = 0;

        /// <summary>Number of active triggers</summary>
        [Column("active_trigger_count")]
        public int ActiveTriggerCount { get; set; } = 0;

        /// <summary>Number of open escalations</summary>
        [Column("open_escalation_count")]
        public int OpenEscalationCount { get; set; } = 0;

        /// <summary>Latest settlement status</summary>
        [Column("settlement_status")]
        [MaxLength(30)]
        public string? SettlementStatus { get; set; }

        /// <summary>Latest bank ack status</summary>
        [Column("latest_ack_status")]
        [MaxLength(30)]
        public string? LatestAckStatus { get; set; }

        /// <summary>Whether customer visibility is confirmed</summary>
        [Column("customer_visible")]
        public bool CustomerVisible { get; set; } = false;

        /// <summary>Whether funds are available</summary>
        [Column("funds_available")]
        public bool FundsAvailable { get; set; } = false;

        /// <summary>Hold code if any</summary>
        [Column("hold_code")]
        [MaxLength(50)]
        public string? HoldCode { get; set; }

        /// <summary>Payment creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Last refresh timestamp</summary>
        [Required]
        [Column("refreshed_at")]
        public DateTime RefreshedAt { get; set; }
    }
}
