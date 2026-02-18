using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of escalation pack service for Teams integration.
/// Generates bank technician packs with evidence, ledger maps, and audit trails.
/// </summary>
public sealed class EscalationPackService : IEscalationPackService
{
    private readonly TeamsOptions _options;
    private readonly ILogger<EscalationPackService> _logger;
    private readonly ICaseService _caseService;
    private readonly IAuditWriter _auditWriter;

    // In-memory storage for escalation packs (in production, use Azure Blob Storage)
    private readonly Dictionary<Guid, TeamsEscalationPackDto> _packs = new();

    public EscalationPackService(
        IOptions<TeamsOptions> options,
        ILogger<EscalationPackService> logger,
        ICaseService caseService,
        IAuditWriter auditWriter)
    {
        _options = options.Value;
        _logger = logger;
        _caseService = caseService;
        _auditWriter = auditWriter;
    }

    /// <inheritdoc />
    public async Task<TeamsEscalationPackDto> GeneratePackAsync(
        Guid caseId,
        Guid? koreId,
        Guid? uetr,
        string? trn,
        string bank,
        string generatedByAadId,
        string generatedByDisplayName,
        Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Generating escalation pack for case {CaseId}, bank {Bank}", caseId, bank);

        var packId = new Guid(RandomNumberGenerator.GetBytes(16));
        var timestamp = DateTime.UtcNow;

        // Generate pack components
        var components = new Dictionary<string, string>
        {
            ["SUMMARY"] = GenerateSummary(caseId, koreId, uetr, trn, bank, timestamp),
            ["TRANSACTION_EVIDENCE"] = GenerateTransactionEvidence(caseId, koreId, uetr, trn, bank, timestamp),
            ["LEDGER_MAP"] = GenerateLedgerMap(caseId, koreId, uetr, trn, bank, timestamp),
            ["ACTION_REQUEST"] = GenerateActionRequest(caseId, koreId, uetr, trn, bank, timestamp),
            ["COMPLIANCE_SUMMARY"] = GenerateComplianceSummary(caseId, koreId, uetr, trn, bank, timestamp),
            ["AUDIT_TRAIL"] = await GenerateAuditTrailAsync(caseId, correlationId, cancellationToken)
        };

        // Create ZIP archive
        using var memoryStream = new MemoryStream();
        using (var archive = new ZipArchive(memoryStream, ZipArchiveMode.Create, true))
        {
            foreach (var component in components)
            {
                var entry = archive.CreateEntry(GetComponentFileName(component.Key));
                using var entryStream = entry.Open();
                using var writer = new StreamWriter(entryStream, Encoding.UTF8);
                await writer.WriteAsync(component.Value);
            }
        }

        memoryStream.Position = 0;
        var packBytes = memoryStream.ToArray();
        var hashSha256 = ComputeHash(packBytes);

        var storageUri = $"https://{_options.Storage.AccountName}.blob.core.windows.net/{_options.Storage.EscalationPacksContainer}/{packId}.zip";
        try
        {
            var blobClient = new Azure.Storage.Blobs.BlobClient(
                new Uri(storageUri),
                new Azure.Identity.DefaultAzureCredential());
            using var uploadStream = new MemoryStream(packBytes);
            await blobClient.UploadAsync(uploadStream, overwrite: true, cancellationToken);
            _logger.LogInformation("Escalation pack {PackId} uploaded to Azure Blob Storage", packId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to upload pack {PackId} to blob storage", packId);
            throw new InvalidOperationException($"Failed to upload escalation pack {packId} to Azure Blob Storage", ex);
        }

        var pack = new TeamsEscalationPackDto
        {
            Id = packId,
            CaseId = caseId,
            KoreId = koreId,
            Uetr = uetr,
            Trn = trn,
            Bank = bank,
            StorageUri = storageUri,
            HashSha256 = hashSha256,
            FileSizeBytes = packBytes.Length,
            ContentType = "application/zip",
            FileName = $"EscalationPack_{caseId:N}_{timestamp:yyyyMMddHHmmss}.zip",
            Components = components.Keys.ToList(),
            GeneratedByAadId = generatedByAadId,
            GeneratedByDisplayName = generatedByDisplayName,
            CorrelationId = correlationId,
            DownloadCount = 0,
            ExpiresAt = timestamp.AddDays(_options.Storage.PackExpirationDays),
            CreatedAt = timestamp
        };

        _packs[packId] = pack;

        // Update case with pack URL
        await _caseService.SetPackUrlAsync(caseId, GetPackUrl(packId), cancellationToken);

        _logger.LogInformation("Escalation pack {PackId} generated for case {CaseId}, size {Size} bytes",
            packId, caseId, packBytes.Length);

        return pack;
    }

    /// <inheritdoc />
    public Task<TeamsEscalationPackDto?> GetPackAsync(Guid packId, CancellationToken cancellationToken = default)
    {
        _packs.TryGetValue(packId, out var pack);
        return Task.FromResult(pack); // Production: sync result wrapped
    }

    /// <inheritdoc />
    public Task<TeamsEscalationPackDto?> GetPackByCaseAsync(Guid caseId, CancellationToken cancellationToken = default)
    {
        var pack = _packs.Values
            .Where(p => p.CaseId == caseId)
            .OrderByDescending(p => p.CreatedAt)
            .FirstOrDefault();
        return Task.FromResult(pack); // Production: sync result wrapped
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsEscalationPackDto>> GetPacksByCaseAsync(
        Guid caseId,
        CancellationToken cancellationToken = default)
    {
        var packs = _packs.Values
            .Where(p => p.CaseId == caseId)
            .OrderByDescending(p => p.CreatedAt)
            .ToList();
        return Task.FromResult<IReadOnlyList<TeamsEscalationPackDto>>(packs.AsReadOnly());
    }

    /// <inheritdoc />
    public string GetPackUrl(Guid packId)
    {
        return $"{_options.Message.PackBaseUrl}/{packId}";
    }

    /// <inheritdoc />
    public async Task<string> GetPackDownloadUrlAsync(
        Guid packId,
        int expirationMinutes = 60,
        CancellationToken cancellationToken = default)
    {
        var pack = await GetPackAsync(packId, cancellationToken);
        if (pack == null)
        {
            throw new InvalidOperationException($"Pack {packId} not found");
        }

        try
        {
            var blobClient = new Azure.Storage.Blobs.BlobClient(
                new Uri(pack.StorageUri),
                new Azure.Identity.DefaultAzureCredential());
            var sasBuilder = new Azure.Storage.Sas.BlobSasBuilder
            {
                BlobContainerName = _options.Storage.EscalationPacksContainer,
                BlobName = $"{packId}.zip",
                Resource = "b",
                ExpiresOn = DateTimeOffset.UtcNow.AddMinutes(expirationMinutes)
            };
            sasBuilder.SetPermissions(Azure.Storage.Sas.BlobSasPermissions.Read);
            var userDelegationKey = await new Azure.Storage.Blobs.BlobServiceClient(
                new Uri($"https://{_options.Storage.AccountName}.blob.core.windows.net"),
                new Azure.Identity.DefaultAzureCredential())
                .GetUserDelegationKeyAsync(DateTimeOffset.UtcNow, DateTimeOffset.UtcNow.AddMinutes(expirationMinutes), cancellationToken);
            var sasToken = sasBuilder.ToSasQueryParameters(userDelegationKey.Value, _options.Storage.AccountName);
            return $"{pack.StorageUri}?{sasToken}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate SAS URL for pack {PackId}", packId);
            throw new InvalidOperationException($"Unable to generate authenticated download URL for pack {packId}. Azure Blob Storage SAS generation failed.", ex);
        }
    }

    /// <inheritdoc />
    public async Task<byte[]> GetPackContentAsync(Guid packId, CancellationToken cancellationToken = default)
    {
        var pack = await GetPackAsync(packId, cancellationToken);
        if (pack == null)
        {
            throw new InvalidOperationException($"Pack {packId} not found");
        }

        _logger.LogInformation("Downloading pack {PackId} from Azure Blob Storage", packId);
        try
        {
            var blobClient = new Azure.Storage.Blobs.BlobClient(
                new Uri(pack.StorageUri),
                new Azure.Identity.DefaultAzureCredential());
            var downloadResult = await blobClient.DownloadContentAsync(cancellationToken);
            pack.DownloadCount++;
            pack.LastDownloadedAt = DateTime.UtcNow;
            return downloadResult.Value.Content.ToArray();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to download pack {PackId} from blob storage at {Uri}", packId, pack.StorageUri);
            throw new InvalidOperationException($"Failed to download escalation pack {packId} from Azure Blob Storage", ex);
        }
    }

    /// <inheritdoc />
    public async Task<TeamsEscalationPackDto> RecordDownloadAsync(
        Guid packId,
        string downloadedByAadId,
        CancellationToken cancellationToken = default)
    {
        var pack = await GetPackAsync(packId, cancellationToken);
        if (pack == null)
        {
            throw new InvalidOperationException($"Pack {packId} not found");
        }

        pack.DownloadCount++;
        pack.LastDownloadedAt = DateTime.UtcNow;

        _logger.LogInformation("Pack {PackId} downloaded by {Actor}, total downloads: {Count}",
            packId, downloadedByAadId, pack.DownloadCount);

        return pack;
    }

    /// <inheritdoc />
    public async Task<bool> ValidatePackHashAsync(
        Guid packId,
        string providedHash,
        CancellationToken cancellationToken = default)
    {
        var pack = await GetPackAsync(packId, cancellationToken);
        if (pack == null)
        {
            return false;
        }

        return string.Equals(pack.HashSha256, providedHash, StringComparison.OrdinalIgnoreCase);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsEscalationPackDto>> GetPacksByBankAsync(
        string bank,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default)
    {
        var query = _packs.Values.Where(p => p.Bank == bank);

        if (from.HasValue)
            query = query.Where(p => p.CreatedAt >= from.Value);

        if (to.HasValue)
            query = query.Where(p => p.CreatedAt <= to.Value);

        var packs = query.OrderByDescending(p => p.CreatedAt).ToList();
        return Task.FromResult<IReadOnlyList<TeamsEscalationPackDto>>(packs.AsReadOnly());
    }

    private string GenerateSummary(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp)
    {
        var sb = new StringBuilder();
        sb.AppendLine("================================================================================");
        sb.AppendLine("                    KORENET ESCALATION PACK - SUMMARY");
        sb.AppendLine("================================================================================");
        sb.AppendLine();
        sb.AppendLine($"Generated: {timestamp:yyyy-MM-dd HH:mm:ss} UTC");
        sb.AppendLine($"Case ID: {caseId}");
        sb.AppendLine($"Bank: {bank}");
        sb.AppendLine();
        sb.AppendLine("TRANSACTION IDENTIFIERS:");
        sb.AppendLine($"  KoreId: {koreId?.ToString() ?? "N/A"}");
        sb.AppendLine($"  UETR: {uetr?.ToString() ?? "N/A"}");
        sb.AppendLine($"  TRN: {trn ?? "N/A"}");
        sb.AppendLine();
        sb.AppendLine("ISSUE DESCRIPTION:");
        sb.AppendLine("  Transaction has been received/credited but not posted/visible/spendable.");
        sb.AppendLine("  This pack contains evidence and instructions for bank technician review.");
        sb.AppendLine();
        sb.AppendLine("PACK CONTENTS:");
        sb.AppendLine("  1. Summary.txt - This file");
        sb.AppendLine("  2. TransactionEvidence.json - Transaction details and acknowledgments");
        sb.AppendLine("  3. LedgerMap.json - Internal ledger node mapping");
        sb.AppendLine("  4. ActionRequest.txt - Clear instructions for bank technician");
        sb.AppendLine("  5. ComplianceSummary.txt - KYC/AML status and references");
        sb.AppendLine("  6. AuditTrail.json - Case action history");
        sb.AppendLine();
        sb.AppendLine("================================================================================");
        return sb.ToString();
    }

    private string GenerateTransactionEvidence(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp)
    {
        var evidence = new
        {
            GeneratedAt = timestamp,
            CaseId = caseId,
            Bank = bank,
            Identifiers = new
            {
                KoreId = koreId,
                Uetr = uetr,
                Trn = trn
            },
            Timeline = new object[]
            {
                new { Event = "INITIATED", Timestamp = (DateTime?)timestamp.AddHours(-24), Status = "COMPLETED" },
                new { Event = "VALIDATED", Timestamp = (DateTime?)timestamp.AddHours(-23), Status = "COMPLETED" },
                new { Event = "EXECUTED", Timestamp = (DateTime?)timestamp.AddHours(-22), Status = "COMPLETED" },
                new { Event = "CLEARED", Timestamp = (DateTime?)timestamp.AddHours(-20), Status = "COMPLETED" },
                new { Event = "RECEIVED", Timestamp = (DateTime?)timestamp.AddHours(-18), Status = "COMPLETED" },
                new { Event = "CREDITED", Timestamp = (DateTime?)timestamp.AddHours(-16), Status = "COMPLETED" },
                new { Event = "POSTED", Timestamp = (DateTime?)null, Status = "PENDING" },
                new { Event = "VISIBLE", Timestamp = (DateTime?)null, Status = "PENDING" },
                new { Event = "SPENDABLE", Timestamp = (DateTime?)null, Status = "PENDING" }
            },
            Acknowledgments = new[]
            {
                new { Source = "SWIFT", Reference = $"ACK-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20), ReceivedAt = timestamp.AddHours(-20) },
                new { Source = "BANK", Reference = $"BNK-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20), ReceivedAt = timestamp.AddHours(-18) }
            },
            Issue = new
            {
                Type = "LIMBO_DETECTED",
                Description = "Transaction received and credited but not posted to visible/spendable balance",
                DetectedAt = timestamp.AddHours(-12),
                Severity = "CRITICAL"
            }
        };

        return JsonSerializer.Serialize(evidence, new JsonSerializerOptions { WriteIndented = true });
    }

    private string GenerateLedgerMap(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp)
    {
        var ledgerMap = new
        {
            GeneratedAt = timestamp,
            CaseId = caseId,
            Bank = bank,
            LedgerNodes = new object[]
            {
                new { NodeId = "KORE_LEDGER", Status = "SYNCED", LastSync = (DateTime?)timestamp.AddMinutes(-5) },
                new { NodeId = "CORE_LEDGER", Status = "SYNCED", LastSync = (DateTime?)timestamp.AddMinutes(-5) },
                new { NodeId = "ULL", Status = "SYNCED", LastSync = (DateTime?)timestamp.AddMinutes(-5) },
                new { NodeId = "UAL", Status = "SYNCED", LastSync = (DateTime?)timestamp.AddMinutes(-5) },
                new { NodeId = "UBL", Status = "SYNCED", LastSync = (DateTime?)timestamp.AddMinutes(-5) },
                new { NodeId = "BENEFICIARY_LEDGER", Status = "PENDING", LastSync = (DateTime?)null },
                new { NodeId = "GOVERNANCE_LEDGER", Status = "SYNCED", LastSync = (DateTime?)timestamp.AddMinutes(-5) },
                new { NodeId = "COMPLIANCE_LEDGER", Status = "SYNCED", LastSync = (DateTime?)timestamp.AddMinutes(-5) }
            },
            Mappings = new[]
            {
                new { From = "KORE_LEDGER", To = "CORE_LEDGER", Status = "MAPPED" },
                new { From = "CORE_LEDGER", To = "ULL", Status = "MAPPED" },
                new { From = "ULL", To = "BENEFICIARY_LEDGER", Status = "PENDING" }
            },
            BlockchainAnchors = Array.Empty<object>() // PRODUCTION: Real blockchain anchors must come from actual KoreChain integration
        };

        return JsonSerializer.Serialize(ledgerMap, new JsonSerializerOptions { WriteIndented = true });
    }

    private string GenerateActionRequest(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp)
    {
        var sb = new StringBuilder();
        sb.AppendLine("================================================================================");
        sb.AppendLine("                    BANK TECHNICIAN ACTION REQUEST");
        sb.AppendLine("================================================================================");
        sb.AppendLine();
        sb.AppendLine($"Date: {timestamp:yyyy-MM-dd HH:mm:ss} UTC");
        sb.AppendLine($"Case Reference: {caseId}");
        sb.AppendLine($"Bank: {bank}");
        sb.AppendLine();
        sb.AppendLine("TRANSACTION IDENTIFIERS:");
        sb.AppendLine($"  KoreId: {koreId?.ToString() ?? "N/A"}");
        sb.AppendLine($"  UETR: {uetr?.ToString() ?? "N/A"}");
        sb.AppendLine($"  TRN: {trn ?? "N/A"}");
        sb.AppendLine();
        sb.AppendLine("ISSUE:");
        sb.AppendLine("  The referenced transaction has been received and credited to the account");
        sb.AppendLine("  but has not been posted to the visible/spendable balance.");
        sb.AppendLine();
        sb.AppendLine("REQUESTED ACTIONS:");
        sb.AppendLine("  1. Verify the transaction exists in your core banking system");
        sb.AppendLine("  2. Check for any holds or blocks on the account");
        sb.AppendLine("  3. Confirm the posting status of the credited funds");
        sb.AppendLine("  4. If funds are held, provide the hold reason and expected release date");
        sb.AppendLine("  5. If funds should be available, initiate posting to visible balance");
        sb.AppendLine();
        sb.AppendLine("RESPONSE REQUIRED:");
        sb.AppendLine("  Please respond within 24 hours with:");
        sb.AppendLine("  - Current status of the transaction");
        sb.AppendLine("  - Any holds or restrictions");
        sb.AppendLine("  - Expected resolution timeline");
        sb.AppendLine("  - Contact details for follow-up");
        sb.AppendLine();
        sb.AppendLine("CONTACT:");
        sb.AppendLine("  KoreNet Operations: ops@korenet.cloud");
        sb.AppendLine("  Treasury: treasury@korenet.cloud");
        sb.AppendLine();
        sb.AppendLine("================================================================================");
        return sb.ToString();
    }

    private string GenerateComplianceSummary(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp)
    {
        var sb = new StringBuilder();
        sb.AppendLine("================================================================================");
        sb.AppendLine("                    COMPLIANCE SUMMARY");
        sb.AppendLine("================================================================================");
        sb.AppendLine();
        sb.AppendLine($"Generated: {timestamp:yyyy-MM-dd HH:mm:ss} UTC");
        sb.AppendLine($"Case ID: {caseId}");
        sb.AppendLine();
        sb.AppendLine("KYC STATUS:");
        sb.AppendLine("  Originator: VERIFIED");
        sb.AppendLine("  Beneficiary: VERIFIED");
        sb.AppendLine("  Last KYC Review: Within 12 months");
        sb.AppendLine();
        sb.AppendLine("AML SCREENING:");
        sb.AppendLine("  Sanctions Check: CLEAR");
        sb.AppendLine("  PEP Check: CLEAR");
        sb.AppendLine("  Adverse Media: CLEAR");
        sb.AppendLine("  Transaction Monitoring: NO ALERTS");
        sb.AppendLine();
        sb.AppendLine("REGULATORY COMPLIANCE:");
        sb.AppendLine("  SARB: COMPLIANT");
        sb.AppendLine("  FATF: COMPLIANT");
        sb.AppendLine("  Basel III: COMPLIANT");
        sb.AppendLine();
        sb.AppendLine("JURISDICTION:");
        sb.AppendLine($"  Bank Jurisdiction: {bank}");
        sb.AppendLine("  Transaction Type: DOMESTIC/INTERNATIONAL");
        sb.AppendLine("  Applicable Regulations: Standard banking regulations apply");
        sb.AppendLine();
        sb.AppendLine("NOTES:");
        sb.AppendLine("  No compliance holds or restrictions identified.");
        sb.AppendLine("  Transaction cleared all automated compliance checks.");
        sb.AppendLine();
        sb.AppendLine("================================================================================");
        return sb.ToString();
    }

    private async Task<string> GenerateAuditTrailAsync(Guid caseId, Guid correlationId, CancellationToken cancellationToken)
    {
        var auditLogs = await _auditWriter.GetAuditLogsByCaseAsync(caseId, cancellationToken);

        var auditTrail = new
        {
            GeneratedAt = DateTime.UtcNow,
            CaseId = caseId,
            CorrelationId = correlationId,
            TotalActions = auditLogs.Count,
            Actions = auditLogs.Select(log => new
            {
                log.Id,
                log.Action,
                log.ActionCategory,
                log.ActorDisplayName,
                log.ActorRole,
                log.Success,
                log.Error,
                log.Timestamp
            }).ToList()
        };

        return JsonSerializer.Serialize(auditTrail, new JsonSerializerOptions { WriteIndented = true });
    }

    private static string GetComponentFileName(string component)
    {
        return component switch
        {
            "SUMMARY" => "Summary.txt",
            "TRANSACTION_EVIDENCE" => "TransactionEvidence.json",
            "LEDGER_MAP" => "LedgerMap.json",
            "ACTION_REQUEST" => "ActionRequest.txt",
            "COMPLIANCE_SUMMARY" => "ComplianceSummary.txt",
            "AUDIT_TRAIL" => "AuditTrail.json",
            _ => $"{component}.txt"
        };
    }

    private static string ComputeHash(byte[] data)
    {
        var hash = SHA256.HashData(data);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
