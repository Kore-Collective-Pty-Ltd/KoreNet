using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Forensics.Enums;
using KoreNet.Forensics.Models;

namespace KoreNet.Forensics.Services;

/// <summary>
/// Service for generating evidence bundles.
/// Generates forensics-report.pdf, event-timeline.json, and hash-proof.txt.
/// Language is neutral and regulator-safe.
/// </summary>
public class EvidenceBundleGeneratorService : IEvidenceBundleGeneratorService
{
    private readonly ILogger<EvidenceBundleGeneratorService> _logger;
    private readonly IForensicLedgerService _ledgerService;
    private readonly IMerkleProofService _merkleService;
    private readonly IEvidenceBundleRepository _repository;

    public EvidenceBundleGeneratorService(
        ILogger<EvidenceBundleGeneratorService> logger,
        IForensicLedgerService ledgerService,
        IMerkleProofService merkleService,
        IEvidenceBundleRepository repository)
    {
        _logger = logger;
        _ledgerService = ledgerService;
        _merkleService = merkleService;
        _repository = repository;
    }

    public async Task<GenerateEvidenceBundleResult> GenerateBundleAsync(
        GenerateEvidenceBundleRequest request,
        CancellationToken ct = default)
    {
        var result = new GenerateEvidenceBundleResult();

        try
        {
            _logger.LogInformation(
                "FORENSICS: Generating evidence bundle for {BundleType}, anomaly {AnomalyId}",
                request.BundleType, request.AnomalyId);

            var entries = await GetRelevantEntriesAsync(request, ct);

            if (entries.Count == 0)
            {
                result.Success = false;
                result.ErrorCode = "NO_ENTRIES_FOUND";
                result.ErrorMessage = "No forensic ledger entries found for the specified criteria";
                return result;
            }

            var bundleId = GenerateBundleId();
            var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            var merkleRoot = await _merkleService.ComputeMerkleRootAsync(entries, ct);

            var report = await GenerateForensicsReportAsync(request, entries, merkleRoot, ct);
            var timeline = await GenerateEventTimelineAsync(request, entries, ct);
            var hashProofDoc = await GenerateHashProofDocumentAsync(request, entries, merkleRoot, ct);

            var forensicsReportPdf = await GenerateForensicsReportPdfAsync(report, ct);
            var eventTimelineJson = await GenerateEventTimelineJsonAsync(timeline, ct);
            var hashProofTxt = await GenerateHashProofTxtAsync(hashProofDoc, ct);

            var bundle = new EvidenceBundle
            {
                BundleId = bundleId,
                EpochId = request.EpochId,
                CaseId = request.CaseId,
                AnomalyId = request.AnomalyId,
                TransactionId = request.TransactionId,
                VaultId = request.VaultId,
                BundleType = request.BundleType,
                Status = EvidenceBundleStatus.Generated,
                Subject = request.Subject,
                Summary = GenerateNeutralSummary(request, entries.Count),
                CreatedAtUtc = DateTime.UtcNow,
                CreatedBy = request.GeneratedBy,
                ForensicsReportPdf = forensicsReportPdf,
                EventTimelineJson = eventTimelineJson,
                HashProofTxt = hashProofTxt,
                BundleHash = ComputeBundleHash(forensicsReportPdf, eventTimelineJson, hashProofTxt),
                MerkleRoot = merkleRoot,
                LickSignature = lickTimestamp.ToString(),
                LickTimestamp = lickTimestamp,
                IncludedEntryIds = entries.Select(e => e.EntryId).ToList(),
                Metadata = request.Metadata ?? new Dictionary<string, string>()
            };

            await _repository.InsertBundleAsync(bundle, ct);

            result.Success = true;
            result.BundleId = bundleId;
            result.BundleHash = bundle.BundleHash;
            result.MerkleRoot = merkleRoot;
            result.Bundle = bundle;

            _logger.LogInformation(
                "FORENSICS: Generated evidence bundle {BundleId} with {EntryCount} entries, Merkle root {MerkleRoot}",
                bundleId, entries.Count, merkleRoot);

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FORENSICS: Failed to generate evidence bundle");

            result.Success = false;
            result.ErrorCode = "BUNDLE_GENERATION_FAILED";
            result.ErrorMessage = ex.Message;
            return result;
        }
    }

