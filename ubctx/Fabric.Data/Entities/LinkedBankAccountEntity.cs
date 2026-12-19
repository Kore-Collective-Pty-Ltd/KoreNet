using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("linked_bank_accounts")]
    public class LinkedBankAccountEntity
    {
        [Key]
        [Column("id")]
        [MaxLength(100)]
        public string Id { get; set; } = string.Empty;

        [Required]
        [Column("vault_id")]
        [MaxLength(100)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("role")]
        [MaxLength(50)]
        public string Role { get; set; } = string.Empty;

        [Column("account_name")]
        [MaxLength(255)]
        public string AccountName { get; set; } = string.Empty;

        [Column("bank_name")]
        [MaxLength(255)]
        public string BankName { get; set; } = string.Empty;

        [Column("swift_code")]
        [MaxLength(11)]
        public string SwiftCode { get; set; } = string.Empty;

        [Column("account_number")]
        [MaxLength(50)]
        public string AccountNumber { get; set; } = string.Empty;

        [Column("currency")]
        [MaxLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Column("jurisdiction")]
        [MaxLength(100)]
        public string Jurisdiction { get; set; } = string.Empty;

        [Column("available_balance")]
        public decimal AvailableBalance { get; set; }

        [Column("pending_balance")]
        public decimal PendingBalance { get; set; }

        [Column("is_reconciled")]
        public bool IsReconciled { get; set; }

        [Column("linked_at")]
        public DateTime LinkedAt { get; set; }

        [Column("linked_by")]
        [MaxLength(255)]
        public string LinkedBy { get; set; } = string.Empty;
    }
}
