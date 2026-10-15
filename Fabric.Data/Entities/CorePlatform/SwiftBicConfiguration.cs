using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CorePlatform
{
    /// <summary>
    /// SWIFT BIC (Bank Identifier Code) configuration for KoreNet entities.
    /// Stores ISO 9362 compliant BIC codes for international payment messaging.
    /// </summary>
    [Table("swift_bic_configurations")]
    public class SwiftBicConfiguration
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>
        /// Full SWIFT BIC code (11 characters: 4 institution + 2 country + 2 location + 3 branch)
        /// Examples: KOREZAMIXXX, KOREZACAXXX, MORRZAPRXXX
        /// </summary>
        [Required]
        [MaxLength(11)]
        [Column("swift_bic")]
        public string SwiftBic { get; set; } = string.Empty;

        /// <summary>
        /// ISO 3166-1 alpha-2 country code (e.g., ZA, GB, KE)
        /// </summary>
        [Required]
        [MaxLength(2)]
        [Column("country_code")]
        public string CountryCode { get; set; } = string.Empty;

        /// <summary>
        /// 4-character institution code (e.g., KORE, MORR, ROYA)
        /// </summary>
        [Required]
        [MaxLength(4)]
        [Column("institution_code")]
        public string InstitutionCode { get; set; } = string.Empty;

        /// <summary>
        /// 2-character location code (e.g., ZA, MI, JO)
        /// </summary>
        [Required]
        [MaxLength(2)]
        [Column("location_code")]
        public string LocationCode { get; set; } = string.Empty;

        /// <summary>
        /// 3-character branch code (usually XXX for head office)
        /// </summary>
        [Required]
        [MaxLength(3)]
        [Column("branch_code")]
        public string BranchCode { get; set; } = "XXX";

        /// <summary>
        /// Institution full legal name
        /// </summary>
        [Required]
        [MaxLength(256)]
        [Column("institution_name")]
        public string InstitutionName { get; set; } = string.Empty;

        /// <summary>
        /// City where institution is located
        /// </summary>
        [MaxLength(128)]
        [Column("city")]
        public string? City { get; set; }

        /// <summary>
        /// Physical address line 1
        /// </summary>
        [MaxLength(256)]
        [Column("address_line1")]
        public string? AddressLine1 { get; set; }

        /// <summary>
        /// Physical address line 2
        /// </summary>
        [MaxLength(256)]
        [Column("address_line2")]
        public string? AddressLine2 { get; set; }

        /// <summary>
        /// Postal code
        /// </summary>
        [MaxLength(32)]
        [Column("postal_code")]
        public string? PostalCode { get; set; }

        /// <summary>
        /// Whether this BIC is currently active
        /// </summary>
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        /// <summary>
        /// When the BIC was registered
        /// </summary>
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        /// <summary>
        /// Full credential JSON from issued credential file
        /// </summary>
        [Column("credential_json", TypeName = "nvarchar(max)")]
        public string? CredentialJson { get; set; }
    }
}
