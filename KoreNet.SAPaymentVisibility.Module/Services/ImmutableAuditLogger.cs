using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Storage.Blobs;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.SAPaymentVisibility.Module.Configuration;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface IImmutableAuditLogger
{
    Task<SAPaymentAuditRecord> LogAsync(string koreId, string eventType, object eventData, CancellationToken ct = default);
    Task<List<SAPaymentAuditRecord>> GetAuditTrailAsync(string koreId, CancellationToken ct = default);
    Task<bool> VerifyHashChainAsync(string koreId, CancellationToken ct = default);
}

public sealed class ImmutableAuditLogger : IImmutableAuditLogger
{
    private readonly SAPaymentVisibilityDbContext _db;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly SAPaymentVisibilityConfig _config;
    private readonly BlobContainerClient? _blobContainer;
    private readonly ILogger<ImmutableAuditLogger> _logger;

    public ImmutableAuditLogger(
        SAPaymentVisibilityDbContext db,
        SAVisibilityTelemetry telemetry,
        IOptions<SAPaymentVisibilityConfig> config,
        ILogger<ImmutableAuditLogger> logger)
    {
        _db = db;
        _telemetry = telemetry;
        _config = config.Value;
        _logger = logger;

        if (!string.IsNullOrEmpty(_config.BlobStorageConnectionString))
        {
            var blobServiceClient = new BlobServiceClient(_config.BlobStorageConnectionString);
            _blobContainer = blobServiceClient.GetBlobContainerClient(_config.BlobContainerName);
        }
    }

    public async Task<SAPaymentAuditRecord> LogAsync(
        string koreId,
        string eventType,
        object eventData,
        CancellationToken ct = default)
    {
        var eventDataJson = JsonSerializer.Serialize(eventData, new JsonSerializerOptions { WriteIndented = false });

        var previousRecord = await _db.AuditRecords
            .Where(r => r.KoreId == koreId)
            .OrderByDescending(r => r.CreatedAt)
            .FirstOrDefaultAsync(ct);

        var previousHash = previousRecord?.Hash ?? "GENESIS";
        var hashInput = $"{previousHash}|{koreId}|{eventType}|{eventDataJson}|{DateTime.UtcNow:O}";
        var hash = ComputeSha256(hashInput);

        var record = new SAPaymentAuditRecord
        {
            KoreId = koreId,
            EventType = eventType,
            EventDataJson = eventDataJson,
            Hash = hash,
            PreviousHash = previousHash
        };

        if (_blobContainer != null)
        {
            var blobName = $"{koreId}/{DateTime.UtcNow:yyyy/MM/dd}/{hash}.json";
            var blobContent = JsonSerializer.Serialize(new
            {
                koreId,
                eventType,
                eventData,
                hash,
                previousHash,
                timestamp = DateTime.UtcNow
            }, new JsonSerializerOptions { WriteIndented = true });

            try
            {
                await _blobContainer.CreateIfNotExistsAsync(cancellationToken: ct);
                var blobClient = _blobContainer.GetBlobClient(blobName);
                using var stream = new MemoryStream(Encoding.UTF8.GetBytes(blobContent));
                await blobClient.UploadAsync(stream, overwrite: false, cancellationToken: ct);
                record.BlobUri = blobClient.Uri.ToString();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to upload audit record to blob storage for KoreId {KoreId}", koreId);
            }
        }

        _db.AuditRecords.Add(record);
        await _db.SaveChangesAsync(ct);

        _telemetry.RecordAuditLogEntry(eventType);

        return record;
    }

    public async Task<List<SAPaymentAuditRecord>> GetAuditTrailAsync(string koreId, CancellationToken ct = default)
    {
        return await _db.AuditRecords
            .Where(r => r.KoreId == koreId)
            .OrderBy(r => r.CreatedAt)
            .ToListAsync(ct);
    }

    public async Task<bool> VerifyHashChainAsync(string koreId, CancellationToken ct = default)
    {
        var records = await GetAuditTrailAsync(koreId, ct);
        if (records.Count == 0) return true;

        for (int i = 0; i < records.Count; i++)
        {
            var record = records[i];
            var expectedPrevious = i == 0 ? "GENESIS" : records[i - 1].Hash;

            if (record.PreviousHash != expectedPrevious)
            {
                _logger.LogError("Audit hash chain broken for KoreId {KoreId} at record {Id}: expected previous {Expected}, got {Actual}",
                    koreId, record.Id, expectedPrevious, record.PreviousHash);
                _telemetry.RecordAuditChainVerificationFailure();
                return false;
            }
        }

        _telemetry.RecordAuditChainVerificationSuccess();
        return true;
    }

    private static string ComputeSha256(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
