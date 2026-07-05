using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CardIssuance
{
    /// <summary>
    /// Represents an individual blank card stock item within a batch.
    /// Tracks the lifecycle from blank stock through personalization and shipping.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    [Table("card_stock_items")]
    public class CardStockItemEntity
    {
        [Key]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("batch_id")]
        public long BatchId { get; set; }

        [Column("physical_serial_ref")]
        [MaxLength(100)]
        public string? PhysicalSerialRef { get; set; }

        [Column("chip_uid")]
        [MaxLength(100)]
        public string? ChipUid { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = CardStockItemStatus.BLANK;

        [Column("reserved_for_tenant_id")]
        [MaxLength(100)]
        public string? ReservedForTenantId { get; set; }

        [Column("reserved_at")]
        public DateTime? ReservedAt { get; set; }

        [Column("personalized_at")]
        public DateTime? PersonalizedAt { get; set; }

        [Column("shipped_at")]
        public DateTime? ShippedAt { get; set; }

        [Column("destroyed_at")]
        public DateTime? DestroyedAt { get; set; }

        [Column("issued_card_id")]
        public long? IssuedCardId { get; set; }

        [Column("personalization_job_ref")]
        [MaxLength(100)]
        public string? PersonalizationJobRef { get; set; }

        [Column("shipping_tracking_ref")]
        [MaxLength(200)]
        public string? ShippingTrackingRef { get; set; }

        [Column("shipping_carrier")]
        [MaxLength(100)]
        public string? ShippingCarrier { get; set; }

        [Column("shipping_address_encrypted")]
        public string? ShippingAddressEncrypted { get; set; }

        [Column("destruction_reason")]
        [MaxLength(500)]
        public string? DestructionReason { get; set; }

        [Column("destruction_certificate_ref")]
        [MaxLength(100)]
        public string? DestructionCertificateRef { get; set; }

        [Column("qc_status")]
        [MaxLength(50)]
        public string? QcStatus { get; set; }

        [Column("qc_notes")]
        public string? QcNotes { get; set; }

        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        // Navigation properties
        [ForeignKey("BatchId")]
        public virtual CardStockBatchEntity? Batch { get; set; }

        [ForeignKey("IssuedCardId")]
        public virtual IssuedCardEntity? IssuedCard { get; set; }
    }

    /// <summary>
    /// Card stock item status values
    /// </summary>
    public static class CardStockItemStatus
    {
        public const string BLANK = "BLANK";
        public const string RESERVED = "RESERVED";
        public const string PERSONALIZED = "PERSONALIZED";
        public const string SHIPPED = "SHIPPED";
        public const string DESTROYED = "DESTROYED";
    }
}
