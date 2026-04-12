using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("funding_source_configs")]
    public class FundingSourceConfig
    {
        [Key]
        [Column("id")]
        public string Id { get; set; }

        [Required]
        [Column("pairing_id")]
        public string PairingId { get; set; }

        [Required]
        [Column("vault_id")]
        public string VaultId { get; set; }

        [Required]
        [Column("card_id")]
        public string CardId { get; set; }

        [Column("is_primary")]
        public bool IsPrimary { get; set; } = true;

        [Column("auto_topup_enabled")]
        public bool AutoTopUpEnabled { get; set; } = true;

        [Column("auto_topup_threshold")]
        public double? AutoTopUpThreshold { get; set; }

        [Column("auto_topup_amount")]
        public double? AutoTopUpAmount { get; set; }

        /// <summary>
        /// When true, the vault has no upper limit for auto top-up — funds flow from
        /// vault to card without a ceiling cap.
        /// </summary>
        [Column("no_limit_topup")]
        public bool NoLimitTopUp { get; set; }

        [Column("daily_topup_limit")]
        public double? DailyTopUpLimit { get; set; }

        [Column("monthly_topup_limit")]
        public double? MonthlyTopUpLimit { get; set; }

        [Column("funding_priority")]
        public int FundingPriority { get; set; } = 1;

        [Column("funding_mode")]
        public string FundingMode { get; set; } = "VAULT_PRIMARY";

        [Column("settlement_type")]
        public string SettlementType { get; set; } = "T0_IMMEDIATE";

        [Column("status")]
        public string Status { get; set; } = "ACTIVE";

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("last_modified")]
        public DateTime LastModified { get; set; } = DateTime.UtcNow;

        [Column("audit_trail")]
        public string AuditTrail { get; set; }
    }
}
