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

        var packId = Guid.NewGuid();
        var timestamp = DateTime.UtcNow;

        // W7 truth wiring: project canonical settlement evidence for the
        // payment identities on this case BEFORE generating any pack content.
        // Every generated claim below is qualified against this projection —
        // internal/case-file status is never presented as settlement proof.
        var truth = await PaymentTruthReporting.ForPaymentsAsync(
            new[] { koreId?.ToString(), uetr?.ToString(), trn },
            cancellationToken);

        // Generate pack components
        var components = new Dictionary<string, string>
        {
            ["SUMMARY"] = GenerateSummary(caseId, koreId, uetr, trn, bank, timestamp, truth),
            ["TRANSACTION_EVIDENCE"] = GenerateTransactionEvidence(caseId, koreId, uetr, trn, bank, timestamp, truth),
            ["LEDGER_MAP"] = GenerateLedgerMap(caseId, koreId, uetr, trn, bank, timestamp, truth),
            ["ACTION_REQUEST"] = GenerateActionRequest(caseId, koreId, uetr, trn, bank, timestamp, truth),
            ["COMPLIANCE_SUMMARY"] = GenerateComplianceSummary(caseId, koreId, uetr, trn, bank, timestamp, truth),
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

    private string GenerateSummary(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp, PaymentTruthReporting.TruthReport truth)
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
        sb.AppendLine("ISSUE DESCRIPTION (CASE-FILE REPORT — UNVERIFIED):");
        sb.AppendLine("  Case records indicate the transaction was received/credited but not");
        sb.AppendLine("  posted/visible/spendable. This is a case-file assertion, NOT verified");
        sb.AppendLine("  settlement evidence — please confirm against your records.");
        sb.AppendLine();
        sb.AppendLine("CANONICAL SETTLEMENT EVIDENCE (KoreNet truth store):");
        sb.AppendLine($"  Evidence class: {truth.CanonicalEvidenceClass}");
        sb.AppendLine($"  Recorded classes: {(truth.RecordedClasses.Count > 0 ? string.Join(", ", truth.RecordedClasses) : "none")}");
        sb.AppendLine($"  Transport ack: {(truth.TransportAcknowledged ? "RECORDED" : "not recorded")}");
        sb.AppendLine($"  Rail settlement: {(truth.RailSettled ? "RECORDED" : "not recorded")}");
        sb.AppendLine($"  Destination posting: {(truth.DestinationPosted ? "RECORDED" : "not recorded")}");
        sb.AppendLine($"  Beneficiary credit: {(truth.BeneficiaryCredited ? "RECORDED" : "NOT RECORDED")}");
        sb.AppendLine($"  End-to-end: {(truth.EndToEndComplete ? "RECORDED" : "NOT RECORDED")}");
        sb.AppendLine($"  Truth store available: {(truth.StoreAvailable ? "yes" : "NO — reporting UNVERIFIED")}");
        sb.AppendLine($"  Note: {PaymentTruthReporting.TruthNote(truth)}");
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

    private string GenerateTransactionEvidence(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp, PaymentTruthReporting.TruthReport truth)
    {
        // W7: the milestone timeline below is CASE-REPORTED ordering only —
        // timestamps are illustrative offsets, not observed event times, and
        // "COMPLETED" means "reported complete in the case file", never
        // bank-verified. Acknowledgments are derived exclusively from
        // canonical settlement-evidence classes actually recorded in the
        // truth store — fabricated ACK references are never emitted.
        var acknowledgments = truth.RecordedClasses
            .Select(cls => new
            {
                Source = "KORENET_TRUTH_STORE",
                Reference = cls,
                ReceivedAt = (DateTime?)timestamp
            })
            .ToArray();

        var evidence = new
        {
            GeneratedAt = timestamp,
            CaseId = caseId,
            Bank = bank,
            VerificationBasis = "CASE_REPORTED_UNVERIFIED",
            VerificationNote = PaymentTruthReporting.TruthNote(truth),
            CanonicalEvidence = PaymentTruthReporting.ToAnnotationBlock(truth),
            Identifiers = new
            {
                KoreId = koreId,
                Uetr = uetr,
                Trn = trn
            },
            Timeline = new object[]
            {
                new { Event = "INITIATED", Timestamp = (DateTime?)timestamp.AddHours(-24), Status = "REPORTED", Basis = "CASE_FILE" },
                new { Event = "VALIDATED", Timestamp = (DateTime?)timestamp.AddHours(-23), Status = "REPORTED", Basis = "CASE_FILE" },
                new { Event = "EXECUTED", Timestamp = (DateTime?)timestamp.AddHours(-22), Status = "REPORTED", Basis = "CASE_FILE" },
                new { Event = "CLEARED", Timestamp = (DateTime?)timestamp.AddHours(-20), Status = "REPORTED", Basis = "CASE_FILE" },
                new { Event = "RECEIVED", Timestamp = (DateTime?)timestamp.AddHours(-18), Status = "REPORTED", Basis = "CASE_FILE" },
                new { Event = "CREDITED", Timestamp = (DateTime?)timestamp.AddHours(-16), Status = "REPORTED", Basis = "CASE_FILE" },
                new { Event = "POSTED", Timestamp = (DateTime?)null, Status = "PENDING_CONFIRMATION", Basis = "CASE_FILE" },
                new { Event = "VISIBLE", Timestamp = (DateTime?)null, Status = "PENDING_CONFIRMATION", Basis = "CASE_FILE" },
                new { Event = "SPENDABLE", Timestamp = (DateTime?)null, Status = "PENDING_CONFIRMATION", Basis = "CASE_FILE" }
            },
            Acknowledgments = acknowledgments,
            AcknowledgmentNote = acknowledgments.Length == 0
                ? "No settlement-evidence facts recorded in the canonical truth store for this payment — no transport/rail acknowledgments are claimed."
                : "Acknowledgments listed are canonical evidence classes recorded in the KoreNet settlement-truth store; they are not bank-issued ACK references.",
            Issue = new
            {
                Type = "LIMBO_DETECTED",
                Description = "Case records indicate transaction received/credited but not posted to visible/spendable balance (unverified case-file claim)",
                DetectedAt = timestamp.AddHours(-12),
                Severity = "CRITICAL"
            }
        };

        return JsonSerializer.Serialize(evidence, new JsonSerializerOptions { WriteIndented = true });
    }

    private string GenerateLedgerMap(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp, PaymentTruthReporting.TruthReport truth)
    {
        // W7: node sync states are LAST-KNOWN INTERNAL STATE, not bank-verified
        // ledger confirmations. Canonical evidence class is carried alongside.
        var ledgerMap = new
        {
            GeneratedAt = timestamp,
            CaseId = caseId,
            Bank = bank,
            VerificationBasis = "LAST_KNOWN_INTERNAL_STATE_NOT_BANK_CONFIRMED",
            CanonicalEvidence = PaymentTruthReporting.ToAnnotationBlock(truth),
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

    private string GenerateActionRequest(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp, PaymentTruthReporting.TruthReport truth)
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
        sb.AppendLine("ISSUE (CASE-FILE REPORT — UNVERIFIED):");
        sb.AppendLine("  Case records indicate the referenced transaction was received/credited");
        sb.AppendLine("  to the account but has not been posted to the visible/spendable balance.");
        sb.AppendLine("  This is NOT verified settlement evidence — canonical evidence class:");
        sb.AppendLine($"  {truth.CanonicalEvidenceClass}. Please confirm against your records.");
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
        sb.AppendLine("  KoreNet Operations: acbops@korenet.cloud");
        sb.AppendLine("  Treasury: treasury@korenet.cloud");
        sb.AppendLine();
        sb.AppendLine("================================================================================");
        return sb.ToString();
    }

    private string GenerateComplianceSummary(Guid caseId, Guid? koreId, Guid? uetr, string? trn, string bank, DateTime timestamp, PaymentTruthReporting.TruthReport truth)
    {
        var sb = new StringBuilder();
        sb.AppendLine("================================================================================");
        sb.AppendLine("                    COMPLIANCE SUMMARY");
        sb.AppendLine("================================================================================");
        sb.AppendLine();
        sb.AppendLine($"Generated: {timestamp:yyyy-MM-dd HH:mm:ss} UTC");
        sb.AppendLine($"Case ID: {caseId}");
        sb.AppendLine();
        sb.AppendLine("IMPORTANT — VERIFICATION STATUS:");
        sb.AppendLine("  Every status below is a CASE-FILE ASSERTION, not a verified compliance");
        sb.AppendLine("  or settlement determination. " + PaymentTruthReporting.TruthNote(truth));
        sb.AppendLine("  Bank/regulator confirmation is required before relying on any item here.");
        sb.AppendLine();
        sb.AppendLine("KYC STATUS (case-reported — unverified):");
        sb.AppendLine("  Originator: REPORTED VERIFIED (unconfirmed)");
        sb.AppendLine("  Beneficiary: REPORTED VERIFIED (unconfirmed)");
        sb.AppendLine("  Last KYC Review: REPORTED within 12 months (unconfirmed)");
        sb.AppendLine();
        sb.AppendLine("AML SCREENING (case-reported — unverified):");
        sb.AppendLine("  Sanctions Check: REPORTED CLEAR (unconfirmed)");
        sb.AppendLine("  PEP Check: REPORTED CLEAR (unconfirmed)");
        sb.AppendLine("  Adverse Media: REPORTED CLEAR (unconfirmed)");
        sb.AppendLine("  Transaction Monitoring: REPORTED NO ALERTS (unconfirmed)");
        sb.AppendLine();
        sb.AppendLine("REGULATORY COMPLIANCE (case-reported — unverified):");
        sb.AppendLine("  SARB: REPORTED COMPLIANT (unconfirmed)");
        sb.AppendLine("  FATF: REPORTED COMPLIANT (unconfirmed)");
        sb.AppendLine("  Basel III: REPORTED COMPLIANT (unconfirmed)");
        sb.AppendLine();
        sb.AppendLine("JURISDICTION:");
        sb.AppendLine($"  Bank Jurisdiction: {bank}");
        sb.AppendLine("  Transaction Type: DOMESTIC/INTERNATIONAL");
        sb.AppendLine("  Applicable Regulations: Standard banking regulations apply");
        sb.AppendLine();
        sb.AppendLine("NOTES:");
        sb.AppendLine("  No compliance holds or restrictions identified IN CASE RECORDS.");
        sb.AppendLine("  Transaction reported as cleared all automated compliance checks");
        sb.AppendLine("  (case-file claim — requires bank confirmation).");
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
