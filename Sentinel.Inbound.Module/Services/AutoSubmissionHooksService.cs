using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Storage.Blobs;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Graph;
using Sentinel.Inbound.Module.Config;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Data.Entities;
using Sentinel.Inbound.Module.Models;

namespace Sentinel.Inbound.Module.Services;

/// <summary>
/// Auto-Submission Hooks Service.
/// Prepares and optionally submits regulator briefings with kill-switch safety.
/// 
/// DEFAULT BEHAVIOR: PREPARE ONLY (no external sending)
/// OPTIONAL BEHAVIOR (CONFIG-GATED): Auto-submit enabled ONLY if Sentinel_AutoSubmit_Enabled == true
/// 
/// Kill-switch: Sentinel_AutoSubmit_Enabled must be read on every attempt (no caching)
/// </summary>
public interface IAutoSubmissionHooksService
{
    Task<SubmissionKitResult> PrepareSubmissionKitAsync(long incidentId, string bankBrand);
    Task<SubmissionKitResult> AcknowledgeSubmissionAsync(long incidentId, string bankBrand, string acknowledgedBy);
    Task<SubmissionKitResult> SubmitAsync(long incidentId, string bankBrand);
    Task<List<SentinelSubmissionEntity>> GetSubmissionsAsync(long incidentId);
    Task<byte[]> GetSubmissionKitZipAsync(long incidentId, string bankBrand);
    Task<string> GetDraftEmailAsync(long incidentId, string bankBrand);
    Task<HashManifest> GetHashManifestAsync(long incidentId, string bankBrand);
    Task<bool> IsAutoSubmitEnabledAsync();
    Task<bool> RequiresHumanAckAsync();
}

public class SubmissionKitResult
{
    public bool Success { get; set; }
    public string? SubmissionId { get; set; }
    public string? BankBrand { get; set; }
    public string? Mode { get; set; }
    public string? Status { get; set; }
    public string? KitBlobUri { get; set; }
    public string? DraftEmailBlobUri { get; set; }
    public bool RequiresHumanAck { get; set; }
    public DateTime? PreparedAtUtc { get; set; }
    public DateTime? SubmittedAtUtc { get; set; }
    public string? SentMessageId { get; set; }
    public string? ErrorMessage { get; set; }
}

public class AutoSubmissionHooksService : IAutoSubmissionHooksService
{
    private readonly ILogger<AutoSubmissionHooksService> _logger;
    private readonly SentinelInboundDbContext _dbContext;
    private readonly ISentinelConfigService _configService;
    private readonly IRegulatorBriefingGenerator _briefingGenerator;
    private readonly IEvidencePackGenerator _evidencePackGenerator;
    private readonly IHttpClientFactory? _httpClientFactory;

