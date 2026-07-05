using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.CardIssuance
{
    /// <summary>
    /// Represents a limits profile for card spending controls.
    /// Includes daily/per-transaction limits, ATM controls, MCC rules, geo rules, and velocity rules.
    /// KoreOne Global Black Mastercard World Elite issuing program.
    /// </summary>
    [Table("limits_profiles")]
    public class LimitsProfileEntity
    {
        [Key]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("profile_name")]
        [MaxLength(200)]
        public string ProfileName { get; set; } = string.Empty;

        [Column("profile_description")]
        [MaxLength(1000)]
        public string? ProfileDescription { get; set; }

        [Required]
        [Column("program_code")]
        [MaxLength(100)]
        public string ProgramCode { get; set; } = "KOREONE_GLOBAL_BLACK_WE";

        [Required]
        [Column("daily_limit")]
        [Precision(18, 2)]
        public decimal DailyLimit { get; set; }

        [Required]
        [Column("per_transaction_limit")]
        [Precision(18, 2)]
        public decimal PerTransactionLimit { get; set; }

        [Column("weekly_limit")]
        [Precision(18, 2)]
        public decimal? WeeklyLimit { get; set; }

        [Column("monthly_limit")]
        [Precision(18, 2)]
        public decimal? MonthlyLimit { get; set; }

        [Column("annual_limit")]
        [Precision(18, 2)]
        public decimal? AnnualLimit { get; set; }

        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "USD";

        [Required]
        [Column("atm_allowed")]
        public bool AtmAllowed { get; set; } = true;

        [Column("atm_daily_limit")]
        [Precision(18, 2)]
        public decimal? AtmDailyLimit { get; set; }

        [Column("atm_per_transaction_limit")]
        [Precision(18, 2)]
        public decimal? AtmPerTransactionLimit { get; set; }

        [Column("atm_weekly_limit")]
        [Precision(18, 2)]
        public decimal? AtmWeeklyLimit { get; set; }

        [Required]
        [Column("online_allowed")]
        public bool OnlineAllowed { get; set; } = true;

        [Column("online_daily_limit")]
        [Precision(18, 2)]
        public decimal? OnlineDailyLimit { get; set; }

        [Required]
        [Column("contactless_allowed")]
        public bool ContactlessAllowed { get; set; } = true;

        [Column("contactless_per_transaction_limit")]
        [Precision(18, 2)]
        public decimal? ContactlessPerTransactionLimit { get; set; }

        [Column("contactless_daily_limit")]
        [Precision(18, 2)]
        public decimal? ContactlessDailyLimit { get; set; }

        [Required]
        [Column("international_allowed")]
        public bool InternationalAllowed { get; set; } = true;

        [Column("international_daily_limit")]
        [Precision(18, 2)]
        public decimal? InternationalDailyLimit { get; set; }

        [Column("mcc_allowlist_json")]
        public string? MccAllowlistJson { get; set; }

        [Column("mcc_blocklist_json")]
        public string? MccBlocklistJson { get; set; }

        [Column("merchant_allowlist_json")]
        public string? MerchantAllowlistJson { get; set; }

        [Column("merchant_blocklist_json")]
        public string? MerchantBlocklistJson { get; set; }

        [Column("geo_rules_json")]
        public string? GeoRulesJson { get; set; }

        [Column("velocity_rules_json")]
        public string? VelocityRulesJson { get; set; }

        [Column("time_based_rules_json")]
        public string? TimeBasedRulesJson { get; set; }

        [Column("risk_rules_json")]
        public string? RiskRulesJson { get; set; }

        [Required]
        [Column("is_default")]
        public bool IsDefault { get; set; } = false;

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("effective_from")]
        public DateTime? EffectiveFrom { get; set; }

        [Column("effective_until")]
        public DateTime? EffectiveUntil { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("approved_by")]
        [MaxLength(100)]
        public string? ApprovedBy { get; set; }

        [Column("approved_at")]
        public DateTime? ApprovedAt { get; set; }

        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }
}
