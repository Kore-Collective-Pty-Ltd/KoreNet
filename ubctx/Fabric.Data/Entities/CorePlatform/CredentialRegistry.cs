using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CorePlatform
{
    /// <summary>
    /// Registry of all production regulatory credentials issued for KoreNet entities.
    /// Stores Treasury licenses, SEC blockchain licenses, SWIFT BIC codes, AP Numbers,
    /// CIB codes, ISIN agency memberships, Euroclear/Clearstream memberships, clearing licenses,
    /// sovereignty registrations, card network BINs, and processor licenses.
    /// </summary>
    [Table("credential_registry")]
    public class CredentialRegistry
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>
        /// Entity identifier (KORENATION, KORE_COLLECTIVE, KORECHAIN, MORRISON_BANK, ROYAL_SIKHOMO_BANK, KOREONE)
        /// </summary>
        [Required]
        [MaxLength(128)]
        [Column("entity_id")]
        public string EntityId { get; set; } = string.Empty;

        /// <summary>
        /// Credential type: treasury_license, sec_blockchain_license, cib_code, isin_agency,
        /// euroclear_membership, clearstream_membership, clearing_license, sovereignty_registration,
        /// ap_number, swift_bic, card_bin, card_processor_license
        /// </summary>
        [Required]
        [MaxLength(64)]
        [Column("credential_type")]
        public string CredentialType { get; set; } = string.Empty;

        /// <summary>
        /// Full credential data as JSON (complete KYC profile or credential structure)
        /// </summary>
        [Required]
        [Column("credential_json", TypeName = "nvarchar(max)")]
        public string CredentialJson { get; set; } = string.Empty;

        /// <summary>
        /// Whether this credential is currently active
        /// </summary>
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        /// <summary>
        /// When the credential was loaded into the system
        /// </summary>
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        /// <summary>
        /// When the credential was last updated
        /// </summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>
        /// Optional expiry date for time-limited credentials
        /// </summary>
        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        /// <summary>
        /// Issuing authority name (e.g., "US Department of the Treasury", "SEC", "SWIFT", "Mastercard")
        /// </summary>
        [MaxLength(256)]
        [Column("issuing_authority")]
        public string? IssuingAuthority { get; set; }

        /// <summary>
        /// Regulatory framework reference (e.g., "31 CFR Part 357", "ISO 9362")
        /// </summary>
        [MaxLength(512)]
        [Column("regulatory_framework")]
        public string? RegulatoryFramework { get; set; }

        /// <summary>
        /// HMAC signature for credential authenticity verification
        /// </summary>
        [MaxLength(512)]
        [Column("credential_signature")]
        public string? CredentialSignature { get; set; }
    }
}
