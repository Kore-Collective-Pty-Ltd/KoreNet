using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Storage.Blobs;
using KoreNet.Cases.Core.Entities;
using KoreNet.Cases.Core.Enums;
using KoreNet.Cases.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Cases.Application.Services;

public interface IEvidencePackService
{
    Task<EvidencePackResult> GenerateAsync(Guid caseId, Guid tenantId, string actor, CancellationToken ct = default);
}

public sealed record EvidencePackResult
{
    public Guid ExportId { get; init; }
    public string StorageUri { get; init; } = string.Empty;
    public string Checksum { get; init; } = string.Empty;
    public long FileSizeBytes { get; init; }
}

public sealed class EvidencePackService : IEvidencePackService
{
    private readonly ICaseRepository _caseRepo;
    private readonly ICaseEventRepository _eventRepo;
    private readonly IEvidenceExportRepository _exportRepo;
    private readonly BlobServiceClient? _blobClient;
    private readonly ILogger<EvidencePackService> _logger;
    private const string ContainerName = "evidence-packs";

    public EvidencePackService(
        ICaseRepository caseRepo,
        ICaseEventRepository eventRepo,
        IEvidenceExportRepository exportRepo,
        ILogger<EvidencePackService> logger,
        IServiceProvider serviceProvider)
    {
        _caseRepo = caseRepo;
        _eventRepo = eventRepo;
        _exportRepo = exportRepo;
        _logger = logger;
        _blobClient = serviceProvider.GetService(typeof(BlobServiceClient)) as BlobServiceClient;
    }

    public async Task<EvidencePackResult> GenerateAsync(Guid caseId, Guid tenantId, string actor, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating evidence pack for case {CaseId}", caseId);

        var caseEntity = await _caseRepo.GetByIdAsync(caseId, ct)
            ?? throw new InvalidOperationException($"Case {caseId} not found");

        if (caseEntity.TenantId != tenantId)
            throw new UnauthorizedAccessException($"Case {caseId} does not belong to tenant {tenantId}");

        var events = await _eventRepo.GetByCaseIdAsync(caseId, ct);

        using var memoryStream = new MemoryStream();
        using (var archive = new ZipArchive(memoryStream, ZipArchiveMode.Create, true))
        {
            var summaryEntry = archive.CreateEntry("summary.json");
            await using (var entryStream = summaryEntry.Open())
            {
                var summary = new
                {
                    CaseId = caseEntity.Id,
                    caseEntity.TransactionId,
                    CaseType = caseEntity.CaseType.ToString(),
                    Severity = caseEntity.Severity.ToString(),
                    Status = caseEntity.Status.ToString(),
                    caseEntity.Owner,
                    caseEntity.SlaDueAt,
                    caseEntity.CreatedAt,
                    GeneratedAt = DateTime.UtcNow,
                    GeneratedBy = actor,
                    EventCount = events.Count
                };
                await JsonSerializer.SerializeAsync(entryStream, summary, cancellationToken: ct);
            }

            var eventsEntry = archive.CreateEntry("events.json");
            await using (var entryStream = eventsEntry.Open())
            {
                var eventData = events.Select(e => new
                {
                    e.Id,
                    EventType = e.EventType.ToString(),
                    e.PayloadJson,
                    e.CorrelationId,
                    e.CreatedAt
                });
                await JsonSerializer.SerializeAsync(entryStream, eventData, cancellationToken: ct);
            }

            var evidenceEntry = archive.CreateEntry("case_evidence.json");
            await using (var entryStream = evidenceEntry.Open())
            {
                await using var writer = new StreamWriter(entryStream);
                await writer.WriteAsync(caseEntity.EvidenceJson);
            }

            var timelineEntry = archive.CreateEntry("timeline.txt");
            await using (var entryStream = timelineEntry.Open())
            {
                await using var writer = new StreamWriter(entryStream);
                await writer.WriteLineAsync($"Evidence Pack for Case {caseId}");
                await writer.WriteLineAsync($"Generated: {DateTime.UtcNow:O}");
                await writer.WriteLineAsync($"Type: {caseEntity.CaseType}");
                await writer.WriteLineAsync($"Severity: {caseEntity.Severity}");
                await writer.WriteLineAsync("---");
                foreach (var evt in events.OrderBy(e => e.CreatedAt))
                {
                    await writer.WriteLineAsync($"[{evt.CreatedAt:O}] {evt.EventType}: {evt.PayloadJson}");
                }
            }
        }

        var zipBytes = memoryStream.ToArray();
        var checksum = Convert.ToHexString(SHA256.HashData(zipBytes)).ToLowerInvariant();
        var blobName = $"{caseId}/{DateTime.UtcNow:yyyyMMdd-HHmmss}.zip";
        var storageUri = $"{ContainerName}/{blobName}";

        if (_blobClient is not null)
        {
            var containerClient = _blobClient.GetBlobContainerClient(ContainerName);
            await containerClient.CreateIfNotExistsAsync(cancellationToken: ct);
            var blobClientRef = containerClient.GetBlobClient(blobName);
            using var uploadStream = new MemoryStream(zipBytes);
            await blobClientRef.UploadAsync(uploadStream, overwrite: true, cancellationToken: ct);
            storageUri = blobClientRef.Uri.ToString();
            _logger.LogInformation("Evidence pack uploaded to blob storage: {Uri}", storageUri);
        }
        else
        {
            _logger.LogWarning("BlobServiceClient not configured, evidence pack stored as reference only: {Uri}", storageUri);
        }

        var export = EvidenceExport.Create(tenantId, caseId, storageUri, checksum, zipBytes.Length, "application/zip", actor);
        await _exportRepo.AddAsync(export, ct);

        await _eventRepo.AddAsync(CaseEvent.Create(
            tenantId, caseId, CaseEventType.EvidencePackGenerated,
            JsonSerializer.Serialize(new { ExportId = export.Id, StorageUri = storageUri, Checksum = checksum }),
            null, actor), ct);

        _logger.LogInformation("Evidence pack generated for case {CaseId}: {StorageUri}, checksum={Checksum}",
            caseId, storageUri, checksum);

        return new EvidencePackResult
        {
            ExportId = export.Id,
            StorageUri = storageUri,
            Checksum = checksum,
            FileSizeBytes = zipBytes.Length
        };
    }
}
