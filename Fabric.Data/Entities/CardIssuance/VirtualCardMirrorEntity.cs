using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CardIssuance
{
    /// <summary>
    /// Represents a virtual card mirror that links physical and virtual cards.
    /// Virtual cards may be created before physical shipment and inherit vault bindings and limits.
    /// Physical activation auto-merges into the mirror group.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    [Table("virtual_card_mirrors")]
    public class VirtualCardMirrorEntity
    {
        [Key]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("mirror_group_id")]
        public Guid MirrorGroupId { get; set; }

        [Required]
        [Column("issued_card_id")]
        public long IssuedCardId { get; set; }

        [Column("virtual_token_ref")]
        [MaxLength(200)]
        public string? VirtualTokenRef { get; set; }

        [Column("device_account_number")]
        [MaxLength(100)]
        public string? DeviceAccountNumber { get; set; }

        [Required]
        [Column("wallet_provisioning_state")]
        [MaxLength(50)]
        public string WalletProvisioningState { get; set; } = WalletProvisioningStatus.NOT_PROVISIONED;

        [Required]
        [Column("mirror_state")]
        [MaxLength(50)]
        public string MirrorState { get; set; } = VirtualCardMirrorState.VIRTUAL_ONLY;

        [Required]
        [Column("token_status")]
        [MaxLength(50)]
        public string TokenStatus { get; set; } = VirtualCardTokenStatus.REQUESTED;

        [Column("wallet_provider")]
        [MaxLength(100)]
        public string? WalletProvider { get; set; }

        [Column("wallet_account_id")]
        [MaxLength(200)]
        public string? WalletAccountId { get; set; }

        [Column("device_type")]
        [MaxLength(50)]
        public string? DeviceType { get; set; }

        [Column("device_name")]
        [MaxLength(200)]
        public string? DeviceName { get; set; }

        [Column("device_id")]
        [MaxLength(200)]
        public string? DeviceId { get; set; }

        [Column("device_id_encrypted")]
        public string? DeviceIdEncrypted { get; set; }

        [Column("token_requestor_id")]
        [MaxLength(100)]
        public string? TokenRequestorId { get; set; }

        [Column("token_reference_id")]
        [MaxLength(200)]
        public string? TokenReferenceId { get; set; }

        [Column("token_expiry_mmyy")]
        [MaxLength(4)]
        public string? TokenExpiryMmyy { get; set; }

        [Column("last_four_dpan")]
        [MaxLength(4)]
        public string? LastFourDpan { get; set; }

        [Column("provisioned_at")]
        public DateTime? ProvisionedAt { get; set; }

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("suspended_at")]
        public DateTime? SuspendedAt { get; set; }

        [Column("deactivated_at")]
        public DateTime? DeactivatedAt { get; set; }

        [Column("suspension_reason")]
        [MaxLength(500)]
        public string? SuspensionReason { get; set; }

        [Column("deactivation_reason")]
        [MaxLength(500)]
        public string? DeactivationReason { get; set; }

        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        // Navigation property
        [ForeignKey("IssuedCardId")]
        public virtual IssuedCardEntity? IssuedCard { get; set; }
    }

    /// <summary>
    /// Wallet provisioning status values
    /// </summary>
    public static class WalletProvisioningStatus
    {
        public const string NOT_PROVISIONED = "NOT_PROVISIONED";
        public const string PROVISIONING = "PROVISIONING";
        public const string PROVISIONED = "PROVISIONED";
        public const string FAILED = "FAILED";
    }

    /// <summary>
    /// Virtual card mirror state values
    /// </summary>
    public static class VirtualCardMirrorState
    {
        public const string VIRTUAL_ONLY = "VIRTUAL_ONLY";
        public const string PHYSICAL_ONLY = "PHYSICAL_ONLY";
        public const string BOTH = "BOTH";
    }

    /// <summary>
    /// Virtual card token status values
    /// </summary>
    public static class VirtualCardTokenStatus
    {
        public const string REQUESTED = "REQUESTED";
        public const string ACTIVE = "ACTIVE";
        public const string SUSPENDED = "SUSPENDED";
        public const string DEACTIVATED = "DEACTIVATED";
    }

    /// <summary>
    /// Virtual card wallet provisioning state values (alias for WalletProvisioningStatus)
    /// </summary>
    public static class VirtualCardWalletProvisioningState
    {
        public const string NOT_PROVISIONED = "NOT_PROVISIONED";
        public const string PROVISIONING = "PROVISIONING";
        public const string PROVISIONED = "PROVISIONED";
        public const string FAILED = "FAILED";
    }
}