    public AutoSubmissionHooksService(
        ILogger<AutoSubmissionHooksService> logger,
        SentinelInboundDbContext dbContext,
        ISentinelConfigService configService,
        IRegulatorBriefingGenerator briefingGenerator,
        IEvidencePackGenerator evidencePackGenerator,
        IHttpClientFactory? httpClientFactory = null)
    {
        _logger = logger;
        _dbContext = dbContext;
        _configService = configService;
        _briefingGenerator = briefingGenerator;
        _evidencePackGenerator = evidencePackGenerator;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<SubmissionKitResult> PrepareSubmissionKitAsync(long incidentId, string bankBrand)
    {
        _logger.LogInformation(
            "Preparing submission kit: IncidentId={IncidentId}, Bank={Bank}",
            incidentId, bankBrand);

        try
        {
            var incident = await _dbContext.Incidents
                .Include(i => i.Evidence)
                .Include(i => i.RegulatorBriefings)
                .FirstOrDefaultAsync(i => i.Id == incidentId);

            if (incident == null)
            {
                return new SubmissionKitResult
                {
                    Success = false,
                    ErrorMessage = $"Incident {incidentId} not found"
                };
            }

            var existingSubmission = await _dbContext.Submissions
                .FirstOrDefaultAsync(s => s.IncidentId == incidentId && s.BankBrand == bankBrand);

            if (existingSubmission != null && existingSubmission.Status != SubmissionStatus.Failed)
            {
                return new SubmissionKitResult
                {
                    Success = true,
                    SubmissionId = existingSubmission.SubmissionId,
                    BankBrand = bankBrand,
                    Mode = existingSubmission.Mode,
                    Status = existingSubmission.Status,
                    KitBlobUri = existingSubmission.KitBlobUri,
                    DraftEmailBlobUri = existingSubmission.DraftEmailBlobUri,
                    RequiresHumanAck = existingSubmission.RequiresHumanAck,
                    PreparedAtUtc = existingSubmission.PreparedAtUtc
                };
            }

            var briefingResult = await _briefingGenerator.GenerateBriefingAsync(incidentId, bankBrand);
            if (!briefingResult.Success)
            {
                return new SubmissionKitResult
                {
                    Success = false,
                    ErrorMessage = $"Failed to generate briefing: {briefingResult.ErrorMessage}"
                };
            }

            var evidencePackResult = await _evidencePackGenerator.GenerateEvidencePackAsync(incidentId);
            if (!evidencePackResult.Success)
            {
                return new SubmissionKitResult
                {
                    Success = false,
                    ErrorMessage = $"Failed to generate evidence pack: {evidencePackResult.ErrorMessage}"
                };
            }

            var config = await _configService.LoadConfigAsync();
            var regulatorTarget = await _briefingGenerator.GetRegulatorTargetAsync(bankBrand);

            var briefingPdf = await _briefingGenerator.GetBriefingPdfAsync(incidentId, bankBrand);
            var briefingJson = await _briefingGenerator.GetBriefingJsonAsync(incidentId, bankBrand);
            var evidencePackJson = await _evidencePackGenerator.GenerateEvidencePackJsonAsync(incidentId);
            var evidencePackPdf = await _evidencePackGenerator.GenerateEvidencePackPdfAsync(incidentId);

            var draftEmail = GenerateDraftEmail(incident, bankBrand, regulatorTarget);
            var internalEmail = GenerateInternalEmail(incident, bankBrand, config);

            var hashManifest = BuildHashManifest(
                incident, bankBrand, briefingPdf, briefingJson,
                evidencePackJson, evidencePackPdf, draftEmail);

            var submissionMetadata = new SubmissionKitMetadata
            {
                IncidentId = incidentId,
                BankBrand = bankBrand,
                RegulatorName = regulatorTarget.RegulatorName,
                SubmissionMode = config.Submission.AutoSubmitMode,
                PreparedAtUtc = DateTime.UtcNow,
                RequiresHumanAck = config.Submission.RequireHumanAck,
                Attachments = hashManifest.Files.Select(f => new SubmissionAttachment
                {
                    FileName = f.FileName,
                    Sha256 = f.Sha256,
                    ContentType = GetContentType(f.FileName)
                }).ToList()
            };

            string? kitBlobUri = null;
            string? draftEmailBlobUri = null;

            if (!string.IsNullOrEmpty(config.StorageConnectionString))
            {
                var blobServiceClient = new BlobServiceClient(config.StorageConnectionString);
                var containerClient = blobServiceClient.GetBlobContainerClient(config.StorageContainerName);
                await containerClient.CreateIfNotExistsAsync();

                var timestamp = DateTime.UtcNow.ToString("yyyyMMdd");
                var kitZip = CreateSubmissionKitZip(
                    incident, bankBrand, timestamp,
                    briefingPdf, briefingJson, evidencePackJson, evidencePackPdf,
                    draftEmail, internalEmail, hashManifest, submissionMetadata);

                var kitBlobName = $"{incidentId}/{bankBrand}/SUBMISSION_KIT_{bankBrand}_{incident.KoreId}_{timestamp}.zip";
                var kitBlobClient = containerClient.GetBlobClient(kitBlobName);
                await kitBlobClient.UploadAsync(new BinaryData(kitZip), overwrite: true);
                kitBlobUri = kitBlobClient.Uri.ToString();

                var emailBlobName = $"{incidentId}/{bankBrand}/DRAFT_EMAIL_{bankBrand}_{incident.KoreId}.eml";
                var emailBlobClient = containerClient.GetBlobClient(emailBlobName);
                await emailBlobClient.UploadAsync(new BinaryData(draftEmail), overwrite: true);
                draftEmailBlobUri = emailBlobClient.Uri.ToString();
            }

            var submission = new SentinelSubmissionEntity
            {
                SubmissionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                IncidentId = incidentId,
                BankBrand = bankBrand,
                Mode = config.Submission.AutoSubmitMode,
                Status = SubmissionStatus.Prepared,
                RequiresHumanAck = config.Submission.RequireHumanAck,
                PreparedAtUtc = DateTime.UtcNow,
                KitBlobUri = kitBlobUri,
                KitSha256 = hashManifest.ChainHeadHash,
                DraftEmailBlobUri = draftEmailBlobUri,
                DraftEmailSha256 = ComputeSha256Hash(draftEmail),
                EmailTo = regulatorTarget.EmailTo,
                EmailCc = regulatorTarget.EmailCc
            };

            _dbContext.Submissions.Add(submission);

            var evidence = new SentinelInboundEvidenceEntity
            {
                EvidenceId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                IncidentId = incidentId,
                EvidenceType = $"SUBMISSION_KIT_PREPARED_{bankBrand}",
                Description = $"Submission kit prepared for {bankBrand}",
                ContentHash = submission.KitSha256,
                PreviousHash = incident.EvidenceChainHeadHash,
                ChainPosition = GetNextChainPosition(incidentId),
                BlobUri = kitBlobUri,
                CollectedAtUtc = DateTime.UtcNow,
                CollectedBy = "SYSTEM"
            };

            _dbContext.Evidence.Add(evidence);

            incident.UpdatedAtUtc = DateTime.UtcNow;

            await _dbContext.SaveChangesAsync();

            _logger.LogInformation(
                "Submission kit prepared: SubmissionId={SubmissionId}, Bank={Bank}, Mode={Mode}",
                submission.SubmissionId, bankBrand, submission.Mode);

            return new SubmissionKitResult
            {
                Success = true,
                SubmissionId = submission.SubmissionId,
                BankBrand = bankBrand,
                Mode = submission.Mode,
                Status = submission.Status,
                KitBlobUri = kitBlobUri,
                DraftEmailBlobUri = draftEmailBlobUri,
                RequiresHumanAck = submission.RequiresHumanAck,
                PreparedAtUtc = submission.PreparedAtUtc
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to prepare submission kit for incident {IncidentId}", incidentId);
            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<SubmissionKitResult> AcknowledgeSubmissionAsync(long incidentId, string bankBrand, string acknowledgedBy)
    {
        var submission = await _dbContext.Submissions
            .FirstOrDefaultAsync(s => s.IncidentId == incidentId && s.BankBrand == bankBrand);

        if (submission == null)
        {
            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = "Submission not found"
            };
        }

        submission.Status = SubmissionStatus.AwaitingAck;
        submission.HumanAckAtUtc = DateTime.UtcNow;
        submission.HumanAckBy = acknowledgedBy;

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Submission acknowledged: SubmissionId={SubmissionId}, AcknowledgedBy={AcknowledgedBy}",
            submission.SubmissionId, acknowledgedBy);

        return new SubmissionKitResult
        {
            Success = true,
            SubmissionId = submission.SubmissionId,
            BankBrand = bankBrand,
            Status = submission.Status
        };
    }

    public async Task<SubmissionKitResult> SubmitAsync(long incidentId, string bankBrand)
    {
        _logger.LogInformation(
            "Attempting submission: IncidentId={IncidentId}, Bank={Bank}",
            incidentId, bankBrand);

        var isEnabled = await IsAutoSubmitEnabledAsync();
        if (!isEnabled)
        {
            _logger.LogWarning("Auto-submit is disabled. Submission blocked.");
            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = "Auto-submit is disabled (Sentinel_AutoSubmit_Enabled = false)"
            };
        }

        var submission = await _dbContext.Submissions
            .FirstOrDefaultAsync(s => s.IncidentId == incidentId && s.BankBrand == bankBrand);

        if (submission == null)
        {
            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = "Submission not found. Call prepare first."
            };
        }

        var requiresAck = await RequiresHumanAckAsync();
        if (requiresAck && submission.HumanAckAtUtc == null)
        {
            _logger.LogWarning("Human acknowledgement required but not received.");
            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = "Human acknowledgement required. Call /ack first."
            };
        }

