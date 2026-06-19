using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Immutable genesis anchor record that anchors the entire ledger system.
    /// This table is APPEND-ONLY - NO UPDATE or DELETE operations are permitted.
    /// Immutability is enforced at the database level via triggers.
    /// </summary>
    [Table("GenesisAnchors", Schema = "ledger")]
    public class GenesisAnchorEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("AnchorId")]
        [MaxLength(100)]
        public string AnchorId { get; set; } = string.Empty;

        [Required]
        [Column("AnchorType")]
        [MaxLength(50)]
        public string AnchorType { get; set; } = string.Empty;

        [Required]
        [Column("AnchorHash")]
        [MaxLength(128)]
        public string AnchorHash { get; set; } = string.Empty;

        [Column("PreviousAnchorHash")]
        [MaxLength(128)]
        public string? PreviousAnchorHash { get; set; }

        [Required]
        [Column("GenesisTimestamp")]
        public DateTime GenesisTimestamp { get; set; }

        [Required]
        [Column("GenesisBlock")]
        public long GenesisBlock { get; set; }

        [Required]
        [Column("GenesisSequence")]
        public long GenesisSequence { get; set; }

        [Required]
        [Column("SignatureAlgorithm")]
        [MaxLength(50)]
        public string SignatureAlgorithm { get; set; } = "SHA256";

        [Required]
        [Column("Signature")]
        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        [Required]
        [Column("SignerIdentity")]
        [MaxLength(255)]
        public string SignerIdentity { get; set; } = string.Empty;

        [Required]
        [Column("SignerPublicKeyHash")]
        [MaxLength(128)]
        public string SignerPublicKeyHash { get; set; } = string.Empty;

        [Required]
        [Column("PayloadType")]
        [MaxLength(100)]
        public string PayloadType { get; set; } = string.Empty;

        [Required]
        [Column("PayloadHash")]
        [MaxLength(128)]
        public string PayloadHash { get; set; } = string.Empty;

        [Column("PayloadJson")]
        public string? PayloadJson { get; set; }

        [Column("VaultId")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("KoreId")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("TransactionId")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("BlockchainNetwork")]
        [MaxLength(50)]
        public string? BlockchainNetwork { get; set; }

        [Column("BlockchainTxHash")]
        [MaxLength(128)]
        public string? BlockchainTxHash { get; set; }

        [Column("BlockchainBlockNumber")]
        public long? BlockchainBlockNumber { get; set; }

        [Column("BlockchainConfirmations")]
        public int? BlockchainConfirmations { get; set; }

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [Required]
        [Column("CreatedBy")]
        [MaxLength(100)]
        public string CreatedBy { get; set; } = string.Empty;
    }

    /// <summary>
    /// Valid anchor types for GenesisAnchors.
    /// </summary>
    public static class AnchorTypes
    {
        public const string Genesis = "GENESIS";
        public const string Checkpoint = "CHECKPOINT";
        public const string Milestone = "MILESTONE";
        public const string Settlement = "SETTLEMENT";
        public const string Compliance = "COMPLIANCE";
        public const string Audit = "AUDIT";

        public static readonly string[] All = new[]
        {
            Genesis, Checkpoint, Milestone, Settlement, Compliance, Audit
        };

        public static bool IsValid(string anchorType) => All.Contains(anchorType);
    }

    /// <summary>
    /// Valid signature algorithms for GenesisAnchors.
    /// </summary>
    public static class SignatureAlgorithms
    {
        public const string SHA256 = "SHA256";
        public const string SHA384 = "SHA384";
        public const string SHA512 = "SHA512";
        public const string ED25519 = "ED25519";
        public const string ECDSA = "ECDSA";

        public static readonly string[] All = new[]
        {
            SHA256, SHA384, SHA512, ED25519, ECDSA
        };

        public static bool IsValid(string algorithm) => All.Contains(algorithm);
    }
}