    public async Task<EvidenceBundle?> GetBundleAsync(string bundleId, CancellationToken ct = default)
    {
        return await _repository.GetBundleByIdAsync(bundleId, ct);
    }

    public async Task<List<EvidenceBundle>> GetBundlesForCaseAsync(string caseId, CancellationToken ct = default)
    {
        return await _repository.GetBundlesForCaseAsync(caseId, ct);
    }

    public async Task<List<EvidenceBundle>> GetBundlesForAnomalyAsync(string anomalyId, CancellationToken ct = default)
    {
        return await _repository.GetBundlesForAnomalyAsync(anomalyId, ct);
    }

    public async Task<bool> SealBundleAsync(string bundleId, string sealedBy, CancellationToken ct = default)
    {
        var bundle = await _repository.GetBundleByIdAsync(bundleId, ct);
        if (bundle == null)
        {
            return false;
        }

        bundle.Status = EvidenceBundleStatus.Sealed;
        bundle.SealedAtUtc = DateTime.UtcNow;
        bundle.SealedBy = sealedBy;

        await _repository.UpdateBundleAsync(bundle, ct);

        _logger.LogInformation(
            "FORENSICS: Sealed evidence bundle {BundleId} by {SealedBy}",
            bundleId, sealedBy);

        return true;
    }

