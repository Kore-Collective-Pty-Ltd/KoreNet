using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Store metadata references to evidence bundles (actual files stored externally).
    /// </summary>
    [Table("EvidenceBundles", Schema = "ledger")]
    public class EvidenceBundleEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("BundleId")]
        [MaxLength(100)]
        public string BundleId { get; set; } = string.Empty;

        [Required]
        [Column("BundleType")]
        [MaxLength(50)]
        public string BundleType { get; set; } = string.Empty;

        [Required]
        [Column("BundleStatus")]
        [MaxLength(20)]
        public string BundleStatus { get; set; } = "PENDING";

        [Required]
        [Column("BundleName")]
        [MaxLength(255)]
        public string BundleName { get; set; } = string.Empty;

        [Column("BundleDescription")]
        [MaxLength(1000)]
        public string? BundleDescription { get; set; }

        [Required]
        [Column("StorageLocation")]
        [MaxLength(500)]
        public string StorageLocation { get; set; } = string.Empty;

        [Required]
        [Column("StorageType")]
        [MaxLength(50)]
        public string StorageType { get; set; } = string.Empty;

        [Column("StorageContainer")]
        [MaxLength(255)]
        public string? StorageContainer { get; set; }

        [Column("StoragePath")]
        [MaxLength(500)]
        public string? StoragePath { get; set; }

        [Required]
        [Column("ContentHash")]
        [MaxLength(128)]
        public string ContentHash { get; set; } = string.Empty;

        [Required]
        [Column("ContentSize")]
        public long ContentSize { get; set; }

        [Required]
        [Column("ContentType")]
        [MaxLength(100)]
        public string ContentType { get; set; } = string.Empty;

        [Required]
        [Column("FileCount")]
        public int FileCount { get; set; } = 1;

        [Required]
        [Column("IsEncrypted")]
        public bool IsEncrypted { get; set; } = true;

        [Column("EncryptionKeyId")]
        [MaxLength(100)]
        public string? EncryptionKeyId { get; set; }

        [Column("EncryptionAlgorithm")]
        [MaxLength(50)]
        public string? EncryptionAlgorithm { get; set; }

        [Column("KoreId")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("TransactionId")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("VaultId")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("Uetr")]
        public Guid? Uetr { get; set; }

        [Required]
        [Column("RetentionPeriodDays")]
        public int RetentionPeriodDays { get; set; } = 2555; // 7 years default

        [Column("RetentionExpiryDate")]
        public DateOnly? RetentionExpiryDate { get; set; }

        [Required]
        [Column("ComplianceStatus")]
        [MaxLength(20)]
        public string ComplianceStatus { get; set; } = "ACTIVE";

        [Column("GenesisAnchorId")]
        public Guid? GenesisAnchorId { get; set; }

        [ForeignKey("GenesisAnchorId")]
        public virtual GenesisAnchorEntity? GenesisAnchor { get; set; }

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [Required]
        [Column("CreatedBy")]
        [MaxLength(100)]
        public string CreatedBy { get; set; } = string.Empty;

        [Column("UpdatedAt")]
        public DateTime? UpdatedAt { get; set; }

        [Column("UpdatedBy")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("VerifiedAt")]
        public DateTime? VerifiedAt { get; set; }

        [Column("VerifiedBy")]
        [MaxLength(100)]
        public string? VerifiedBy { get; set; }

        [Timestamp]
        [Column("RowVersion")]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Valid bundle types for EvidenceBundles.
    /// </summary>
    public static class BundleTypes
    {
        public const string KipPack = "KIP_PACK";
        public const string Mt103 = "MT103";
        public const string Pacs008 = "PACS008";
        public const string Settlement = "SETTLEMENT";
        public const string Compliance = "COMPLIANCE";
        public const string Audit = "AUDIT";
        public const string Proof = "PROOF";
        public const string Certificate = "CERTIFICATE";

        public static readonly string[] All = new[]
        {
            KipPack, Mt103, Pacs008, Settlement, Compliance, Audit, Proof, Certificate
        };

        public static bool IsValid(string bundleType) => All.Contains(bundleType);
    }

    /// <summary>
    /// Valid bundle statuses for EvidenceBundles.
    /// </summary>
    public static class BundleStatuses
    {
        public const string Pending = "PENDING";
        public const string Verified = "VERIFIED";
        public const string Archived = "ARCHIVED";
        public const string Expired = "EXPIRED";
        public const string Deleted = "DELETED";

        public static readonly string[] All = new[]
        {
            Pending, Verified, Archived, Expired, Deleted
        };

        public static bool IsValid(string status) => All.Contains(status);
    }

    /// <summary>
    /// Valid storage types for EvidenceBundles.
    /// </summary>
    public static class StorageTypes
    {
        public const string AzureBlob = "AZURE_BLOB";
        public const string S3 = "S3";
        public const string Ipfs = "IPFS";
        public const string Local = "LOCAL";
        public const string EncryptedVault = "ENCRYPTED_VAULT";

        public static readonly string[] All = new[]
        {
            AzureBlob, S3, Ipfs, Local, EncryptedVault
        };

        public static bool IsValid(string storageType) => All.Contains(storageType);
    }

    /// <summary>
    /// Valid compliance statuses for EvidenceBundles.
    /// </summary>
    public static class EvidenceComplianceStatuses
    {
        public const string Active = "ACTIVE";
        public const string Archived = "ARCHIVED";
        public const string Expired = "EXPIRED";
        public const string LegalHold = "LEGAL_HOLD";
        public const string Deleted = "DELETED";

        public static readonly string[] All = new[]
        {
            Active, Archived, Expired, LegalHold, Deleted
        };

        public static bool IsValid(string status) => All.Contains(status);
    }
}
