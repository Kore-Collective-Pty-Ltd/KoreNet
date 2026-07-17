using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data.Models
{
    [Table("credit_lines")]
    public class CreditLineEntity
    {
        [Key]
        [Column("id")]
        [MaxLength(50)]
        public string Id { get; set; } = string.Empty;

        [Column("account_id")]
        [MaxLength(100)]
        public string AccountId { get; set; } = string.Empty;

        [Column("account_type")]
        [MaxLength(50)]
        public string AccountType { get; set; } = string.Empty;

        [Column("limit_amount")]
        [Precision(28, 8)]
        public decimal LimitAmount { get; set; }

        [Column("currency")]
        [MaxLength(10)]
        public string Currency { get; set; } = "USD";

        [Column("used_amount")]
        [Precision(28, 8)]
        public decimal UsedAmount { get; set; } = 0m;

        [Column("available_amount")]
        [Precision(28, 8)]
        public decimal AvailableAmount { get; set; }

        [Column("interest_rate")]
        [Precision(10, 4)]
        public decimal InterestRate { get; set; } = 0m;

        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "APPROVED";

        [Column("approved_at")]
        public DateTime ApprovedAt { get; set; }

        [Column("expires_at")]
        public DateTime ExpiresAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column("operation_kore_id")]
        [MaxLength(100)]
        public string? OperationKoreId { get; set; }

        [Column("sovereign_certificate_id")]
        [MaxLength(100)]
        public string? SovereignCertificateId { get; set; }

        [Column("ull_broadcast_id")]
        [MaxLength(100)]
        public string? UllBroadcastId { get; set; }

        [Column("funding_source_vault_id")]
        [MaxLength(100)]
        public string? FundingSourceVaultId { get; set; }

        [Column("bank_name")]
        [MaxLength(200)]
        public string? BankName { get; set; }

        [Column("bank_swift_code")]
        [MaxLength(20)]
        public string? BankSwiftCode { get; set; }

        [Column("account_number")]
        [MaxLength(100)]
        public string? AccountNumber { get; set; }

        [Column("relationship_manager_name")]
        [MaxLength(200)]
        public string? RelationshipManagerName { get; set; }

        [Column("relationship_manager_email")]
        [MaxLength(200)]
        public string? RelationshipManagerEmail { get; set; }

        [Column("bank_officer_name")]
        [MaxLength(200)]
        public string? BankOfficerName { get; set; }

        [Column("bank_officer_email")]
        [MaxLength(200)]
        public string? BankOfficerEmail { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("is_spendable")]
        public bool IsSpendable { get; set; } = true;

        [Column("is_callable")]
        public bool IsCallable { get; set; } = true;

        [Column("is_monetisable")]
        public bool IsMonetisable { get; set; } = true;

        [Column("is_tradable")]
        public bool IsTradable { get; set; } = true;
    }
}
