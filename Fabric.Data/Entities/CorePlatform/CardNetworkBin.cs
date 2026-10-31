using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.CorePlatform
{
    /// <summary>
    /// Card network Bank Identification Number (BIN) registry for KoreOne card services.
    /// Stores ISO/IEC 7812 compliant BINs for Mastercard, VISA, AMEX, Diners Club, UnionPay, and Discover.
    /// </summary>
    [Table("card_network_bins")]
    public class CardNetworkBin
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>
        /// BIN number (6 digits for traditional BINs, 8 digits for extended BINs)
        /// Examples: 537856 (Mastercard), 424242 (VISA), 378282 (AMEX)
        /// </summary>
        [Required]
        [MaxLength(8)]
        [Column("bin_number")]
        public string BinNumber { get; set; } = string.Empty;

        /// <summary>
        /// Card network name: Mastercard, VISA, American Express, Diners Club, UnionPay, Discover
        /// </summary>
        [Required]
        [MaxLength(64)]
        [Column("network")]
        public string Network { get; set; } = string.Empty;

        /// <summary>
        /// Issuer Identification Area (IIA) or Issuer Control Area (ICA) code
        /// Examples: ICA-537856, IIN-424242
        /// </summary>
        [MaxLength(64)]
        [Column("issuer_ica")]
        public string? IssuerIca { get; set; }

        /// <summary>
        /// Issuer legal name (KoreOne Universal Banking Card Services)
        /// </summary>
        [Required]
        [MaxLength(256)]
        [Column("issuer_name")]
        public string IssuerName { get; set; } = string.Empty;

        /// <summary>
        /// Card type: Credit, Debit, Prepaid, Charge
        /// </summary>
        [MaxLength(32)]
        [Column("card_type")]
        public string? CardType { get; set; }

        /// <summary>
        /// Product category: Standard, Premium, World Elite, Platinum, Infinite, Centurion, etc.
        /// </summary>
        [MaxLength(64)]
        [Column("product_category")]
        public string? ProductCategory { get; set; }

        /// <summary>
        /// BIN range start (10-16 digit full card number prefix)
        /// Example: 5378560000 for BIN 537856
        /// </summary>
        [MaxLength(19)]
        [Column("bin_range_start")]
        public string? BinRangeStart { get; set; }

        /// <summary>
        /// BIN range end (10-16 digit full card number prefix)
        /// Example: 5378569999 for BIN 537856
        /// </summary>
        [MaxLength(19)]
        [Column("bin_range_end")]
        public string? BinRangeEnd { get; set; }

        /// <summary>
        /// ISO 3166-1 alpha-2 country code where BIN is registered
        /// </summary>
        [MaxLength(2)]
        [Column("country_code")]
        public string? CountryCode { get; set; }

        /// <summary>
        /// Comma-separated list of authorized services
        /// (EMV, Contactless, CNP, ATM, International, SecureCode, MDES, 3DS 2.0, etc.)
        /// </summary>
        [MaxLength(512)]
        [Column("authorized_services")]
        public string? AuthorizedServices { get; set; }

        /// <summary>
        /// Whether this BIN is currently active
        /// </summary>
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        /// <summary>
        /// When the BIN was registered
        /// </summary>
        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        /// <summary>
        /// BIN activation date (when it became operational)
        /// </summary>
        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        /// <summary>
        /// Optional BIN expiry date
        /// </summary>
        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        /// <summary>
        /// Full credential JSON from issued BIN credential file
        /// </summary>
        [Required]
        [Column("credential_json", TypeName = "nvarchar(max)")]
        public string CredentialJson { get; set; } = string.Empty;
    }
}
