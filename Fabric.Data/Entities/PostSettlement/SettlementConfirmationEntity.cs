using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.PostSettlement
{
    /// <summary>
    /// Settlement confirmation from clearing systems.
    /// Records when a payment has been settled/confirmed by the clearing infrastructure.
    /// </summary>
    [Table("settlement_confirmation", Schema = "settlement")]
    [Index(nameof(PaymentId))]
    [Index(nameof(ClearingRef))]
    [Index(nameof(ConfirmedAt))]
    [Index(nameof(Status))]
    public class SettlementConfirmationEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment</summary>
        [Required]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>Clearing system identifier</summary>
        [Required]
        [Column("clearing_system")]
        [MaxLength(20)]
        public string ClearingSystem { get; set; } = "SWIFT";

        /// <summary>Clearing reference from the system</summary>
        [Column("clearing_ref")]
        [MaxLength(100)]
        public string? ClearingRef { get; set; }

        /// <summary>Timestamp when settlement was confirmed</summary>
        [Required]
        [Column("confirmed_at")]
        public DateTime ConfirmedAt { get; set; }

        /// <summary>Settlement status</summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = "PROCESSED";

        /// <summary>SHA-256 hash of the raw payload for integrity</summary>
        [Column("raw_payload_hash")]
        [MaxLength(64)]
        public string? RawPayloadHash { get; set; }

        /// <summary>Source of the confirmation</summary>
        [Required]
        [Column("source")]
        [MaxLength(30)]
        public string Source { get; set; } = "BANK_API";

        /// <summary>Value date of the settlement</summary>
        [Column("value_date")]
        public DateTime? ValueDate { get; set; }

        /// <summary>Settlement amount (may differ from original)</summary>
        [Column("settlement_amount")]
        [Precision(20, 2)]
        public decimal? SettlementAmount { get; set; }

        /// <summary>Settlement currency</summary>
        [Column("settlement_currency")]
        [MaxLength(3)]
        public string? SettlementCurrency { get; set; }

        /// <summary>Exchange rate if currency conversion occurred</summary>
        [Column("exchange_rate")]
        [Precision(18, 8)]
        public decimal? ExchangeRate { get; set; }

        /// <summary>Fees charged by the clearing system</summary>
        [Column("fees")]
        [Precision(18, 2)]
        public decimal? Fees { get; set; }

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
