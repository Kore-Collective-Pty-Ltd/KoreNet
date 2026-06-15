using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity representing a forced credit operation on a vault.
    /// Tracks the end-to-end lifecycle of forced credits from vault to beneficiary.
    /// </summary>
    [Table("vault_forced_credits")]
    public class VaultForcedCreditEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("vault_id")]
        [MaxLength(100)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        [MaxLength(100)]
        public string CorrelationId { get; set; } = string.Empty;

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        [Required]
        [Column("amount", TypeName = "decimal(18,2)")]
        public decimal Amount { get; set; }

        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        // Beneficiary Information
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        [Column("beneficiary_account_number")]
        [MaxLength(50)]
        public string? BeneficiaryAccountNumber { get; set; }

        [Column("beneficiary_iban")]
        [MaxLength(34)]
        public string? BeneficiaryIban { get; set; }

        [Column("target_bank_name")]
        [MaxLength(255)]
        public string? TargetBankName { get; set; }

        [Column("target_bank_swift")]
        [MaxLength(11)]
        public string? TargetBankSwift { get; set; }

        [Column("target_bank_branch")]
        [MaxLength(100)]
        public string? TargetBankBranch { get; set; }

        // Settlement Information
        [Column("settlement_reference")]
        [MaxLength(100)]
        public string? SettlementReference { get; set; }

        [Column("usi_id")]
        [MaxLength(100)]
        public string? UsiId { get; set; }

        // Status tracking
        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "PENDING";

        [Column("classification")]
        [MaxLength(50)]
        public string? Classification { get; set; }

        // LICK Signatures
        [Column("sovereign_lick_signature")]
        [MaxLength(256)]
        public string? SovereignLickSignature { get; set; }

        [Column("standard_lick_signature")]
        [MaxLength(256)]
        public string? StandardLickSignature { get; set; }

        [Column("universal_lick_signature")]
        [MaxLength(256)]
        public string? UniversalLickSignature { get; set; }

        // Bank-side tracking
        [Column("bank_common_account_status")]
        [MaxLength(50)]
        public string? BankCommonAccountStatus { get; set; }

        [Column("bank_suspense_status")]
        [MaxLength(50)]
        public string? BankSuspenseStatus { get; set; }

        [Column("customer_ledger_status")]
        [MaxLength(50)]
        public string? CustomerLedgerStatus { get; set; }

        [Column("visibility_status")]
        [MaxLength(50)]
        public string? VisibilityStatus { get; set; }

        [Column("is_spendable")]
        public bool IsSpendable { get; set; }

        // Error tracking
        [Column("last_error")]
        [MaxLength(1000)]
        public string? LastError { get; set; }

        [Column("retry_count")]
        public int RetryCount { get; set; }

        // Metadata
        [Column("metadata")]
        public string? Metadata { get; set; }

        [Column("initiator_kore_id")]
        [MaxLength(100)]
        public string? InitiatorKoreId { get; set; }

        [Column("priority")]
        [MaxLength(20)]
        public string? Priority { get; set; }

        // Timestamps
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("settled_at")]
        public DateTime? SettledAt { get; set; }

        [Column("posted_at")]
        public DateTime? PostedAt { get; set; }

        [Column("visible_at")]
        public DateTime? VisibleAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
