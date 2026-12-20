using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("settlement_transactions")]
    public class SettlementTransactionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("payment_id")]
        [MaxLength(100)]
        public string PaymentId { get; set; } = string.Empty;

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = string.Empty;

        [Required]
        [Column("gl_posted")]
        public bool GlPosted { get; set; }

        [Required]
        [Column("amount", TypeName = "decimal(18,2)")]
        public decimal Amount { get; set; }

        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        [Column("customer_id")]
        [MaxLength(100)]
        public string? CustomerId { get; set; }

        [Column("customer_name")]
        [MaxLength(255)]
        public string? CustomerName { get; set; }

        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        [Column("bank_swift")]
        [MaxLength(11)]
        public string? BankSwift { get; set; }

        [Column("vault_id")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        [Column("settlement_reference")]
        [MaxLength(100)]
        public string? SettlementReference { get; set; }

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        [Column("account_number")]
        [MaxLength(50)]
        public string? AccountNumber { get; set; }

        [Column("branch_code")]
        [MaxLength(20)]
        public string? BranchCode { get; set; }

        [Column("gl_account")]
        [MaxLength(100)]
        public string? GlAccount { get; set; }

        [Column("description")]
        [MaxLength(500)]
        public string? Description { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("settled_at")]
        public DateTime? SettledAt { get; set; }

        [Column("posted_at")]
        public DateTime? PostedAt { get; set; }

        [Column("reconciled_at")]
        public DateTime? ReconciledAt { get; set; }

        [Column("last_error")]
        [MaxLength(1000)]
        public string? LastError { get; set; }

        [Column("retry_count")]
        public int RetryCount { get; set; }

        [Column("sender_bic")]
        [MaxLength(11)]
        public string? SenderBic { get; set; }

        [Column("beneficiary_bic")]
        [MaxLength(11)]
        public string? BeneficiaryBic { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
