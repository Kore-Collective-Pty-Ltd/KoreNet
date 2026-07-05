using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.CardIssuance
{
    /// <summary>
    /// Represents the binding between a Treasury Vault and a card instrument.
    /// All lifecycle transitions require LICK signature for authorization.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    [Table("vault_instrument_bindings")]
    public class VaultInstrumentBindingEntity
    {
        [Key]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("vault_id")]
        [MaxLength(100)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [Column("instrument_type")]
        [MaxLength(50)]
        public string InstrumentType { get; set; } = "CARD";

        [Required]
        [Column("issued_card_id")]
        public long IssuedCardId { get; set; }

        [Required]
        [Column("binding_state")]
        [MaxLength(50)]
        public string BindingState { get; set; } = VaultBindingState.PROPOSED;

        [Required]
        [Column("spending_state")]
        [MaxLength(50)]
        public string SpendingState { get; set; } = VaultSpendingState.HARD_BLOCK;

        [Column("limits_profile_id")]
        public long? LimitsProfileId { get; set; }

        [Required]
        [Column("liquidity_direction")]
        [MaxLength(50)]
        public string LiquidityDirection { get; set; } = LiquidityDirectionType.VAULT_ONLY;

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        [Column("lick_signature_timestamp")]
        public DateTime? LickSignatureTimestamp { get; set; }

        [Column("lick_variant")]
        [MaxLength(100)]
        public string? LickVariant { get; set; }

        [Column("authorized_by")]
        [MaxLength(200)]
        public string? AuthorizedBy { get; set; }

        [Column("authorization_notes")]
        public string? AuthorizationNotes { get; set; }

        [Column("dampening_window_ends_at")]
        public DateTime? DampeningWindowEndsAt { get; set; }

        [Column("freeze_reason")]
        [MaxLength(500)]
        public string? FreezeReason { get; set; }

        [Column("freeze_initiated_by")]
        [MaxLength(100)]
        public string? FreezeInitiatedBy { get; set; }

        [Column("frozen_at")]
        public DateTime? FrozenAt { get; set; }

        [Column("unbound_at")]
        public DateTime? UnboundAt { get; set; }

        [Column("unbind_reason")]
        [MaxLength(500)]
        public string? UnbindReason { get; set; }

        [Column("sentinel_alert_id")]
        [MaxLength(100)]
        public string? SentinelAlertId { get; set; }

        [Column("risk_score")]
        public int? RiskScore { get; set; }

        [Column("last_risk_assessment_at")]
        public DateTime? LastRiskAssessmentAt { get; set; }

        [Column("auto_topup_enabled")]
        public bool AutoTopupEnabled { get; set; } = false;

        [Column("auto_topup_threshold")]
        [Precision(18, 2)]
        public decimal? AutoTopupThreshold { get; set; }

        [Column("auto_topup_amount")]
        [Precision(18, 2)]
        public decimal? AutoTopupAmount { get; set; }

        [Column("auto_topup_currency")]
        [MaxLength(3)]
        public string? AutoTopupCurrency { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        // Navigation properties
        [ForeignKey("IssuedCardId")]
        public virtual IssuedCardEntity? IssuedCard { get; set; }

        [ForeignKey("LimitsProfileId")]
        public virtual LimitsProfileEntity? LimitsProfile { get; set; }
    }

    /// <summary>
    /// Vault binding state values
    /// </summary>
    public static class VaultBindingState
    {
        public const string PROPOSED = "PROPOSED";
        public const string PENDING_ACTIVATION = "PENDING_ACTIVATION";
        public const string ACTIVE_BOUND = "ACTIVE_BOUND";
        public const string FROZEN = "FROZEN";
        public const string UNBOUND = "UNBOUND";
    }

    /// <summary>
    /// Vault spending state values
    /// </summary>
    public static class VaultSpendingState
    {
        public const string HARD_BLOCK = "HARD_BLOCK";
        public const string ALLOW_LIMITED = "ALLOW_LIMITED";
        public const string ALLOW = "ALLOW";
    }

    /// <summary>
    /// Liquidity direction type values
    /// </summary>
    public static class LiquidityDirectionType
    {
        public const string VAULT_ONLY = "VAULT_ONLY";
        public const string TWO_WAY = "TWO_WAY";
    }
}