        var config = await _configService.LoadConfigAsync();

        try
        {
            switch (config.Submission.AutoSubmitMode)
            {
                case SubmissionMode.SendEmail:
                    return await SendEmailAsync(submission, config);

                case SubmissionMode.SendWebhook:
                    return await SendWebhookAsync(submission, config);

                case SubmissionMode.CreateTicket:
                    return await CreateTicketAsync(submission, config);

                case SubmissionMode.PrepareOnly:
                default:
                    return new SubmissionKitResult
                    {
                        Success = false,
                        ErrorMessage = "Mode is PREPARE_ONLY. No submission performed."
                    };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Submission failed for incident {IncidentId}", incidentId);

            submission.Status = SubmissionStatus.Failed;
            submission.LastError = ex.Message;
            await _dbContext.SaveChangesAsync();

            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<List<SentinelSubmissionEntity>> GetSubmissionsAsync(long incidentId)
    {
        return await _dbContext.Submissions
            .Where(s => s.IncidentId == incidentId)
            .OrderByDescending(s => s.PreparedAtUtc)
            .ToListAsync();
    }

    public async Task<byte[]> GetSubmissionKitZipAsync(long incidentId, string bankBrand)
    {
        var submission = await _dbContext.Submissions
            .FirstOrDefaultAsync(s => s.IncidentId == incidentId && s.BankBrand == bankBrand);

        if (submission?.KitBlobUri == null)
        {
            var result = await PrepareSubmissionKitAsync(incidentId, bankBrand);
            if (!result.Success)
            {
                throw new InvalidOperationException(result.ErrorMessage);
            }

            submission = await _dbContext.Submissions
                .FirstOrDefaultAsync(s => s.IncidentId == incidentId && s.BankBrand == bankBrand);
        }

        if (submission?.KitBlobUri != null)
        {
            var blobClient = new BlobClient(new Uri(submission.KitBlobUri), new DefaultAzureCredential());
            var response = await blobClient.DownloadContentAsync();
            return response.Value.Content.ToArray();
        }

        throw new InvalidOperationException("Submission kit not available"); // Production: operation guard
    }

    public async Task<string> GetDraftEmailAsync(long incidentId, string bankBrand)
    {
        var submission = await _dbContext.Submissions
            .FirstOrDefaultAsync(s => s.IncidentId == incidentId && s.BankBrand == bankBrand);

        if (submission?.DraftEmailBlobUri != null)
        {
            var blobClient = new BlobClient(new Uri(submission.DraftEmailBlobUri), new DefaultAzureCredential());
            var response = await blobClient.DownloadContentAsync();
            return response.Value.Content.ToString();
        }

        var incident = await _dbContext.Incidents.FindAsync(incidentId);
        if (incident == null)
        {
            throw new InvalidOperationException($"Incident {incidentId} not found");
        }

        var regulatorTarget = await _briefingGenerator.GetRegulatorTargetAsync(bankBrand);
        return GenerateDraftEmail(incident, bankBrand, regulatorTarget);
    }

    public async Task<HashManifest> GetHashManifestAsync(long incidentId, string bankBrand)
    {
        var incident = await _dbContext.Incidents
            .Include(i => i.Evidence)
            .FirstOrDefaultAsync(i => i.Id == incidentId);

        if (incident == null)
        {
            throw new InvalidOperationException($"Incident {incidentId} not found");
        }

        var briefingPdf = await _briefingGenerator.GetBriefingPdfAsync(incidentId, bankBrand);
        var briefingJson = await _briefingGenerator.GetBriefingJsonAsync(incidentId, bankBrand);
        var evidencePackJson = await _evidencePackGenerator.GenerateEvidencePackJsonAsync(incidentId);
        var evidencePackPdf = await _evidencePackGenerator.GenerateEvidencePackPdfAsync(incidentId);
        var regulatorTarget = await _briefingGenerator.GetRegulatorTargetAsync(bankBrand);
        var draftEmail = GenerateDraftEmail(incident, bankBrand, regulatorTarget);

        return BuildHashManifest(incident, bankBrand, briefingPdf, briefingJson,
            evidencePackJson, evidencePackPdf, draftEmail);
    }

    public async Task<bool> IsAutoSubmitEnabledAsync()
    {
        try
        {
            var enabledValue = await _configService.GetSecretAsync("Sentinel_AutoSubmit_Enabled");
            return bool.TryParse(enabledValue, out var enabled) && enabled;
        }
        catch
        {
            return false;
        }
    }

    public async Task<bool> RequiresHumanAckAsync()
    {
        try
        {
            var requireAckValue = await _configService.GetSecretAsync("Sentinel_AutoSubmit_RequireHumanAck");
            return !bool.TryParse(requireAckValue, out var requireAck) || requireAck;
        }
        catch
        {
            return true;
        }
    }

    private string GenerateDraftEmail(
        SentinelInboundIncidentEntity incident,
        string bankBrand,
        RegulatorTarget regulatorTarget)
    {
        var subject = $"Regulator Briefing – Settlement Confirmed, Funds Not Posted – {bankBrand} – {incident.KoreId}";

        var body = new StringBuilder();
        body.AppendLine("Dear Sir/Madam,");
        body.AppendLine();
        body.AppendLine("Please find attached a regulator briefing regarding the following matter:");
        body.AppendLine();
        body.AppendLine("=== IDENTIFICATION ===");
        body.AppendLine($"KoreID: {incident.KoreId}");
        body.AppendLine($"UETR: {incident.Uetr ?? "N/A"}");
        body.AppendLine($"TRN: {incident.Trn ?? "N/A"}");
        body.AppendLine($"Amount: {incident.Currency} {incident.Amount:N2}");
        body.AppendLine();
        body.AppendLine("=== CONDITION ===");
        body.AppendLine("Settlement into the receiving bank was confirmed.");
        body.AppendLine("Funds were neither posted to the customer ledger,");
        body.AppendLine("nor formally rejected, nor frozen under a served legal notice");
        body.AppendLine("within the bank's own operational SLA.");
        body.AppendLine();
        body.AppendLine("=== ATTACHMENTS ===");
        body.AppendLine("1. Regulator Briefing (PDF)");
        body.AppendLine("2. Hash Manifest (JSON)");
        body.AppendLine("3. Evidence Pack (PDF) - Optional");
        body.AppendLine();
        body.AppendLine("=== EVIDENCE INTEGRITY ===");
        body.AppendLine($"Evidence Chain Head Hash: {incident.EvidenceChainHeadHash ?? "N/A"}");
        body.AppendLine("All events, narratives, and escalations are time-stamped,");
        body.AppendLine("hashed, and preserved without modification.");
        body.AppendLine();
        body.AppendLine("We respectfully request acknowledgement of receipt.");
        body.AppendLine();
        body.AppendLine("Regards,");
        body.AppendLine("KoreNet Sentinel System");

        var eml = new StringBuilder();
        eml.AppendLine($"From: ops@korenet.cloud");
        eml.AppendLine($"To: {regulatorTarget.EmailTo ?? "regulator@example.com"}");
        if (!string.IsNullOrEmpty(regulatorTarget.EmailCc))
        {
            eml.AppendLine($"Cc: {regulatorTarget.EmailCc}");
        }
        eml.AppendLine($"Subject: {subject}");
        eml.AppendLine("MIME-Version: 1.0");
        eml.AppendLine("Content-Type: text/plain; charset=utf-8");
        eml.AppendLine();
        eml.AppendLine(body.ToString());

        return eml.ToString();
    }

    private string GenerateInternalEmail(
        SentinelInboundIncidentEntity incident,
        string bankBrand,
        SentinelInboundConfig config)
    {
        var subject = $"SENTINEL ESCALATION – Non-Posted Inbound Funds – {bankBrand} – {incident.KoreId}";

        var body = new StringBuilder();
        body.AppendLine("=== SENTINEL INTERNAL ESCALATION ===");
        body.AppendLine();
        body.AppendLine($"Incident ID: {incident.IncidentId}");
        body.AppendLine($"KoreID: {incident.KoreId}");
        body.AppendLine($"Bank: {bankBrand}");
        body.AppendLine($"Amount: {incident.Currency} {incident.Amount:N2}");
        body.AppendLine();
        body.AppendLine("=== VIOLATION SUMMARY ===");
        body.AppendLine($"Settlement Confirmed: {incident.SettlementConfirmedAtUtc?.ToString("O") ?? "N/A"}");
        body.AppendLine($"SLA Due: {incident.SlaDueAtUtc?.ToString("O") ?? "N/A"}");
        body.AppendLine($"Violation Detected: {incident.ViolationDetectedAtUtc?.ToString("O") ?? "N/A"}");
        body.AppendLine();
        body.AppendLine("=== NARRATIVE CHANGES ===");
        body.AppendLine($"Total Changes: {incident.NarrativeChangeCount}");
        body.AppendLine($"Contradictions: {incident.ContradictionCount}");
        body.AppendLine();
        body.AppendLine("Submission kit has been prepared and is ready for review.");
        body.AppendLine();
        body.AppendLine("---");
        body.AppendLine("KoreNet Sentinel - Automated Escalation System");

        var eml = new StringBuilder();
        eml.AppendLine($"From: ops@korenet.cloud");
        eml.AppendLine($"To: {config.Submission.InternalOpsEmailTo ?? "ops@korenet.cloud"}");
        eml.AppendLine($"Cc: {config.Submission.InternalComplianceEmailTo ?? "compliance@korenet.cloud"}");
        eml.AppendLine($"Subject: {subject}");
        eml.AppendLine("MIME-Version: 1.0");
        eml.AppendLine("Content-Type: text/plain; charset=utf-8");
        eml.AppendLine();
        eml.AppendLine(body.ToString());

        return eml.ToString();
    }

    private HashManifest BuildHashManifest(
        SentinelInboundIncidentEntity incident,
        string bankBrand,
        byte[] briefingPdf,
        string briefingJson,
        string evidencePackJson,
        byte[] evidencePackPdf,
        string draftEmail)
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMdd");
        var files = new List<HashManifestEntry>
        {
            new()
            {
                FileName = $"REGULATOR_BRIEFING_{bankBrand}_{incident.KoreId}_{timestamp}.pdf",
                Sha256 = ComputeSha256Hash(briefingPdf),
                GeneratedAtUtc = DateTime.UtcNow
            },
            new()
            {
                FileName = $"REGULATOR_BRIEFING_{bankBrand}_{incident.KoreId}.json",
                Sha256 = ComputeSha256Hash(briefingJson),
                GeneratedAtUtc = DateTime.UtcNow
            },
            new()
            {
                FileName = $"EVIDENCE_PACK_{incident.KoreId}.json",
                Sha256 = ComputeSha256Hash(evidencePackJson),
                GeneratedAtUtc = DateTime.UtcNow
            },
            new()
            {
                FileName = $"EVIDENCE_PACK_{incident.KoreId}.pdf",
                Sha256 = ComputeSha256Hash(evidencePackPdf),
                GeneratedAtUtc = DateTime.UtcNow
            },
            new()
            {
                FileName = $"DRAFT_EMAIL_{bankBrand}_{incident.KoreId}.eml",
                Sha256 = ComputeSha256Hash(draftEmail),
                GeneratedAtUtc = DateTime.UtcNow
            }
        };

        var allHashes = string.Join("|", files.Select(f => f.Sha256));
        var chainHeadHash = ComputeSha256Hash(allHashes);

        return new HashManifest
        {
            ManifestId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            GeneratedAtUtc = DateTime.UtcNow,
            ChainHeadHash = chainHeadHash,
            Files = files
        };
    }

    private byte[] CreateSubmissionKitZip(
        SentinelInboundIncidentEntity incident,
        string bankBrand,
        string timestamp,
        byte[] briefingPdf,
        string briefingJson,
        string evidencePackJson,
        byte[] evidencePackPdf,
        string draftEmail,
        string internalEmail,
        HashManifest hashManifest,
        SubmissionKitMetadata metadata)
    {
        using var memoryStream = new MemoryStream();
        using (var archive = new ZipArchive(memoryStream, ZipArchiveMode.Create, true))
        {
            AddEntry(archive, $"REGULATOR_BRIEFING_{bankBrand}_{incident.KoreId}_{timestamp}.pdf", briefingPdf);
            AddEntry(archive, $"REGULATOR_BRIEFING_{bankBrand}_{incident.KoreId}.json", briefingJson);
            AddEntry(archive, $"EVIDENCE_PACK_{incident.KoreId}.json", evidencePackJson);
            AddEntry(archive, $"EVIDENCE_PACK_{incident.KoreId}.pdf", evidencePackPdf);
            AddEntry(archive, $"DRAFT_EMAIL_REGULATOR_{bankBrand}_{incident.KoreId}.eml", draftEmail);
            AddEntry(archive, $"DRAFT_EMAIL_REGULATOR_{bankBrand}_{incident.KoreId}.txt", ExtractEmailBody(draftEmail));
            AddEntry(archive, $"DRAFT_EMAIL_INTERNAL_{bankBrand}_{incident.KoreId}.eml", internalEmail);
            AddEntry(archive, $"DRAFT_EMAIL_INTERNAL_{bankBrand}_{incident.KoreId}.txt", ExtractEmailBody(internalEmail));
            AddEntry(archive, $"HASH_MANIFEST_{bankBrand}_{incident.KoreId}.json",
                JsonSerializer.Serialize(hashManifest, new JsonSerializerOptions { WriteIndented = true }));
            AddEntry(archive, $"SUBMISSION_METADATA_{bankBrand}_{incident.KoreId}.json",
                JsonSerializer.Serialize(metadata, new JsonSerializerOptions { WriteIndented = true }));
        }

        return memoryStream.ToArray();
    }

    private void AddEntry(ZipArchive archive, string entryName, byte[] content)
    {
        var entry = archive.CreateEntry(entryName);
        using var entryStream = entry.Open();
        entryStream.Write(content, 0, content.Length);
    }

    private void AddEntry(ZipArchive archive, string entryName, string content)
    {
        var entry = archive.CreateEntry(entryName);
        using var entryStream = entry.Open();
        using var writer = new StreamWriter(entryStream);
        writer.Write(content);
    }

    private string ExtractEmailBody(string eml)
    {
        var lines = eml.Split('\n');
        var bodyStarted = false;
        var body = new StringBuilder();

        foreach (var line in lines)
        {
            if (bodyStarted)
            {
                body.AppendLine(line);
            }
            else if (string.IsNullOrWhiteSpace(line))
            {
                bodyStarted = true;
            }
        }

        return body.ToString();
    }

    private async Task<SubmissionKitResult> SendEmailAsync(SentinelSubmissionEntity submission, SentinelInboundConfig config)
    {
        _logger.LogInformation("Sending email for submission {SubmissionId}", submission.SubmissionId);

        var credential = new ClientSecretCredential(
            config.Email.TenantId,
            config.Email.ClientId,
            config.Email.ClientSecret);

        var graphClient = new GraphServiceClient(credential);

        var message = new Microsoft.Graph.Models.Message
        {
            Subject = $"Regulator Briefing – {submission.BankBrand} – Incident {submission.IncidentId}",
            Body = new Microsoft.Graph.Models.ItemBody
            {
                ContentType = Microsoft.Graph.Models.BodyType.Text,
                Content = "Please see attached regulator briefing and evidence pack."
            },
            ToRecipients = new List<Microsoft.Graph.Models.Recipient>
            {
                new() { EmailAddress = new Microsoft.Graph.Models.EmailAddress { Address = submission.EmailTo } }
            }
        };

        if (!string.IsNullOrEmpty(submission.EmailCc))
        {
            message.CcRecipients = submission.EmailCc.Split(';')
                .Select(email => new Microsoft.Graph.Models.Recipient
                {
                    EmailAddress = new Microsoft.Graph.Models.EmailAddress { Address = email.Trim() }
                }).ToList();
        }

        await graphClient.Users[config.Email.FromAddress].SendMail.PostAsync(
            new Microsoft.Graph.Users.Item.SendMail.SendMailPostRequestBody
            {
                Message = message,
                SaveToSentItems = true
            });

        submission.Status = SubmissionStatus.Submitted;
        submission.SubmittedAtUtc = DateTime.UtcNow;
        submission.SentMessageId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Email sent for submission {SubmissionId}", submission.SubmissionId);

        return new SubmissionKitResult
        {
            Success = true,
            SubmissionId = submission.SubmissionId,
            BankBrand = submission.BankBrand,
            Status = submission.Status,
            SubmittedAtUtc = submission.SubmittedAtUtc,
            SentMessageId = submission.SentMessageId
        };
    }

    private async Task<SubmissionKitResult> SendWebhookAsync(SentinelSubmissionEntity submission, SentinelInboundConfig config)
    {
        _logger.LogInformation("Sending webhook for submission {SubmissionId}", submission.SubmissionId);

        var regulatorTarget = await _briefingGenerator.GetRegulatorTargetAsync(submission.BankBrand);
        if (string.IsNullOrEmpty(regulatorTarget.WebhookUrl))
        {
            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = "Webhook URL not configured for this bank"
            };
        }

        var payload = new
        {
            submissionId = submission.SubmissionId,
            incidentId = submission.IncidentId,
            bankBrand = submission.BankBrand,
            kitBlobUri = submission.KitBlobUri,
            kitSha256 = submission.KitSha256,
            preparedAtUtc = submission.PreparedAtUtc,
            submittedAtUtc = DateTime.UtcNow
        };

        var httpClient = _httpClientFactory?.CreateClient() ?? new HttpClient();
        var response = await httpClient.PostAsJsonAsync(regulatorTarget.WebhookUrl, payload);

        submission.WebhookResponseJson = await response.Content.ReadAsStringAsync();
        submission.Status = response.IsSuccessStatusCode ? SubmissionStatus.Submitted : SubmissionStatus.Failed;
        submission.SubmittedAtUtc = DateTime.UtcNow;

        if (!response.IsSuccessStatusCode)
        {
            submission.LastError = $"Webhook returned {response.StatusCode}";
        }

        await _dbContext.SaveChangesAsync();

        return new SubmissionKitResult
        {
            Success = response.IsSuccessStatusCode,
            SubmissionId = submission.SubmissionId,
            BankBrand = submission.BankBrand,
            Status = submission.Status,
            SubmittedAtUtc = submission.SubmittedAtUtc,
            ErrorMessage = submission.LastError
        };
    }

