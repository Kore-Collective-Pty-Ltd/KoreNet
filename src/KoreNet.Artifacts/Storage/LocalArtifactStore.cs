using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Artifacts.Storage;

/// <summary>
/// Local file system artifact store.
/// Default storage location: /data/artifacts (container mount).
/// </summary>
public class LocalArtifactStore : IArtifactStore
{
    private readonly ILogger<LocalArtifactStore>? _logger;
    private readonly string _basePath;
    private readonly IArtifactStore? _blobSink;

    public StorageLocationType StorageType => _blobSink != null 
        ? StorageLocationType.Hybrid 
        : StorageLocationType.LocalFileSystem;

    public LocalArtifactStore(
        string? basePath = null,
        IArtifactStore? blobSink = null,
        ILogger<LocalArtifactStore>? logger = null)
    {
        _logger = logger;
        _blobSink = blobSink;
        _basePath = basePath ?? GetDefaultBasePath();

        EnsureDirectoryExists(_basePath);
    }

    private static string GetDefaultBasePath()
    {
        var envPath = Environment.GetEnvironmentVariable("ARTIFACT_STORAGE_PATH");
        if (!string.IsNullOrEmpty(envPath))
            return envPath;

        var possiblePaths = new[]
        {
            "/data/artifacts",
            "./data/artifacts",
            Path.Combine(AppContext.BaseDirectory, "data", "artifacts"),
            Path.Combine(Directory.GetCurrentDirectory(), "data", "artifacts")
        };

        foreach (var path in possiblePaths)
        {
            try
            {
                Directory.CreateDirectory(path);
                return Path.GetFullPath(path);
            }
            catch
            {
                continue;
            }
        }

        return "/data/artifacts";
    }