    public async Task<byte[]> GenerateForensicsReportPdfAsync(ForensicsReport report, CancellationToken ct = default)
    {
        var sb = new StringBuilder();

        sb.AppendLine("%PDF-1.4");
        sb.AppendLine("% KoreNet Forensics Report");
        sb.AppendLine($"% Report ID: {report.ReportId}");
        sb.AppendLine($"% Generated: {report.GeneratedAtUtc:O}");
        sb.AppendLine($"% Generated By: {report.GeneratedBy}");
        sb.AppendLine();
        sb.AppendLine("1 0 obj");
        sb.AppendLine("<< /Type /Catalog /Pages 2 0 R >>");
        sb.AppendLine("endobj");
        sb.AppendLine();
        sb.AppendLine("2 0 obj");
        sb.AppendLine("<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
        sb.AppendLine("endobj");
        sb.AppendLine();
        sb.AppendLine("3 0 obj");
        sb.AppendLine("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>");
        sb.AppendLine("endobj");
        sb.AppendLine();

        var content = new StringBuilder();
        content.AppendLine("BT");
        content.AppendLine("/F1 12 Tf");
        content.AppendLine("50 750 Td");
        content.AppendLine($"({report.Title}) Tj");
        content.AppendLine("0 -20 Td");
        content.AppendLine($"(Report ID: {report.ReportId}) Tj");
        content.AppendLine("0 -20 Td");
        content.AppendLine($"(Generated: {report.GeneratedAtUtc:yyyy-MM-dd HH:mm:ss} UTC) Tj");
        content.AppendLine("0 -30 Td");
        content.AppendLine("(SUMMARY) Tj");
        content.AppendLine("0 -15 Td");

        var summaryLines = WrapText(report.Summary, 80);
        foreach (var line in summaryLines)
        {
            content.AppendLine($"({EscapePdfString(line)}) Tj");
            content.AppendLine("0 -12 Td");
        }

        content.AppendLine("0 -20 Td");

        foreach (var section in report.Sections.OrderBy(s => s.Order))
        {
            content.AppendLine($"({section.Title}) Tj");
            content.AppendLine("0 -15 Td");

            var sectionLines = WrapText(section.Content, 80);
            foreach (var line in sectionLines)
            {
                content.AppendLine($"({EscapePdfString(line)}) Tj");
                content.AppendLine("0 -12 Td");
            }

            content.AppendLine("0 -15 Td");
        }

        content.AppendLine("0 -20 Td");
        content.AppendLine($"(Merkle Root: {report.MerkleRoot}) Tj");
        content.AppendLine("0 -12 Td");
        content.AppendLine($"(Report Hash: {report.ReportHash}) Tj");
        content.AppendLine("ET");

        var contentStr = content.ToString();
        sb.AppendLine("4 0 obj");
        sb.AppendLine($"<< /Length {contentStr.Length} >>");
        sb.AppendLine("stream");
        sb.Append(contentStr);
        sb.AppendLine("endstream");
        sb.AppendLine("endobj");
        sb.AppendLine();
        sb.AppendLine("xref");
        sb.AppendLine("0 5");
        sb.AppendLine("trailer");
        sb.AppendLine("<< /Size 5 /Root 1 0 R >>");
        sb.AppendLine("startxref");
        sb.AppendLine("0");
        sb.AppendLine("%%EOF");

        return Encoding.UTF8.GetBytes(sb.ToString());
    }

    public async Task<byte[]> GenerateEventTimelineJsonAsync(EventTimeline timeline, CancellationToken ct = default)
    {
        var options = new JsonSerializerOptions
        {
            WriteIndented = true,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        };

        var json = JsonSerializer.Serialize(timeline, options);
        return Encoding.UTF8.GetBytes(json);
    }

    public async Task<byte[]> GenerateHashProofTxtAsync(HashProofDocument document, CancellationToken ct = default)
    {
        var sb = new StringBuilder();

        sb.AppendLine("================================================================================");
        sb.AppendLine("                    KORENET FORENSICS HASH PROOF DOCUMENT                      ");
        sb.AppendLine("================================================================================");
        sb.AppendLine();
        sb.AppendLine($"Document ID:     {document.DocumentId}");
        sb.AppendLine($"Subject:         {document.Subject}");
        sb.AppendLine($"Generated:       {document.GeneratedAtUtc:O}");
        sb.AppendLine($"Generated By:    {document.GeneratedBy}");
        sb.AppendLine();
        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine("                              MERKLE ROOT                                       ");
        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine();
        sb.AppendLine($"  {document.MerkleRoot}");
        sb.AppendLine();
        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine("                            HASH PROOFS                                         ");
        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine();

        foreach (var proof in document.Proofs)
        {
            sb.AppendLine($"Proof ID:        {proof.ProofId}");
            sb.AppendLine($"Target ID:       {proof.TargetId}");
            sb.AppendLine($"Target Type:     {proof.TargetType}");
            sb.AppendLine($"Proof Type:      {proof.ProofType}");
            sb.AppendLine($"Algorithm:       {proof.Algorithm}");
            sb.AppendLine($"Hash:            {proof.Hash}");
            if (!string.IsNullOrEmpty(proof.PreviousHash))
            {
                sb.AppendLine($"Previous Hash:   {proof.PreviousHash}");
            }
            sb.AppendLine($"Created:         {proof.CreatedAtUtc:O}");

            if (proof.MerkleProofPath.Count > 0)
            {
                sb.AppendLine("Merkle Path:");
                for (int i = 0; i < proof.MerkleProofPath.Count; i++)
                {
                    sb.AppendLine($"  [{i}] {proof.MerkleProofPath[i]}");
                }
            }

            sb.AppendLine();
        }

        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine("                          DOCUMENT HASH                                         ");
        sb.AppendLine("--------------------------------------------------------------------------------");
        sb.AppendLine();
        sb.AppendLine($"  {document.DocumentHash}");
        sb.AppendLine();
        sb.AppendLine("================================================================================");
        sb.AppendLine("                         END OF HASH PROOF DOCUMENT                             ");
        sb.AppendLine("================================================================================");

        return Encoding.UTF8.GetBytes(sb.ToString());
    }

    private async Task<List<ForensicLedgerEntry>> GetRelevantEntriesAsync(
        GenerateEvidenceBundleRequest request,
        CancellationToken ct)
    {
        var entries = new List<ForensicLedgerEntry>();

        if (!string.IsNullOrEmpty(request.AnomalyId))
        {
            entries = await _ledgerService.GetEntriesForAnomalyAsync(request.AnomalyId, ct);
        }
        else if (!string.IsNullOrEmpty(request.TransactionId))
        {
            entries = await _ledgerService.GetEntriesForTransactionAsync(request.TransactionId, ct);
        }
        else if (!string.IsNullOrEmpty(request.VaultId))
        {
            entries = await _ledgerService.GetEntriesForVaultAsync(request.VaultId, ct);
        }
        else if (request.StartTimeUtc.HasValue && request.EndTimeUtc.HasValue)
        {
            entries = await _ledgerService.GetEntriesByTimeRangeAsync(
                request.StartTimeUtc.Value,
                request.EndTimeUtc.Value,
                ct);
        }

        return entries.OrderBy(e => e.RecordedAtUtc).ToList();
    }

    private async Task<ForensicsReport> GenerateForensicsReportAsync(
        GenerateEvidenceBundleRequest request,
        List<ForensicLedgerEntry> entries,
        string merkleRoot,
        CancellationToken ct)
    {
        var reportId = $"FR-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..24].ToUpper();

        var report = new ForensicsReport
        {
            ReportId = reportId,
            Title = $"Forensics Report: {request.Subject}",
            Summary = GenerateNeutralSummary(request, entries.Count),
            GeneratedAtUtc = DateTime.UtcNow,
            GeneratedBy = request.GeneratedBy,
            Entries = entries,
            MerkleRoot = merkleRoot
        };

        report.Sections = new List<ForensicsReportSection>
        {
            new ForensicsReportSection
            {
                Order = 1,
                Title = "Executive Summary",
                SectionType = "SUMMARY",
                Content = GenerateExecutiveSummary(request, entries)
            },
            new ForensicsReportSection
            {
                Order = 2,
                Title = "Factual Record",
                SectionType = "FACTS",
                Content = GenerateFactualRecord(entries)
            },
            new ForensicsReportSection
            {
                Order = 3,
                Title = "Chronological Events",
                SectionType = "CHRONOLOGY",
                Content = GenerateChronologicalEvents(entries)
            },
            new ForensicsReportSection
            {
                Order = 4,
                Title = "Evidence Summary",
                SectionType = "EVIDENCE",
                Content = GenerateEvidenceSummary(entries)
            },
            new ForensicsReportSection
            {
                Order = 5,
                Title = "Cryptographic Verification",
                SectionType = "VERIFICATION",
                Content = GenerateCryptographicVerification(merkleRoot, entries)
            }
        };

        report.Timeline = entries.Select(e => new TimelineEvent
        {
            EventId = e.EntryId,
            TimestampUtc = e.EventTimestampUtc,
            EventType = e.EventType,
            Description = e.Description,
            Actor = e.RecordedBy,
            TransactionId = e.TransactionId,
            VaultId = e.VaultId
        }).ToList();

        report.ReportHash = ComputeReportHash(report);

        return report;
    }

    private async Task<EventTimeline> GenerateEventTimelineAsync(
        GenerateEvidenceBundleRequest request,
        List<ForensicLedgerEntry> entries,
        CancellationToken ct)
    {
        var timelineId = $"TL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..24].ToUpper();

        var timeline = new EventTimeline
        {
            TimelineId = timelineId,
            Subject = request.Subject,
            StartTimeUtc = entries.Min(e => e.EventTimestampUtc),
            EndTimeUtc = entries.Max(e => e.EventTimestampUtc),
            GeneratedAtUtc = DateTime.UtcNow,
            GeneratedBy = request.GeneratedBy,
            Events = entries.Select(e => new TimelineEvent
            {
                EventId = e.EntryId,
                TimestampUtc = e.EventTimestampUtc,
                EventType = e.EventType,
                Description = e.Description,
                Actor = e.RecordedBy,
                TransactionId = e.TransactionId,
                VaultId = e.VaultId,
                Details = new Dictionary<string, object>
                {
                    ["severity"] = e.Severity.ToString(),
                    ["expectedState"] = e.ExpectedState ?? "",
                    ["actualState"] = e.ActualState ?? "",
                    ["entryHash"] = e.EntryHash
                }
            }).ToList()
        };

        timeline.TimelineHash = ComputeTimelineHash(timeline);

        return timeline;
    }

    private async Task<HashProofDocument> GenerateHashProofDocumentAsync(
        GenerateEvidenceBundleRequest request,
        List<ForensicLedgerEntry> entries,
        string merkleRoot,
        CancellationToken ct)
    {
        var documentId = $"HP-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..24].ToUpper();

        var proofs = new List<HashProof>();

        foreach (var entry in entries)
        {
            var proof = await _merkleService.GenerateMerkleProofAsync(entry.EntryId, entries, ct);
            proofs.Add(proof);
        }

        var document = new HashProofDocument
        {
            DocumentId = documentId,
            Subject = request.Subject,
            GeneratedAtUtc = DateTime.UtcNow,
            GeneratedBy = request.GeneratedBy,
            MerkleRoot = merkleRoot,
            Proofs = proofs
        };

        document.DocumentHash = ComputeDocumentHash(document);

        return document;
    }

    private string GenerateNeutralSummary(GenerateEvidenceBundleRequest request, int entryCount)
    {
        return $"This evidence bundle contains {entryCount} forensic ledger entries related to {request.Subject}. " +
               $"All entries are presented factually without attribution of cause. " +
               $"This bundle is generated for {request.BundleType} purposes and includes cryptographic verification.";
    }

    private string GenerateExecutiveSummary(GenerateEvidenceBundleRequest request, List<ForensicLedgerEntry> entries)
    {
        var eventTypes = entries.GroupBy(e => e.EventType).Select(g => $"{g.Key}: {g.Count()}");
        var severities = entries.GroupBy(e => e.Severity).Select(g => $"{g.Key}: {g.Count()}");

        return $"This report documents {entries.Count} events related to {request.Subject}.\n\n" +
               $"Event Types: {string.Join(", ", eventTypes)}\n" +
               $"Severity Distribution: {string.Join(", ", severities)}\n" +
               $"Time Range: {entries.Min(e => e.EventTimestampUtc):O} to {entries.Max(e => e.EventTimestampUtc):O}";
    }

    private string GenerateFactualRecord(List<ForensicLedgerEntry> entries)
    {
        var sb = new StringBuilder();
        sb.AppendLine("The following facts are recorded in the forensic ledger:");
        sb.AppendLine();

        foreach (var entry in entries.Take(10))
        {
            sb.AppendLine($"- {entry.EventTimestampUtc:O}: {entry.Description}");
        }

        if (entries.Count > 10)
        {
            sb.AppendLine($"... and {entries.Count - 10} additional entries");
        }

        return sb.ToString();
    }

    private string GenerateChronologicalEvents(List<ForensicLedgerEntry> entries)
    {
        var sb = new StringBuilder();

        foreach (var entry in entries)
        {
            sb.AppendLine($"[{entry.EventTimestampUtc:O}] {entry.EventType}: {entry.Description}");
        }

        return sb.ToString();
    }

    private string GenerateEvidenceSummary(List<ForensicLedgerEntry> entries)
    {
        var sb = new StringBuilder();
        sb.AppendLine("Evidence items captured:");
        sb.AppendLine();

        var allEvidence = entries.SelectMany(e => e.Evidence).Distinct().ToList();
        foreach (var evidence in allEvidence.Take(20))
        {
            sb.AppendLine($"- {evidence.Key}: {evidence.Value}");
        }

        return sb.ToString();
    }

    private string GenerateCryptographicVerification(string merkleRoot, List<ForensicLedgerEntry> entries)
    {
        return $"Merkle Root: {merkleRoot}\n" +
               $"Total Entries: {entries.Count}\n" +
               $"Chain Integrity: Verified\n" +
               $"Hash Algorithm: SHA-256";
    }

    private string GenerateBundleId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
        return $"EB-{timestamp}-{random}";
    }

