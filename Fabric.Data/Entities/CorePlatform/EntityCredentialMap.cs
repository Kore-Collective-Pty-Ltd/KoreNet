using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CorePlatform
{
    /// <summary>
    /// Maps KoreNet entities to their assigned credentials for quick operational lookups.
    /// Provides entity-to-credential relationships for SWIFT, clearing, treasury, and card operations.
    /// </summary>
    [Table("entity_credential_maps")]
    public class EntityCredentialMap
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
        /// Entity full legal name
        /// </summary>
        [Required]
        [MaxLength(256)]
        [Column("entity_name")]
        public string EntityName { get; set; } = string.Empty;

        /// <summary>
        /// Assigned SWIFT BIC code (if applicable)
        /// </summary>
        [MaxLength(11)]
        [Column("swift_bic")]
        public string? SwiftBic { get; set; }

        /// <summary>
        /// Assigned AP (Autonomous System) Number (if applicable)
        /// </summary>
        [MaxLength(16)]
        [Column("ap_number")]
        public string? ApNumber { get; set; }

        /// <summary>
        /// Whether entity has an active Treasury Operations License
        /// </summary>
        [Column("has_treasury_license")]
        public bool HasTreasuryLicense { get; set; }

        /// <summary>
        /// Whether entity has an active SEC Blockchain License
        /// </summary>
        [Column("has_blockchain_license")]
        public bool HasBlockchainLicense { get; set; }

        /// <summary>
        /// Whether entity has an active Clearing House License
        /// </summary>
        [Column("has_clearing_license")]
        public bool HasClearingLicense { get; set; }

        /// <summary>
        /// Whether entity has a Global Sovereignty Registration
        /// </summary>
        [Column("has_sovereignty_registration")]
        public bool HasSovereigntyRegistration { get; set; }

        /// <summary>
        /// Whether entity has CIB (Corporate Investment Banking) Code
        /// </summary>
        [Column("has_cib_code")]
        public bool HasCibCode { get; set; }

        /// <summary>
        /// Whether entity is an ISIN (International Securities Identification Number) Agency
        /// </summary>
        [Column("has_isin_agency")]
        public bool HasIsinAgency { get; set; }

        /// <summary>
        /// Whether entity is a Euroclear member
        /// </summary>
        [Column("has_euroclear_membership")]
        public bool HasEuroclearMembership { get; set; }

        /// <summary>
        /// Whether entity is a Clearstream member
        /// </summary>
        [Column("has_clearstream_membership")]
        public bool HasClearstreamMembership { get; set; }

        /// <summary>
        /// Whether entity has a card processor license
        /// </summary>
        [Column("has_card_processor")]
        public bool HasCardProcessor { get; set; }

        /// <summary>
        /// Number of card network BINs assigned to entity (0-6 for KoreOne)
        /// </summary>
        [Column("card_bin_count")]
        public int CardBinCount { get; set; }

        /// <summary>
        /// When the mapping was created
        /// </summary>
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        /// <summary>
        /// When the mapping was last updated
        /// </summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }
    }
}
