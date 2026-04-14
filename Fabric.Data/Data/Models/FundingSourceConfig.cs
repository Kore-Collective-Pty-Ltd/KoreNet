using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("FundingSourceConfigs")]
    public class FundingSourceConfig
    {
        [Key]
        [Column("Id")]
        public string Id { get; set; }

        [Required]
        [Column("PairingId")]
        public string PairingId { get; set; }

        [Required]
        [Column("VaultId")]
        public string VaultId { get; set; }

        [Required]
        [Column("CardId")]
        public string CardId { get; set; }

        [Column("IsPrimary")]
        public bool IsPrimary { get; set; } = true;

        [Column("AutoTopUpEnabled")]
        public bool AutoTopUpEnabled { get; set; } = true;

        [Column("AutoTopUpThreshold")]
        public double? AutoTopUpThreshold { get; set; }

        [Column("AutoTopUpAmount")]
        public double? AutoTopUpAmount { get; set; }

        /// <summary>
        /// When true, the vault has no upper limit for auto top-up — funds flow from
        /// vault to card without a ceiling cap.
        /// </summary>
        [Column("NoLimitTopUp")]
        public bool NoLimitTopUp { get; set; }

        [Column("DailyTopUpLimit")]
        public double? DailyTopUpLimit { get; set; }

        [Column("MonthlyTopUpLimit")]
        public double? MonthlyTopUpLimit { get; set; }

        [Column("FundingPriority")]
        public int FundingPriority { get; set; } = 1;

        [Column("FundingMode")]
        public string FundingMode { get; set; } = "VAULT_PRIMARY";

        [Column("SettlementType")]
        public string SettlementType { get; set; } = "T0_IMMEDIATE";

        [Column("Status")]
        public string Status { get; set; } = "ACTIVE";

        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("LastModified")]
        public DateTime LastModified { get; set; } = DateTime.UtcNow;

        [Column("AuditTrail")]
        public string AuditTrail { get; set; }
    }
}
