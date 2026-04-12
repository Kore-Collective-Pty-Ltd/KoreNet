using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("CardTransactions")]
    public class CardTransaction
    {
        [Key]
        [Column("Id")]
        public string Id { get; set; }

        [Required]
        [Column("CardId")]
        public string CardId { get; set; }

        [Column("VaultId")]
        public string VaultId { get; set; }

        [Required]
        [Column("TransactionType")]
        public string TransactionType { get; set; }

        [Required]
        [Column("Amount")]
        public double Amount { get; set; }

        [Required]
        [Column("Currency")]
        public string Currency { get; set; }

        [Column("SettlementType")]
        public string SettlementType { get; set; }

        [Column("SettlementId")]
        public string SettlementId { get; set; }

        [Column("SettlementStatus")]
        public string SettlementStatus { get; set; }

        [Column("BlockchainAnchorHash")]
        public string BlockchainAnchorHash { get; set; }

        [Column("Reference")]
        public string Reference { get; set; }

        [Column("TransactionStatus")]
        public string TransactionStatus { get; set; }

        [Column("AmlCheckPassed")]
        public bool? AmlCheckPassed { get; set; }

        [Column("SanctionsCheckPassed")]
        public bool? SanctionsCheckPassed { get; set; }

        [Column("KycVerificationPassed")]
        public bool? KycVerificationPassed { get; set; }

        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("SettledAt")]
        public DateTime? SettledAt { get; set; }

        [Column("AuditTrail")]
        public string AuditTrail { get; set; }

        // MerchantName and MerchantCategory exist in the snake_case table
        // but not in the PascalCase CardTransactions table
        [NotMapped]
        public string MerchantName { get; set; }

        [NotMapped]
        public string MerchantCategory { get; set; }
    }
}
