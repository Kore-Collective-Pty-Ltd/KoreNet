using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("bond_records")]
    public class BondRecord
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("bond_id")]
        [MaxLength(100)]
        public string BondId { get; set; } = string.Empty;

        [Required]
        [Column("bond_type")]
        [MaxLength(100)]
        public string BondType { get; set; } = string.Empty;

        [Column("face_value")]
        public decimal FaceValue { get; set; }

        [Column("currency")]
        [MaxLength(10)]
        public string Currency { get; set; } = "ZAR";

        [Column("beneficiary")]
        [MaxLength(255)]
        public string Beneficiary { get; set; } = string.Empty;

        [Column("counterparty")]
        [MaxLength(255)]
        public string Counterparty { get; set; } = string.Empty;

        [Column("guarantor")]
        [MaxLength(255)]
        public string Guarantor { get; set; } = string.Empty;

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "ACTIVE";

        [Column("issue_date")]
        public DateTime IssueDate { get; set; }

        [Column("maturity_date")]
        public DateTime MaturityDate { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("vault_id")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        [Column("lloyds_policy_id")]
        [MaxLength(100)]
        public string? LloydsPolicyId { get; set; }

        [Column("lloyds_coverage_amount")]
        public decimal? LloydsCoverageAmount { get; set; }

        [Column("lloyds_max_value")]
        public decimal? LloydsMaxValue { get; set; }

        [Column("lloyds_claims_contact")]
        [MaxLength(255)]
        public string? LloydsClaimsContact { get; set; }

        [Column("lloyds_claims_email")]
        [MaxLength(255)]
        public string? LloydsClaimsEmail { get; set; }

        [Column("lloyds_claims_phone")]
        [MaxLength(50)]
        public string? LloydsClaimsPhone { get; set; }

        [Column("binance_trading_symbol")]
        [MaxLength(50)]
        public string? BinanceTradingSymbol { get; set; }

        [Column("binance_trading_pair")]
        [MaxLength(50)]
        public string? BinanceTradingPair { get; set; }

        [Column("binance_current_price")]
        public decimal? BinanceCurrentPrice { get; set; }

        [Column("binance_volume_24h")]
        public decimal? BinanceVolume24h { get; set; }

        [Column("certificate_hash")]
        [MaxLength(255)]
        public string? CertificateHash { get; set; }

        [Column("notarised_by")]
        [MaxLength(255)]
        public string? NotarisedBy { get; set; }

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