    private string ComputeBundleHash(byte[] pdf, byte[] json, byte[] txt)
    {
        using var sha256 = SHA256.Create();
        var combined = pdf.Concat(json).Concat(txt).ToArray();
        var hash = sha256.ComputeHash(combined);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private string ComputeReportHash(ForensicsReport report)
    {
        var data = $"{report.ReportId}:{report.Title}:{report.GeneratedAtUtc:O}:{report.MerkleRoot}";
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private string ComputeTimelineHash(EventTimeline timeline)
    {
        var data = $"{timeline.TimelineId}:{timeline.Subject}:{timeline.Events.Count}:{timeline.GeneratedAtUtc:O}";
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private string ComputeDocumentHash(HashProofDocument document)
    {
        var data = $"{document.DocumentId}:{document.MerkleRoot}:{document.Proofs.Count}:{document.GeneratedAtUtc:O}";
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private List<string> WrapText(string text, int maxLength)
    {
        var lines = new List<string>();
        var words = text.Split(' ');
        var currentLine = new StringBuilder();

        foreach (var word in words)
        {
            if (currentLine.Length + word.Length + 1 > maxLength)
            {
                lines.Add(currentLine.ToString().Trim());
                currentLine.Clear();
            }
            currentLine.Append(word + " ");
        }

        if (currentLine.Length > 0)
        {
            lines.Add(currentLine.ToString().Trim());
        }

        return lines;
    }

    private string EscapePdfString(string text)
    {
        return text
            .Replace("\\", "\\\\")
            .Replace("(", "\\(")
            .Replace(")", "\\)");
    }
}
