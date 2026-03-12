using System.Security.Cryptography;

namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Event emitted when artifacts are generated (PDFs, CSVs, evidence bundles, etc.).
/// Published to: artifact-generated topic
/// </summary>
public class ArtifactEvent : BaseEvent
{
    public new string EventType => "ArtifactEvent";
    
    /// <summary>
    /// Type of artifact operation.
    /// </summary>
    public ArtifactOperationType OperationType { get; set; }

    public string ArtifactId { get; set; } = $"ART-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..36];

    /// <summary>
    /// Type of artifact generated.
    /// </summary>
    public ArtifactType ArtifactType { get; set; }

    /// <summary>
    /// File name of the artifact.
    /// </summary>
    public string FileName { get; set; } = string.Empty;

    /// <summary>
    /// File path where the artifact is stored.
    /// </summary>
    public string FilePath { get; set; } = string.Empty;

    /// <summary>
    /// MIME type of the artifact.
    /// </summary>
    public string ContentType { get; set; } = "application/octet-stream";

    /// <summary>
    /// Size in bytes.
    /// </summary>
    public string MimeType { get; set; } = "application/octet-stream";

    /// <summary>
    /// Size of the artifact in bytes.
    /// </summary>
    public long SizeBytes { get; set; }

    /// <summary>
    /// SHA-256 hash of the artifact content.
    /// </summary>
    public string ContentHash { get; set; } = string.Empty;

    /// <summary>
    /// Epoch ID associated with the artifact.
    /// </summary>
    public new string? EpochId { get; set; }

    /// <summary>
    /// Genesis hash for audit trail anchoring.
    /// </summary>
    public new string? GenesisHash { get; set; }

    /// <summary>
    /// KoreID of the owner/requester.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Vault ID (if applicable).
    /// </summary>
    public string? VaultId { get; set; }

    /// <summary>
    /// Storage location type.
    /// </summary>
    public StorageLocationType StorageLocation { get; set; }

    /// <summary>
    /// Blob storage container (if applicable).
    /// </summary>
    public string? BlobContainer { get; set; }

    /// <summary>
    /// Expiry date for the artifact (if applicable).
    /// </summary>
    public DateTimeOffset? ExpiresAt { get; set; }

    /// <summary>
    /// Digital signature (if signed).
    /// </summary>
    public string? Signature { get; set; }

    /// <summary>
    /// Whether the artifact is digitally signed.
    /// </summary>
    public bool IsSigned { get; set; }

    /// <summary>
    /// Related entity ID (transaction, vault, etc.).
    /// </summary>
    public string? RelatedEntityId { get; set; }

    /// <summary>
    /// Related entity type.
    /// </summary>
    public string? RelatedEntityType { get; set; }

    /// <summary>
    /// Blob storage URL if uploaded to cloud storage.
    /// </summary>
    public string? BlobStorageUrl { get; set; }

    /// <summary>
    /// Artifact metadata.
    /// </summary>
    public new Dictionary<string, string> Metadata { get; set; } = new();

    public List<string> Signatories { get; set; } = new();
    
    /// <summary>
    /// Retention policy for the artifact.
    /// </summary>
    public string? RetentionPolicy { get; set; }

    /// <summary>
    /// Expiration date if applicable.
    /// </summary>
    public DateTime? ExpiresAtUtc { get; set; }
}

public enum ArtifactOperationType
{
    Generated,
    Uploaded,
    Downloaded,
    Archived,
    Deleted,
    Verified
}

public enum ArtifactType
{
    GenesisAnchorJson,
    GenesisAnchorPdf,
    OpsPack,
    KipReportPack,
    Mt103Confirmation,
    Pacs008Message,
    PaymentSlip,
    DepositSlip,
    ComplianceCertificate,
    VaultCertificate,
    EvidenceBundle,
    TraceReport,
    ReleaseNote,
    AuditLog,
    ReconciliationReport,
    RecognitionPackPdf,
    RecognitionPackCsv,
    RecognitionPackMd,
    ForensicEvidenceBundle,
    PaymentConfirmation,
    MT103Document,
    AuditReport,
    LedgerExport,
    KIPReportPack}

public enum StorageLocationType
{
    LocalFileSystem,
    AzureBlobStorage,
    S3,
    InMemory
}
