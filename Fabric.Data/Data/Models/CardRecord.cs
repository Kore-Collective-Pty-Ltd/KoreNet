using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("cards")]
    public class CardRecord
    {
        [Key]
        [Column("id")]
        public string Id { get; set; }

        [Required]
        [Column("card_number_hash")]
        public string CardNumberHash { get; set; }

        [Required]
        [Column("card_last_4")]
        public string CardLast4 { get; set; }

        [Required]
        [Column("card_network")]
        public string CardNetwork { get; set; }

        [Column("vault_id")]
        public string VaultId { get; set; }

        [Column("is_primary_funding")]
        public bool IsPrimaryFunding { get; set; }

        [Column("balance")]
        public double Balance { get; set; }

        [Column("currency")]
        public string Currency { get; set; } = "ZAR";

        [Column("available_balance")]
        public double AvailableBalance { get; set; }

        [Column("pending_balance")]
        public double PendingBalance { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("is_locked")]
        public bool IsLocked { get; set; } = false;

        [Column("lock_reason")]
        public string LockReason { get; set; }

        [Column("auto_topup_enabled")]
        public bool AutoTopupEnabled { get; set; }

        [Column("auto_topup_threshold")]
        public double AutoTopupThreshold { get; set; }

        [Column("auto_topup_amount")]
        public double AutoTopupAmount { get; set; }

        [Column("daily_limit")]
        public double? DailyLimit { get; set; }

        [Column("weekly_limit")]
        public double? WeeklyLimit { get; set; }

        [Column("monthly_limit")]
        public double? MonthlyLimit { get; set; }

        [Column("per_transaction_limit")]
        public double? PerTransactionLimit { get; set; }

        [Column("atm_daily_limit")]
        public double? AtmDailyLimit { get; set; }

        [Column("three_d_secure_enabled")]
        public bool ThreeDSecureEnabled { get; set; } = true;

        [Column("contactless_enabled")]
        public bool ContactlessEnabled { get; set; } = true;

        [Column("online_transactions_enabled")]
        public bool OnlineTransactionsEnabled { get; set; } = true;

        [Column("international_transactions_enabled")]
        public bool InternationalTransactionsEnabled { get; set; } = true;

        [Column("atm_withdrawals_enabled")]
        public bool AtmWithdrawalsEnabled { get; set; } = true;

        [Column("ledger_sync_enabled")]
        public bool LedgerSyncEnabled { get; set; } = true;

        [Column("balance_sync_enabled")]
        public bool BalanceSyncEnabled { get; set; } = true;

        [Column("issuer_registration_id")]
        public string IssuerRegistrationId { get; set; }

        [Column("issuer_registration_status")]
        public string IssuerRegistrationStatus { get; set; }

        [Column("issuer_registration_date")]
        public DateTime? IssuerRegistrationDate { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("last_modified")]
        public DateTime LastModified { get; set; } = DateTime.UtcNow;

        [Column("last_transaction_date")]
        public DateTime? LastTransactionDate { get; set; }

        [Column("audit_trail")]
        public string AuditTrail { get; set; }

        [Column("card_number")]
        public string CardNumber { get; set; }

        [Column("issuer")]
        public string Issuer { get; set; }

        [Column("card_status")]
        public string CardStatus { get; set; }
    }
}
