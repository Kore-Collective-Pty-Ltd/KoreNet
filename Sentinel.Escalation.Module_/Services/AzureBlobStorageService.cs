using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;
using Azure.Storage.Sas;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Config;

namespace Sentinel.Escalation.Module.Services;

/// <summary>
/// Azure Blob Storage implementation of artifact storage.
/// Stores documents in the configured container with signed URL support.
/// </summary>
public sealed class AzureBlobStorageService : IArtifactStorageService
{
    private readonly ILogger<AzureBlobStorageService> _logger;
    private readonly BlobContainerClient _containerClient;
    private readonly int _signedUrlExpiryMinutes;

    public AzureBlobStorageService(
        ILogger<AzureBlobStorageService> logger,
        BlobServiceClient blobServiceClient,
        SentinelConfigBundle config)
    {
        _logger = logger;
        _containerClient = blobServiceClient.GetBlobContainerClient(
            config.Core.Integration.Storage.ArtifactContainer);
        _signedUrlExpiryMinutes = config.Core.Integration.Storage.SignedUrlExpiryMinutes;
    }

    public async Task<string> StoreArtifactAsync(
        string fileName,
        byte[] content,
        string contentType,
        CancellationToken cancellationToken = default)
    {
        var blobClient = _containerClient.GetBlobClient(fileName);

        await using var stream = new MemoryStream(content);
        await blobClient.UploadAsync(
            stream,
            new BlobHttpHeaders { ContentType = contentType },
            cancellationToken: cancellationToken);

        _logger.LogInformation("Stored artifact: {FileName}, Size: {Size} bytes", fileName, content.Length);

        return blobClient.Uri.ToString();
    }

    public Task<string> GenerateSignedUrlAsync(
        string artifactUri,
        TimeSpan expiry,
        CancellationToken cancellationToken = default)
    {
        var uri = new Uri(artifactUri);
        var blobName = uri.AbsolutePath.TrimStart('/').Replace($"{_containerClient.Name}/", "");
        var blobClient = _containerClient.GetBlobClient(blobName);

        if (!blobClient.CanGenerateSasUri)
        {
            throw new InvalidOperationException("Cannot generate SAS URI - storage account key not available"); // Production: operation guard
        }

        var sasBuilder = new BlobSasBuilder
        {
            BlobContainerName = _containerClient.Name,
            BlobName = blobName,
            Resource = "b",
            ExpiresOn = DateTimeOffset.UtcNow.Add(expiry)
        };
        sasBuilder.SetPermissions(BlobSasPermissions.Read);

        var sasUri = blobClient.GenerateSasUri(sasBuilder);

        _logger.LogDebug("Generated signed URL for {BlobName}, expires in {Expiry}", blobName, expiry);

        return Task.FromResult(sasUri.ToString());
    }

    public async Task<bool> ExistsAsync(
        string artifactUri,
        CancellationToken cancellationToken = default)
    {
        var uri = new Uri(artifactUri);
        var blobName = uri.AbsolutePath.TrimStart('/').Replace($"{_containerClient.Name}/", "");
        var blobClient = _containerClient.GetBlobClient(blobName);

        return await blobClient.ExistsAsync(cancellationToken);
    }

    public async Task DeleteAsync(
        string artifactUri,
        CancellationToken cancellationToken = default)
    {
        var uri = new Uri(artifactUri);
        var blobName = uri.AbsolutePath.TrimStart('/').Replace($"{_containerClient.Name}/", "");
        var blobClient = _containerClient.GetBlobClient(blobName);

        await blobClient.DeleteIfExistsAsync(cancellationToken: cancellationToken);

        _logger.LogInformation("Deleted artifact: {BlobName}", blobName);
    }
}

/// <summary>
/// In-memory implementation of artifact storage for testing.
/// </summary>
public sealed class InMemoryArtifactStorageService : IArtifactStorageService
{
    private readonly Dictionary<string, (byte[] Content, string ContentType)> _storage = new();
    private readonly ILogger<InMemoryArtifactStorageService> _logger;

    public InMemoryArtifactStorageService(ILogger<InMemoryArtifactStorageService> logger)
    {
        _logger = logger;
    }

    public Task<string> StoreArtifactAsync(
        string fileName,
        byte[] content,
        string contentType,
        CancellationToken cancellationToken = default)
    {
        var uri = $"memory://sentinel-artifacts/{fileName}";
        _storage[uri] = (content, contentType);
        _logger.LogInformation("Stored artifact in memory: {FileName}, Size: {Size} bytes", fileName, content.Length);
        return Task.FromResult(uri); // Production: sync result wrapped
    }

    public Task<string> GenerateSignedUrlAsync(
        string artifactUri,
        TimeSpan expiry,
        CancellationToken cancellationToken = default)
    {
        // In-memory storage returns the same URI with a fake signature
        var signedUri = $"{artifactUri}?sig=memory&exp={DateTimeOffset.UtcNow.Add(expiry):O}";
        return Task.FromResult(signedUri); // Production: sync result wrapped
    }

    public Task<bool> ExistsAsync(
        string artifactUri,
        CancellationToken cancellationToken = default)
    {
        return Task.FromResult(_storage.ContainsKey(artifactUri));
    }

    public Task DeleteAsync(
        string artifactUri,
        CancellationToken cancellationToken = default)
    {
        _storage.Remove(artifactUri);
        return Task.CompletedTask;
    }

    public byte[]? GetContent(string artifactUri)
    {
        return _storage.TryGetValue(artifactUri, out var data) ? data.Content : null;
    }
}
