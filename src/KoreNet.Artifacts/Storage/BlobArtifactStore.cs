using System.Security.Cryptography;
using System.Text.Json;
using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Artifacts.Storage;

/// <summary>
/// Azure Blob Storage artifact store.
/// Optional sink for artifact replication to cloud storage.
/// </summary>
public class BlobArtifactStore : IArtifactStore
{
    private readonly ILogger<BlobArtifactStore>? _logger;
    private readonly BlobContainerClient? _containerClient;
    private readonly string _containerName;

    public StorageLocationType StorageType => StorageLocationType.AzureBlobStorage;

    public BlobArtifactStore(
        string? connectionString = null,
        string? containerName = null,
        ILogger<BlobArtifactStore>? logger = null)
    {
        _logger = logger;
        _containerName = containerName ?? "korenet-artifacts";

        var connStr = connectionString
            ?? Environment.GetEnvironmentVariable("BLOB_STORAGE_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("AZURE_STORAGE_CONNECTION_STRING");

        if (!string.IsNullOrEmpty(connStr))
        {
            try
            {
                var blobServiceClient = new BlobServiceClient(connStr);
                _containerClient = blobServiceClient.GetBlobContainerClient(_containerName);
                _containerClient.CreateIfNotExists();
                _logger?.LogInformation("BlobArtifactStore: Connected to container {Container}", _containerName);
            }
            catch (Exception ex)
            {
                _logger?.LogWarning(ex, "BlobArtifactStore: Failed to connect to blob storage");
                _containerClient = null;
            }
        }
        else
        {
            _logger?.LogWarning("BlobArtifactStore: No connection string configured, running in offline mode");
        }
    }

    public async Task<ArtifactStorageResult> StoreAsync(
        string artifactName,
        byte[] content,
        ArtifactMetadata metadata,
        CancellationToken ct = default)
    {
        if (_containerClient == null)
        {
            return new ArtifactStorageResult
            {
                Success = false,
                ErrorMessage = "Blob storage not configured"
            };
        }

        try
        {
            var contentHash = ComputeHash(content);
            var blobPath = BuildBlobPath(artifactName, metadata);
            var blobClient = _containerClient.GetBlobClient(blobPath);

            var blobMetadata = new Dictionary<string, string>
            {
                ["EpochId"] = metadata.EpochId,
                ["ArtifactType"] = metadata.ArtifactType,
                ["ContentHash"] = contentHash,
                ["StoredAt"] = DateTime.UtcNow.ToString("O")
            };

            if (!string.IsNullOrEmpty(metadata.GenesisHash))
                blobMetadata["GenesisHash"] = metadata.GenesisHash;
            if (!string.IsNullOrEmpty(metadata.BankProfile))
                blobMetadata["BankProfile"] = metadata.BankProfile;
            if (!string.IsNullOrEmpty(metadata.KoreId))
                blobMetadata["KoreId"] = metadata.KoreId;
            if (!string.IsNullOrEmpty(metadata.VaultId))
                blobMetadata["VaultId"] = metadata.VaultId;
            if (!string.IsNullOrEmpty(metadata.CorrelationId))
                blobMetadata["CorrelationId"] = metadata.CorrelationId;

            using var stream = new MemoryStream(content);
            await blobClient.UploadAsync(stream, new BlobUploadOptions
            {
                HttpHeaders = new BlobHttpHeaders
                {
                    ContentType = metadata.ContentType
                },
                Metadata = blobMetadata
            }, ct);

            _logger?.LogDebug("Stored artifact {Name} to blob {Path}", artifactName, blobPath);

            return new ArtifactStorageResult
            {
                Success = true,
                Path = blobPath,
                BlobUri = blobClient.Uri.ToString(),
                ContentHash = contentHash,
                SizeBytes = content.Length,
                StoredAt = DateTime.UtcNow
            };
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to store artifact {Name} to blob storage", artifactName);
            return new ArtifactStorageResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<byte[]?> RetrieveAsync(string path, CancellationToken ct = default)
    {
        if (_containerClient == null)
            return null;

        try
        {
            var blobClient = _containerClient.GetBlobClient(path);
            
            if (!await blobClient.ExistsAsync(ct))
                return null;

            var response = await blobClient.DownloadContentAsync(ct);
            return response.Value.Content.ToArray();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to retrieve artifact from blob storage: {Path}", path);
            return null;
        }
    }

    public async Task<IReadOnlyList<ArtifactInfo>> ListAsync(
        string? epochId = null,
        string? bankProfile = null,
        string? artifactType = null,
        CancellationToken ct = default)
    {
        var results = new List<ArtifactInfo>();

        if (_containerClient == null)
            return results;

        try
        {
            var prefix = string.IsNullOrEmpty(epochId) ? null : epochId + "/";

            await foreach (var blobItem in _containerClient.GetBlobsAsync(
                BlobTraits.Metadata, 
                BlobStates.None, 
                prefix, 
                ct))
            {
                if (!string.IsNullOrEmpty(bankProfile) &&
                    blobItem.Metadata.TryGetValue("BankProfile", out var bp) &&
                    bp != bankProfile)
                    continue;

                if (!string.IsNullOrEmpty(artifactType) &&
                    blobItem.Metadata.TryGetValue("ArtifactType", out var at) &&
                    at != artifactType)
                    continue;

                results.Add(new ArtifactInfo
                {
                    Name = Path.GetFileName(blobItem.Name),
                    Path = blobItem.Name,
                    BlobUri = _containerClient.GetBlobClient(blobItem.Name).Uri.ToString(),
                    SizeBytes = blobItem.Properties.ContentLength ?? 0,
                    ContentHash = blobItem.Metadata.TryGetValue("ContentHash", out var ch) ? ch : "",
                    CreatedAt = blobItem.Properties.CreatedOn?.UtcDateTime ?? DateTime.MinValue,
                    Metadata = new ArtifactMetadata
                    {
                        EpochId = blobItem.Metadata.TryGetValue("EpochId", out var ei) ? ei : "",
                        GenesisHash = blobItem.Metadata.TryGetValue("GenesisHash", out var gh) ? gh : null,
                        BankProfile = blobItem.Metadata.TryGetValue("BankProfile", out var bpv) ? bpv : null,
                        ArtifactType = blobItem.Metadata.TryGetValue("ArtifactType", out var atv) ? atv : ""
                    }
                });
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to list artifacts from blob storage");
        }

        return results;
    }

    public async Task<bool> ExistsAsync(string path, CancellationToken ct = default)
    {
        if (_containerClient == null)
            return false;

        try
        {
            var blobClient = _containerClient.GetBlobClient(path);
            return await blobClient.ExistsAsync(ct);
        }
        catch
        {
            return false;
        }
    }

    private string BuildBlobPath(string artifactName, ArtifactMetadata metadata)
    {
        var parts = new List<string>();

        if (!string.IsNullOrEmpty(metadata.EpochId))
            parts.Add(metadata.EpochId);

        if (!string.IsNullOrEmpty(metadata.BankProfile))
            parts.Add(metadata.BankProfile);

        if (!string.IsNullOrEmpty(metadata.ArtifactType))
            parts.Add(metadata.ArtifactType);

        parts.Add(artifactName);

        return string.Join("/", parts);
    }

    private static string ComputeHash(byte[] content)
    {
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(content);
        return $"SHA256:{Convert.ToHexString(hash)}";
    }
}
