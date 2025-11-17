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

        [Required]
        [Column("CardLast4")]
        public string CardLast4 { get; set; }

        [Required]
        [Column("CardNetwork")]
        public string CardNetwork { get; set; }

        [Column("VaultId")]
        public string VaultId { get; set; }

        [Column("IsPrimaryFunding")]
        public bool IsPrimaryFunding { get; set; }

        [Column("Balance")]
        public double Balance { get; set; }

        [Column("Currency")]
        public string Currency { get; set; } = "ZAR";

        [Column("AvailableBalance")]
        public double AvailableBalance { get; set; }

        [Column("PendingBalance")]
        public double PendingBalance { get; set; }

        [Column("IsActive")]
        public bool IsActive { get; set; } = true;

        [Column("IsLocked")]
        public bool IsLocked { get; set; } = false;

        [Column("LockReason")]
        public string LockReason { get; set; }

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

        [Column("IssuerRegistrationId")]
        public string IssuerRegistrationId { get; set; }

        [Column("IssuerRegistrationStatus")]
        public string IssuerRegistrationStatus { get; set; }

        [Column("IssuerRegistrationDate")]
        public DateTime? IssuerRegistrationDate { get; set; }

        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("LastModified")]
        public DateTime LastModified { get; set; } = DateTime.UtcNow;

        [Column("LastTransactionDate")]
        public DateTime? LastTransactionDate { get; set; }

        [Column("AuditTrail")]
        public string AuditTrail { get; set; }

        [Column("CardNumber")]
        public string CardNumber { get; set; }

        [Column("Issuer")]
        public string Issuer { get; set; }

        [Column("CardStatus")]
        public string CardStatus { get; set; }
    }
}
