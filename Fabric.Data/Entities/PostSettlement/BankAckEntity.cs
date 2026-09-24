using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Bank acknowledgment entity.
    /// Tracks acknowledgments from banks at various stages of the payment chain.
    /// </summary>
    [Table("bank_ack", Schema = "settlement")]
    [Index(nameof(PaymentId), nameof(BankRole))]
    [Index(nameof(AckRef))]
    [Index(nameof(AckAt))]
    [Index(nameof(AckStatus))]
    public class BankAckEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment</summary>
        [Required]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>Role of the bank in the payment chain</summary>
        [Required]
        [Column("bank_role")]
        [MaxLength(30)]
        public string BankRole { get; set; } = "SENDER_BANK";

        /// <summary>Name of the bank</summary>
        [Required]
        [Column("bank_name")]
        [MaxLength(255)]
        public string BankName { get; set; } = string.Empty;

        /// <summary>SWIFT/BIC code of the bank</summary>
        [Column("swift")]
        [MaxLength(11)]
        public string? Swift { get; set; }

        /// <summary>Acknowledgment status</summary>
        [Required]
        [Column("ack_status")]
        [MaxLength(30)]
        public string AckStatus { get; set; } = "ACCEPTED";

        /// <summary>Bank's reference for this acknowledgment</summary>
        [Column("ack_ref")]
        [MaxLength(100)]
        public string? AckRef { get; set; }

        /// <summary>Timestamp of the acknowledgment</summary>
        [Required]
        [Column("ack_at")]
        public DateTime AckAt { get; set; }

        /// <summary>SHA-256 hash of the raw payload for integrity</summary>
        [Column("raw_payload_hash")]
        [MaxLength(64)]
        public string? RawPayloadHash { get; set; }

        /// <summary>Message type (e.g., MT199, pacs.002)</summary>
        [Column("message_type")]
        [MaxLength(50)]
        public string? MessageType { get; set; }

        /// <summary>Reason code if rejected/returned</summary>
        [Column("reason_code")]
        [MaxLength(50)]
        public string? ReasonCode { get; set; }

        /// <summary>Reason description if rejected/returned</summary>
        [Column("reason_description")]
        [MaxLength(500)]
        public string? ReasonDescription { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>User/system that created this record</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Navigation property to Payment</summary>
        [ForeignKey(nameof(PaymentId))]
        public virtual PaymentEntity? Payment { get; set; }
    }
}
