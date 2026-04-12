using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("CardRecords")]
    public class CardRecord
    {
        // ── Columns that exist in production DB ──

        [Key]
        [Column("Id")]
        public string Id { get; set; }

        [Required]
        [Column("CardNumberHash")]
        public string CardNumberHash { get; set; }

        [Column("LastFourDigits")]
        public string LastFourDigits { get; set; }

        [Column("CardBrand")]
        public string CardBrand { get; set; }

        [Column("CardType")]
        public string CardType { get; set; }

        [Column("VaultId")]
        public string VaultId { get; set; }

        [Column("CardholderName")]
        public string CardholderName { get; set; }

        [Column("CardholderEmail")]
        public string CardholderEmail { get; set; }

        [Column("CardholderPhone")]
        public string CardholderPhone { get; set; }

        [Column("Status")]
        public string Status { get; set; } = "ACTIVE";

        [Column("Currency")]
        public string Currency { get; set; } = "ZAR";

        [Column("IsVirtual")]
        public bool IsVirtual { get; set; }

        [Column("ExpiryMonth")]
        public int? ExpiryMonth { get; set; }

        [Column("ExpiryYear")]
        public int? ExpiryYear { get; set; }

        [Column("DailyLimit")]
        public double? DailyLimit { get; set; }

        [Column("MonthlyLimit")]
        public double? MonthlyLimit { get; set; }

        [Column("ThreeDSecureEnabled")]
        public bool ThreeDSecureEnabled { get; set; } = true;

        [Column("ThreeDSecureEnrollmentId")]
        public string ThreeDSecureEnrollmentId { get; set; }

        [Column("FundingSourceRegistrationId")]
        public string FundingSourceRegistrationId { get; set; }

        [Column("ActivatedAt")]
        public DateTime? ActivatedAt { get; set; }

        [Column("BlockedAt")]
        public DateTime? BlockedAt { get; set; }

        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("UpdatedAt")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        // ── Convenience aliases (not mapped to DB columns) ──

        [NotMapped]
        public string CardLast4
        {
            get => LastFourDigits;
            set => LastFourDigits = value;
        }

        [NotMapped]
        public string CardNetwork
        {
            get => CardBrand;
            set => CardBrand = value;
        }

        [NotMapped]
        public string HolderKoreId { get; set; }

        [NotMapped]
        public bool IsPrimaryFunding { get; set; }

        [NotMapped]
        public double Balance { get; set; }

        [NotMapped]
        public double AvailableBalance { get; set; }

        [NotMapped]
        public double PendingBalance { get; set; }

        [NotMapped]
        public bool IsActive
        {
            get => Status == "ACTIVE";
            set => Status = value ? "ACTIVE" : "INACTIVE";
        }

        [NotMapped]
        public bool IsLocked
        {
            get => BlockedAt.HasValue;
            set => BlockedAt = value ? DateTime.UtcNow : null;
        }

        [NotMapped]
        public bool AutoTopupEnabled { get; set; }

        [NotMapped]
        public double AutoTopupThreshold { get; set; }

        [NotMapped]
        public double AutoTopupAmount { get; set; }

        [NotMapped]
        public double? WeeklyLimit { get; set; }

        [NotMapped]
        public double? PerTransactionLimit { get; set; }

        [NotMapped]
        public double? AtmDailyLimit { get; set; }

        [NotMapped]
        public bool ContactlessEnabled { get; set; } = true;

        [NotMapped]
        public bool OnlineTransactionsEnabled { get; set; } = true;

        [NotMapped]
        public bool InternationalTransactionsEnabled { get; set; } = true;

        [NotMapped]
        public bool AtmWithdrawalsEnabled { get; set; } = true;

        [NotMapped]
        public bool LedgerSyncEnabled { get; set; } = true;

        [NotMapped]
        public bool BalanceSyncEnabled { get; set; } = true;

        [NotMapped]
        public DateTime LastModified
        {
            get => UpdatedAt;
            set => UpdatedAt = value;
        }

        [NotMapped]
        public string AuditTrail { get; set; }

        [NotMapped]
        public string MerchantRestrictions { get; set; }

        [NotMapped]
        public string NotificationPreferences { get; set; }

        [NotMapped]
        public DateTime? LastTransactionDate { get; set; }
    }
}
