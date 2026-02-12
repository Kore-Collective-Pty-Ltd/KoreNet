using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("card_transactions")]
    public class CardTransaction
    {
        [Key]
        [Column("id")]
        public string Id { get; set; } // Transaction ID (generated)

        [Required]
        [Column("card_id")]
        public string CardId { get; set; }

        [Column("vault_id")]
        public string VaultId { get; set; }

        [Required]
        [Column("transaction_type")]
        public string TransactionType { get; set; } // LOAD, PURCHASE, WITHDRAWAL, REFUND, TOPUP

        [Required]
        [Column("amount")]
        public double Amount { get; set; }

        [Required]
        [Column("currency")]
        public string Currency { get; set; }

        [Column("settlement_type")]
        public string SettlementType { get; set; } // T0, T1, T2

        [Column("settlement_id")]
        public string SettlementId { get; set; }

        [Column("settlement_status")]
        public string SettlementStatus { get; set; } // PENDING, SETTLED, FAILED

        [Column("blockchain_anchor_hash")]
        public string BlockchainAnchorHash { get; set; }

        [Column("reference")]
        public string Reference { get; set; }

        [Column("merchant_name")]
        public string MerchantName { get; set; }

        [Column("merchant_category")]
        public string MerchantCategory { get; set; }

        [Column("transaction_status")]
        public string TransactionStatus { get; set; } // PENDING, APPROVED, DECLINED, REVERSED

        [Column("aml_check_passed")]
        public bool? AmlCheckPassed { get; set; }

        [Column("sanctions_check_passed")]
        public bool? SanctionsCheckPassed { get; set; }

        [Column("kyc_verification_passed")]
        public bool? KycVerificationPassed { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("settled_at")]
        public DateTime? SettledAt { get; set; }

        [Column("audit_trail")]
        public string AuditTrail { get; set; }
    }
}