    public async Task<ArtifactStorageResult> StoreAsync(
        string artifactName,
        byte[] content,
        ArtifactMetadata metadata,
        CancellationToken ct = default)
    {
        try
        {
            var contentHash = ComputeHash(content);
            var relativePath = BuildRelativePath(artifactName, metadata);
            var fullPath = Path.Combine(_basePath, relativePath);

            EnsureDirectoryExists(Path.GetDirectoryName(fullPath)!);

            await File.WriteAllBytesAsync(fullPath, content, ct);

            var metadataPath = fullPath + ".meta.json";
            var metadataJson = JsonSerializer.Serialize(new
            {
                metadata.EpochId,
                metadata.GenesisHash,
                metadata.BankProfile,
                metadata.ArtifactType,
                metadata.ContentType,
                metadata.KoreId,
                metadata.VaultId,
                metadata.CorrelationId,
                ContentHash = contentHash,
                SizeBytes = content.Length,
                StoredAt = DateTime.UtcNow,
                metadata.CustomMetadata
            }, new JsonSerializerOptions { WriteIndented = true });

            await File.WriteAllTextAsync(metadataPath, metadataJson, ct);

            _logger?.LogDebug("Stored artifact {Name} at {Path}", artifactName, fullPath);

            var result = new ArtifactStorageResult
            {
                Success = true,
                Path = relativePath,
                ContentHash = contentHash,
                SizeBytes = content.Length,
                StoredAt = DateTime.UtcNow
            };

            if (_blobSink != null)
            {
                try
                {
                    var blobResult = await _blobSink.StoreAsync(artifactName, content, metadata, ct);
                    if (blobResult.Success)
                    {
                        result.BlobUri = blobResult.BlobUri;
                        _logger?.LogDebug("Replicated artifact {Name} to blob storage", artifactName);
                    }
                }
                catch (Exception ex)
                {
                    _logger?.LogWarning(ex, "Failed to replicate artifact {Name} to blob storage", artifactName);
                }
            }

            return result;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to store artifact {Name}", artifactName);
            return new ArtifactStorageResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<byte[]?> RetrieveAsync(string path, CancellationToken ct = default)
    {
        var fullPath = Path.Combine(_basePath, path);

        if (!File.Exists(fullPath))
        {
            if (_blobSink != null)
            {
                return await _blobSink.RetrieveAsync(path, ct);
            }
            return null;
        }

        return await File.ReadAllBytesAsync(fullPath, ct);
    }

    public Task<IReadOnlyList<ArtifactInfo>> ListAsync(
        string? epochId = null,
        string? bankProfile = null,
        string? artifactType = null,
        CancellationToken ct = default)
    {
        var results = new List<ArtifactInfo>();

        var searchPath = _basePath;
        if (!string.IsNullOrEmpty(epochId))
        {
            searchPath = Path.Combine(searchPath, epochId);
        }

        if (!Directory.Exists(searchPath))
        {
            return Task.FromResult<IReadOnlyList<ArtifactInfo>>(results);
        }

        var metaFiles = Directory.GetFiles(searchPath, "*.meta.json", SearchOption.AllDirectories);

        foreach (var metaFile in metaFiles)
        {
            try
            {
                var json = File.ReadAllText(metaFile);
                var meta = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(json);

                if (meta == null) continue;

                if (!string.IsNullOrEmpty(bankProfile) && 
                    meta.TryGetValue("BankProfile", out var bp) && 
                    bp.GetString() != bankProfile)
                    continue;

                if (!string.IsNullOrEmpty(artifactType) && 
                    meta.TryGetValue("ArtifactType", out var at) && 
                    at.GetString() != artifactType)
                    continue;

                var artifactPath = metaFile.Replace(".meta.json", "");
                var relativePath = Path.GetRelativePath(_basePath, artifactPath);

                results.Add(new ArtifactInfo
                {
                    Name = Path.GetFileName(artifactPath),
                    Path = relativePath,
                    SizeBytes = meta.TryGetValue("SizeBytes", out var sb) ? sb.GetInt64() : 0,
                    ContentHash = meta.TryGetValue("ContentHash", out var ch) ? ch.GetString() ?? "" : "",
                    CreatedAt = meta.TryGetValue("StoredAt", out var sa) ? sa.GetDateTime() : DateTime.MinValue,
                    Metadata = new ArtifactMetadata
                    {
                        EpochId = meta.TryGetValue("EpochId", out var ei) ? ei.GetString() ?? "" : "",
                        GenesisHash = meta.TryGetValue("GenesisHash", out var gh) ? gh.GetString() : null,
                        BankProfile = meta.TryGetValue("BankProfile", out var bpv) ? bpv.GetString() : null,
                        ArtifactType = meta.TryGetValue("ArtifactType", out var atv) ? atv.GetString() ?? "" : "",
                        ContentType = meta.TryGetValue("ContentType", out var ct2) ? ct2.GetString() ?? "" : ""
                    }
                });
            }
            catch
            {
                continue;
            }
        }

        return Task.FromResult<IReadOnlyList<ArtifactInfo>>(results);
    }

    public Task<bool> ExistsAsync(string path, CancellationToken ct = default)
    {
        var fullPath = Path.Combine(_basePath, path);
        return Task.FromResult(File.Exists(fullPath));
    }

    private string BuildRelativePath(string artifactName, ArtifactMetadata metadata)
    {
        var parts = new List<string>();

        if (!string.IsNullOrEmpty(metadata.EpochId))
            parts.Add(metadata.EpochId);

        if (!string.IsNullOrEmpty(metadata.BankProfile))
            parts.Add(metadata.BankProfile);

        if (!string.IsNullOrEmpty(metadata.ArtifactType))
            parts.Add(metadata.ArtifactType);

        parts.Add(artifactName);

        return Path.Combine(parts.ToArray());
    }

    private static string ComputeHash(byte[] content)
    {
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(content);
        return $"SHA256:{Convert.ToHexString(hash)}";
    }

    private static void EnsureDirectoryExists(string path)
    {
        if (!Directory.Exists(path))
        {
            Directory.CreateDirectory(path);
        }
    }
}
