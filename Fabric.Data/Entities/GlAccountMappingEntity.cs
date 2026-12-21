using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Registered general-ledger account mapping used by settlement posting.
    /// Rows are intentionally data, not secrets: they identify internal GL/clearing
    /// accounts and provide exact payment, bank+currency, currency-default, and
    /// suspense mappings without embedding account routing in code.
    /// </summary>
    [Table("gl_account_mappings")]
    public class GlAccountMappingEntity
    {
        public const string MappingTypePaymentExact = "PAYMENT_EXACT";
        public const string MappingTypeBankCurrency = "BANK_CURRENCY";
        public const string MappingTypeCurrencyDefault = "CURRENCY_DEFAULT";
        public const string MappingTypeSuspense = "SUSPENSE";

        [Key]
        [Column("id")]
        [MaxLength(100)]
        public string Id { get; set; } = string.Empty;

        /// <summary>Payment/settlement reference for a payment-specific exact mapping.</summary>
        [Column("payment_reference")]
        [MaxLength(100)]
        public string? PaymentReference { get; set; }

        /// <summary>Canonical bank code. Null or '*' means the mapping is not bank-specific.</summary>
        [Column("bank_code")]
        [MaxLength(100)]
        public string? BankCode { get; set; }

        /// <summary>ISO/asset currency code. '*' is only valid for the global suspense mapping.</summary>
        [Required]
        [Column("currency")]
        [MaxLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [Column("account_code")]
        [MaxLength(100)]
        public string AccountCode { get; set; } = string.Empty;

        [Required]
        [Column("account_name")]
        [MaxLength(200)]
        public string AccountName { get; set; } = string.Empty;

        /// <summary>PAYMENT_EXACT, BANK_CURRENCY, CURRENCY_DEFAULT, or SUSPENSE.</summary>
        [Required]
        [Column("mapping_type")]
        [MaxLength(30)]
        public string MappingType { get; set; } = string.Empty;

        [Column("priority")]
        public int Priority { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }
}
