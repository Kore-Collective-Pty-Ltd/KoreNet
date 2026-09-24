using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for tracking beneficiaries in the KoreLedger system.
    /// Used for linking transactions to beneficiary information for compliance and reporting.
    /// </summary>
    [Table("beneficiaries")]
    public class BeneficiaryEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("beneficiary_id")]
        [MaxLength(100)]
        public string BeneficiaryId { get; set; } = string.Empty;

        [Required]
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string BeneficiaryName { get; set; } = string.Empty;

        [Column("beneficiary_type")]
        [MaxLength(50)]
        public string? BeneficiaryType { get; set; }

        [Column("account_number")]
        [MaxLength(50)]
        public string? AccountNumber { get; set; }

        [Column("account_name")]
        [MaxLength(255)]
        public string? AccountName { get; set; }

        [Column("iban")]
        [MaxLength(34)]
        public string? Iban { get; set; }

        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        [Column("bank_code")]
        [MaxLength(20)]
        public string? BankCode { get; set; }

        [Column("swift_code")]
        [MaxLength(11)]
        public string? SwiftCode { get; set; }

        [Column("routing_number")]
        [MaxLength(20)]
        public string? RoutingNumber { get; set; }

        [Column("branch_code")]
        [MaxLength(20)]
        public string? BranchCode { get; set; }

        [Column("country_code")]
        [MaxLength(2)]
        public string? CountryCode { get; set; }

        [Column("address")]
        [MaxLength(500)]
        public string? Address { get; set; }

        [Column("city")]
        [MaxLength(100)]
        public string? City { get; set; }

        [Column("postal_code")]
        [MaxLength(20)]
        public string? PostalCode { get; set; }

        [Column("kore_id")]
        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Column("vault_id")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        [Column("kyc_status")]
        [MaxLength(50)]
        public string? KycStatus { get; set; }

        [Column("aml_status")]
        [MaxLength(50)]
        public string? AmlStatus { get; set; }

        [Column("sanctions_status")]
        [MaxLength(50)]
        public string? SanctionsStatus { get; set; }

        [Column("is_verified")]
        public bool IsVerified { get; set; }

        [Column("verified_at")]
        public DateTime? VerifiedAt { get; set; }

        [Column("verified_by")]
        [MaxLength(100)]
        public string? VerifiedBy { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
