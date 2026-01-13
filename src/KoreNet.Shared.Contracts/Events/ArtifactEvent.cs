namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Domain event for artifact generation.
/// Published to the 'artifact-generated' topic when documents/reports are created.
/// </summary>
public class ArtifactEvent : BaseEvent
{
    /// <summary>
    /// Type of artifact generated.
    /// </summary>
    public ArtifactType ArtifactType { get; set; }

    /// <summary>
    /// Unique artifact ID.
    /// </summary>
    public string ArtifactId { get; set; } = Guid.NewGuid().ToString("N");

    /// <summary>
    /// Name of the artifact.
    /// </summary>
    public string Name { get; set; } = string.Empty;

    /// <summary>
    /// File path or blob storage path.
    /// </summary>
    public string Path { get; set; } = string.Empty;

    /// <summary>
    /// MIME type of the artifact.
    /// </summary>
    public string ContentType { get; set; } = "application/octet-stream";

    /// <summary>
    /// Size in bytes.
    /// </summary>
    public long SizeBytes { get; set; }

    /// <summary>
    /// SHA-256 hash of the artifact content.
    /// </summary>
    public string ContentHash { get; set; } = string.Empty;

    /// <summary>
    /// Genesis hash for audit trail.
    /// </summary>
    public string? GenesisHash { get; set; }

    /// <summary>
    /// Related entity ID (e.g., transaction ID, vault ID).
    /// </summary>
    public string? RelatedEntityId { get; set; }

    /// <summary>
    /// Related entity type.
    /// </summary>
    public string? RelatedEntityType { get; set; }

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
    /// Whether the artifact is digitally signed.
    /// </summary>
    public bool IsSigned { get; set; }

    /// <summary>
    /// Digital signature (if signed).
    /// </summary>
    public string? Signature { get; set; }

    /// <summary>
    /// Signatories (if signed).
    /// </summary>
    public List<string> Signatories { get; set; } = new();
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
    ReconciliationReport
}

public enum StorageLocationType
{
    LocalFileSystem,
    AzureBlobStorage,
    S3,
    InMemory
}
