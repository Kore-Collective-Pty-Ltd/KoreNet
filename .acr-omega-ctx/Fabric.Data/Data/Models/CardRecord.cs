using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("CardRecords")]
    public class CardRecord
    {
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

        [Column("HolderKoreId")]
        public string HolderKoreId { get; set; }

        [Column("Status")]
        public string Status { get; set; } = "ACTIVE";

        [Column("Currency")]
        public string Currency { get; set; } = "ZAR";

        [Column("IsVirtual")]
        public bool IsVirtual { get; set; }

        [Column("IsPrimaryFunding")]
        public bool IsPrimaryFunding { get; set; }

        [Column("Balance")]
        public double Balance { get; set; }

        [Column("AvailableBalance")]
        public double AvailableBalance { get; set; }

        [Column("PendingBalance")]
        public double PendingBalance { get; set; }

        [Column("ExpiryMonth")]
        public int? ExpiryMonth { get; set; }

        [Column("ExpiryYear")]
        public int? ExpiryYear { get; set; }

        [Column("AutoTopupEnabled")]
        public bool AutoTopupEnabled { get; set; }

        [Column("AutoTopupThreshold")]
        public double AutoTopupThreshold { get; set; }

        [Column("AutoTopupAmount")]
        public double AutoTopupAmount { get; set; }

        [Column("DailyLimit")]
        public double? DailyLimit { get; set; }

        [Column("WeeklyLimit")]
        public double? WeeklyLimit { get; set; }

        [Column("MonthlyLimit")]
        public double? MonthlyLimit { get; set; }

        [Column("PerTransactionLimit")]
        public double? PerTransactionLimit { get; set; }

        [Column("AtmDailyLimit")]
        public double? AtmDailyLimit { get; set; }

        [Column("ThreeDSecureEnabled")]
        public bool ThreeDSecureEnabled { get; set; } = true;

        [Column("ContactlessEnabled")]
        public bool ContactlessEnabled { get; set; } = true;

        [Column("OnlineTransactionsEnabled")]
        public bool OnlineTransactionsEnabled { get; set; } = true;

        [Column("InternationalTransactionsEnabled")]
        public bool InternationalTransactionsEnabled { get; set; } = true;

        [Column("AtmWithdrawalsEnabled")]
        public bool AtmWithdrawalsEnabled { get; set; } = true;

        [Column("LedgerSyncEnabled")]
        public bool LedgerSyncEnabled { get; set; } = true;

        [Column("BalanceSyncEnabled")]
        public bool BalanceSyncEnabled { get; set; } = true;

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

        [Column("AuditTrail")]
        public string AuditTrail { get; set; }

        [Column("MerchantRestrictions")]
        public string MerchantRestrictions { get; set; }

        [Column("NotificationPreferences")]
        public string NotificationPreferences { get; set; }

        [Column("LastTransactionDate")]
        public DateTime? LastTransactionDate { get; set; }

        // ── Convenience aliases ──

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
        public DateTime LastModified
        {
            get => UpdatedAt;
            set => UpdatedAt = value;
        }
    }
}