    private async Task<SubmissionKitResult> CreateTicketAsync(SentinelSubmissionEntity submission, SentinelInboundConfig config)
    {
        _logger.LogInformation("Creating ticket for submission {SubmissionId}", submission.SubmissionId);

        var regulatorTarget = await _briefingGenerator.GetRegulatorTargetAsync(submission.BankBrand);
        if (string.IsNullOrEmpty(regulatorTarget.TicketUrl))
        {
            return new SubmissionKitResult
            {
                Success = false,
                ErrorMessage = "Ticket URL not configured for this bank"
            };
        }

        var payload = new
        {
            summary = $"Regulator Briefing – {submission.BankBrand} – Incident {submission.IncidentId}",
            description = $"Submission kit prepared for incident {submission.IncidentId}. Kit URL: {submission.KitBlobUri}",
            priority = "High",
            labels = new[] { "sentinel", "regulator-briefing", submission.BankBrand.ToLowerInvariant() }
        };

        var httpClient = _httpClientFactory?.CreateClient() ?? new HttpClient();
        var response = await httpClient.PostAsJsonAsync(regulatorTarget.TicketUrl, payload);

        var responseContent = await response.Content.ReadAsStringAsync();

        if (response.IsSuccessStatusCode)
        {
            try
            {
                var ticketResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                submission.TicketId = ticketResponse.TryGetProperty("id", out var idProp)
                    ? idProp.GetString()
                    : ticketResponse.TryGetProperty("key", out var keyProp)
                        ? keyProp.GetString()
                        : new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
            }
            catch
            {
                submission.TicketId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
            }
        }

        submission.Status = response.IsSuccessStatusCode ? SubmissionStatus.Submitted : SubmissionStatus.Failed;
        submission.SubmittedAtUtc = DateTime.UtcNow;

        if (!response.IsSuccessStatusCode)
        {
            submission.LastError = $"Ticket creation returned {response.StatusCode}";
        }

        await _dbContext.SaveChangesAsync();

        return new SubmissionKitResult
        {
            Success = response.IsSuccessStatusCode,
            SubmissionId = submission.SubmissionId,
            BankBrand = submission.BankBrand,
            Status = submission.Status,
            SubmittedAtUtc = submission.SubmittedAtUtc,
            ErrorMessage = submission.LastError
        };
    }

    private int GetNextChainPosition(long incidentId)
    {
        var maxPosition = _dbContext.Evidence
            .Where(e => e.IncidentId == incidentId)
            .Max(e => (int?)e.ChainPosition) ?? 0;

        return maxPosition + 1;
    }

    private static string GetContentType(string fileName)
    {
        var extension = Path.GetExtension(fileName).ToLowerInvariant();
        return extension switch
        {
            ".pdf" => "application/pdf",
            ".json" => "application/json",
            ".eml" => "message/rfc822",
            ".txt" => "text/plain",
            ".zip" => "application/zip",
            _ => "application/octet-stream"
        };
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string ComputeSha256Hash(byte[] data)
    {
        var bytes = SHA256.HashData(data);
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
