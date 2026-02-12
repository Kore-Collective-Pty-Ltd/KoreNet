using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Security.Cryptography;

namespace Fabric.Data.Entities.CardIssuance
{
    /// <summary>
    /// Represents an issued card in the KoreOne card program.
    /// Supports multiple card networks (MASTERCARD, VISA) and product tiers (WORLD_ELITE, INFINITE, etc.).
    /// Tracks the full lifecycle from issuance through activation, suspension, and closure.
    /// </summary>
    [Table("issued_cards")]
    public class IssuedCardEntity
    {
        [Key]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("external_card_id")]
        public Guid ExternalCardId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));

        [Required]
        [Column("program_code")]
        [MaxLength(100)]
        public string ProgramCode { get; set; } = "KOREONE_GLOBAL_BLACK_WE";

        [Column("processor_card_ref")]
        [MaxLength(200)]
        public string? ProcessorCardRef { get; set; }

        [Required]
        [Column("masked_pan")]
        [MaxLength(20)]
        public string MaskedPan { get; set; } = string.Empty;

        [Required]
        [Column("expiry_mmyy")]
        [MaxLength(4)]
        public string ExpiryMmyy { get; set; } = string.Empty;

        [Required]
        [Column("scheme")]
        [MaxLength(50)]
        public string Scheme { get; set; } = "MASTERCARD";

        [Required]
        [Column("product_tier")]
        [MaxLength(50)]
        public string ProductTier { get; set; } = "WORLD_ELITE";

        [Required]
        [Column("card_type")]
        [MaxLength(50)]
        public string CardType { get; set; } = IssuedCardType.PHYSICAL;

        [Required]
        [Column("lifecycle_status")]
        [MaxLength(50)]
        public string LifecycleStatus { get; set; } = IssuedCardLifecycleStatus.ISSUED;

        [Required]
        [Column("activation_status")]
        [MaxLength(50)]
        public string ActivationStatus { get; set; } = IssuedCardActivationStatus.NOT_ACTIVATED;

        [Required]
        [Column("cvv_status")]
        [MaxLength(50)]
        public string CvvStatus { get; set; } = "PROCESSOR_SIDE_ONLY";

        [Required]
        [Column("pin_status")]
        [MaxLength(50)]
        public string PinStatus { get; set; } = IssuedCardPinStatus.UNKNOWN;

        [Column("mirror_group_id")]
        public Guid? MirrorGroupId { get; set; }

        [Column("cardholder_name_encrypted")]
        public string? CardholderNameEncrypted { get; set; }

        [Column("cardholder_kore_id")]
        [MaxLength(100)]
        public string? CardholderKoreId { get; set; }

        [Column("billing_address_encrypted")]
        public string? BillingAddressEncrypted { get; set; }

        [Column("shipping_address_encrypted")]
        public string? ShippingAddressEncrypted { get; set; }

        [Column("card_stock_item_id")]
        public long? CardStockItemId { get; set; }

        [Column("limits_profile_id")]
        public long? LimitsProfileId { get; set; }

        [Column("replacement_for_card_id")]
        public long? ReplacementForCardId { get; set; }

        [Column("replacement_reason")]
        [MaxLength(200)]
        public string? ReplacementReason { get; set; }

        [Column("last_transaction_at")]
        public DateTime? LastTransactionAt { get; set; }

        [Column("last_authorization_at")]
        public DateTime? LastAuthorizationAt { get; set; }

        [Column("fraud_block_at")]
        public DateTime? FraudBlockAt { get; set; }

        [Column("fraud_block_reason")]
        [MaxLength(500)]
        public string? FraudBlockReason { get; set; }

        [Column("closure_reason")]
        [MaxLength(500)]
        public string? ClosureReason { get; set; }

        [Column("closure_requested_by")]
        [MaxLength(100)]
        public string? ClosureRequestedBy { get; set; }

        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("suspended_at")]
        public DateTime? SuspendedAt { get; set; }

        [Column("closed_at")]
        public DateTime? ClosedAt { get; set; }

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        // Navigation properties
        [ForeignKey("CardStockItemId")]
        public virtual CardStockItemEntity? CardStockItem { get; set; }

        [ForeignKey("LimitsProfileId")]
        public virtual LimitsProfileEntity? LimitsProfile { get; set; }

        [ForeignKey("ReplacementForCardId")]
        public virtual IssuedCardEntity? ReplacementForCard { get; set; }

        public virtual ICollection<VirtualCardMirrorEntity> VirtualMirrors { get; set; } = new List<VirtualCardMirrorEntity>();
        public virtual ICollection<VaultInstrumentBindingEntity> VaultBindings { get; set; } = new List<VaultInstrumentBindingEntity>();
        public virtual ICollection<CardIssuanceAuditEventEntity> AuditEvents { get; set; } = new List<CardIssuanceAuditEventEntity>();
    }

    /// <summary>
    /// Issued card type values
    /// </summary>
    public static class IssuedCardType
    {
        public const string PHYSICAL = "PHYSICAL";
        public const string VIRTUAL = "VIRTUAL";
    }

    /// <summary>
    /// Issued card lifecycle status values
    /// </summary>
    public static class IssuedCardLifecycleStatus
    {
        public const string REQUESTED = "REQUESTED";
        public const string ISSUED = "ISSUED";
        public const string ACTIVE = "ACTIVE";
        public const string SUSPENDED = "SUSPENDED";
        public const string CLOSED = "CLOSED";
    }

    /// <summary>
    /// Issued card activation status values
    /// </summary>
    public static class IssuedCardActivationStatus
    {
        public const string NOT_ACTIVATED = "NOT_ACTIVATED";
        public const string ACTIVATED = "ACTIVATED";
    }

    /// <summary>
    /// Issued card PIN status values
    /// </summary>
    public static class IssuedCardPinStatus
    {
        public const string UNKNOWN = "UNKNOWN";
        public const string SET = "SET";
        public const string CHANGE_PENDING = "CHANGE_PENDING";
    }
}
