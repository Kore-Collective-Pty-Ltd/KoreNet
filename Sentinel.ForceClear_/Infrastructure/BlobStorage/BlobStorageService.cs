using System;
using System.IO;
using System.Threading.Tasks;
using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;
using Microsoft.Extensions.Logging;

namespace Sentinel.ForceClear.Infrastructure.BlobStorage;

/// <summary>
/// Blob storage service interface
/// </summary>
public interface IBlobStorageService
{
    Task<string> UploadEvidenceAsync(string decisionId, string eventId, string evidenceType, byte[] payload, string contentType);
    Task<byte[]> DownloadEvidenceAsync(string blobUri);
    Task<bool> ExistsAsync(string blobUri);
}

/// <summary>
/// Azure Blob Storage service implementation
/// </summary>
public class AzureBlobStorageService : IBlobStorageService
{
    private readonly BlobServiceClient _blobServiceClient;
    private readonly ILogger<AzureBlobStorageService> _logger;
    private const string ContainerName = "sentinel-evidence";

    public AzureBlobStorageService(string connectionString, ILogger<AzureBlobStorageService> logger)
    {
        _blobServiceClient = new BlobServiceClient(connectionString);
        _logger = logger;
    }

    /// <summary>
    /// Upload evidence payload to blob storage
    /// </summary>
    public async Task<string> UploadEvidenceAsync(string decisionId, string eventId, string evidenceType, byte[] payload, string contentType)
    {
        _logger.LogInformation("Uploading evidence for decision {DecisionId}, type {EvidenceType}", decisionId, evidenceType);

        var containerClient = _blobServiceClient.GetBlobContainerClient(ContainerName);
        await containerClient.CreateIfNotExistsAsync(PublicAccessType.None);

        // Create blob path: {year}/{month}/{day}/{decisionId}/{eventId}_{evidenceType}_{timestamp}.json
        var now = DateTime.UtcNow;
        var blobName = $"{now:yyyy}/{now:MM}/{now:dd}/{decisionId}/{eventId}_{evidenceType}_{now:HHmmss}.json";

        var blobClient = containerClient.GetBlobClient(blobName);

        using var stream = new MemoryStream(payload);
        await blobClient.UploadAsync(stream, new BlobHttpHeaders
        {
            ContentType = contentType
        });

        var blobUri = blobClient.Uri.ToString();
        _logger.LogDebug("Evidence uploaded to {BlobUri}", blobUri);

        return blobUri;
    }

    /// <summary>
    /// Download evidence payload from blob storage
    /// </summary>
    public async Task<byte[]> DownloadEvidenceAsync(string blobUri)
    {
        _logger.LogInformation("Downloading evidence from {BlobUri}", blobUri);

        var blobClient = new BlobClient(new Uri(blobUri));
        var response = await blobClient.DownloadContentAsync();

        return response.Value.Content.ToArray();
    }

    /// <summary>
    /// Check if blob exists
    /// </summary>
    public async Task<bool> ExistsAsync(string blobUri)
    {
        var blobClient = new BlobClient(new Uri(blobUri));
        return await blobClient.ExistsAsync();
    }
}
