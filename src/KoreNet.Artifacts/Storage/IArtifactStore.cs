namespace KoreNet.Artifacts.Storage;

/// <summary>
/// Interface for artifact storage operations.
/// Supports local file system and optional Azure Blob Storage sink.
/// </summary>
public interface IArtifactStore
{
    /// <summary>
    /// Stores an artifact and returns the storage path.
    /// </summary>
    Task<ArtifactStorageResult> StoreAsync(
        string artifactName,
        byte[] content,
        ArtifactMetadata metadata,
        CancellationToken ct = default);

    /// <summary>
    /// Retrieves an artifact by its path.
    /// </summary>
    Task<byte[]?> RetrieveAsync(string path, CancellationToken ct = default);

    /// <summary>
    /// Lists artifacts matching the given criteria.
    /// </summary>
    Task<IReadOnlyList<ArtifactInfo>> ListAsync(
        string? epochId = null,
        string? bankProfile = null,
        string? artifactType = null,
        CancellationToken ct = default);

    /// <summary>
    /// Checks if an artifact exists.
    /// </summary>
    Task<bool> ExistsAsync(string path, CancellationToken ct = default);

    /// <summary>
    /// Gets the storage location type.
    /// </summary>
    StorageLocationType StorageType { get; }
}

public class ArtifactStorageResult
{
    public bool Success { get; set; }
    public string Path { get; set; } = string.Empty;
    public string? BlobUri { get; set; }
    public string ContentHash { get; set; } = string.Empty;
    public long SizeBytes { get; set; }
    public DateTime StoredAt { get; set; }
    public string? ErrorMessage { get; set; }
}

public class ArtifactMetadata
{
    public string EpochId { get; set; } = string.Empty;
    public string? GenesisHash { get; set; }
    public string? BankProfile { get; set; }
    public string ArtifactType { get; set; } = string.Empty;
    public string ContentType { get; set; } = "application/octet-stream";
    public string? KoreId { get; set; }
    public string? VaultId { get; set; }
    public string? CorrelationId { get; set; }
    public Dictionary<string, string> CustomMetadata { get; set; } = new();
}

public class ArtifactInfo
{
    public string Name { get; set; } = string.Empty;
    public string Path { get; set; } = string.Empty;
    public string? BlobUri { get; set; }
    public long SizeBytes { get; set; }
    public string ContentHash { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public ArtifactMetadata Metadata { get; set; } = new();
}

public enum StorageLocationType
{
    LocalFileSystem,
    AzureBlobStorage,
    Hybrid
}
