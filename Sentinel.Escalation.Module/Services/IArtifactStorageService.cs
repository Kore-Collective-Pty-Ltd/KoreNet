namespace Sentinel.Escalation.Module.Services;

/// <summary>
/// Interface for artifact storage operations.
/// Supports storing PDFs, manifests, and other documents with signed URL generation.
/// </summary>
public interface IArtifactStorageService
{
    /// <summary>
    /// Store an artifact and return its URI.
    /// </summary>
    Task<string> StoreArtifactAsync(
        string fileName,
        byte[] content,
        string contentType,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Generate a time-limited signed URL for an artifact.
    /// </summary>
    Task<string> GenerateSignedUrlAsync(
        string artifactUri,
        TimeSpan expiry,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Check if an artifact exists.
    /// </summary>
    Task<bool> ExistsAsync(
        string artifactUri,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Delete an artifact.
    /// </summary>
    Task DeleteAsync(
        string artifactUri,
        CancellationToken cancellationToken = default);
}
