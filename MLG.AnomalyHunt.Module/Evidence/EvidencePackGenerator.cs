using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Data;
using MLG.AnomalyHunt.Module.Entities;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Evidence
{
    /// <summary>
    /// Evidence pack generator for MLG Banking Anomaly cases
    /// Generates bank-grade evidence packs with LICK/UV/Omnivision signatures
    /// </summary>
    public interface IEvidencePackGenerator
    {
        Task<EvidencePack> GenerateEvidencePackAsync(MLGCaseEntity caseEntity, CancellationToken ct = default);
        Task<string> GenerateCaseSummaryJsonAsync(MLGCaseEntity caseEntity, CancellationToken ct = default);
        Task<byte[]> GenerateCaseSummaryPdfAsync(MLGCaseEntity caseEntity, CancellationToken ct = default);
        Task<string> GenerateTimelineAnnexAsync(MLGCaseEntity caseEntity, CancellationToken ct = default);
        Task<BankAsk> GenerateBankAskAsync(MLGCaseEntity caseEntity, CancellationToken ct = default);
    }

    public class EvidencePackGenerator : IEvidencePackGenerator
    {
        private readonly MLGAnomalyHuntDbContext _dbContext;
        private readonly ILogger<EvidencePackGenerator> _logger;
        private readonly MLGAnomalyHuntConfig _config;
        private readonly ILICKSigningService _lickService;
        private readonly IUVVerificationService _uvService;
        private readonly IOmnivisionTraceService _omnivisionService;

        public EvidencePackGenerator(
            MLGAnomalyHuntDbContext dbContext,
            ILogger<EvidencePackGenerator> logger,
            MLGAnomalyHuntConfig config,
            ILICKSigningService lickService,
            IUVVerificationService uvService,
            IOmnivisionTraceService omnivisionService)
        {
            _dbContext = dbContext;
            _logger = logger;
            _config = config;
            _lickService = lickService;
            _uvService = uvService;
            _omnivisionService = omnivisionService;
        }

        public async Task<EvidencePack> GenerateEvidencePackAsync(MLGCaseEntity caseEntity, CancellationToken ct = default)
        {
            _logger.LogInformation("Generating evidence pack for case {CaseId}", caseEntity.CaseId);

            var pack = new EvidencePack
            {
                PackId = $"PACK-{caseEntity.CaseId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                CaseId = caseEntity.CaseId,
                GeneratedAt = DateTime.UtcNow,
                Artifacts = new List<EvidenceArtifact>(),
                Manifest = new EvidenceManifest(),
                LICKSignatures = new List<LICKSignature>(),
                UVVerifications = new List<UVVerification>()
            };

            var caseFolderPath = GetCaseFolderPath(caseEntity);
            Directory.CreateDirectory(caseFolderPath);

            var caseSummaryJson = await GenerateCaseSummaryJsonAsync(caseEntity, ct);
            var caseSummaryPath = Path.Combine(caseFolderPath, "case_summary.json");
            await File.WriteAllTextAsync(caseSummaryPath, caseSummaryJson, ct);
            pack.Artifacts.Add(CreateArtifact("CASE_SUMMARY_JSON", caseSummaryPath, caseSummaryJson));

            var caseSummaryPdf = await GenerateCaseSummaryPdfAsync(caseEntity, ct);
            var caseSummaryPdfPath = Path.Combine(caseFolderPath, "case_summary.pdf");
            await File.WriteAllBytesAsync(caseSummaryPdfPath, caseSummaryPdf, ct);
            pack.Artifacts.Add(CreateArtifact("CASE_SUMMARY_PDF", caseSummaryPdfPath, caseSummaryPdf));

            var timelineAnnex = await GenerateTimelineAnnexAsync(caseEntity, ct);
            var timelineAnnexPath = Path.Combine(caseFolderPath, "timeline_annex.json");
            await File.WriteAllTextAsync(timelineAnnexPath, timelineAnnex, ct);
            pack.Artifacts.Add(CreateArtifact("TIMELINE_ANNEX", timelineAnnexPath, timelineAnnex));

            var bankAsk = await GenerateBankAskAsync(caseEntity, ct);
            var bankAskJson = JsonSerializer.Serialize(bankAsk, new JsonSerializerOptions { WriteIndented = true });
            var bankAskPath = Path.Combine(caseFolderPath, "bank_ask.json");
            await File.WriteAllTextAsync(bankAskPath, bankAskJson, ct);
            pack.Artifacts.Add(CreateArtifact("BANK_ASK", bankAskPath, bankAskJson));

            var evidenceBundleJson = GenerateEvidenceBundleJson(caseEntity, pack.Artifacts);
            var evidenceBundlePath = Path.Combine(caseFolderPath, "evidence_bundle.json");
            await File.WriteAllTextAsync(evidenceBundlePath, evidenceBundleJson, ct);
            pack.Artifacts.Add(CreateArtifact("EVIDENCE_BUNDLE", evidenceBundlePath, evidenceBundleJson));

            pack.Manifest = GenerateManifest(pack);
            var manifestJson = JsonSerializer.Serialize(pack.Manifest, new JsonSerializerOptions { WriteIndented = true });
            var manifestPath = Path.Combine(caseFolderPath, "manifest.json");
            await File.WriteAllTextAsync(manifestPath, manifestJson, ct);

            pack.LICKSignatures = await _lickService.SignAllVariantsAsync(pack.Manifest.ManifestHash, ct);

            pack.UVVerifications = await _uvService.VerifyAllVariantsAsync(pack.Manifest.ManifestHash, pack.LICKSignatures, ct);

            pack.OmnivisionTrace = await _omnivisionService.CreateTraceAsync(pack, ct);

            var signedPackJson = JsonSerializer.Serialize(pack, new JsonSerializerOptions { WriteIndented = true });
            var signedPackPath = Path.Combine(caseFolderPath, "evidence_pack_signed.json");
            await File.WriteAllTextAsync(signedPackPath, signedPackJson, ct);

            await SaveEvidenceArtifactsToDbAsync(caseEntity, pack, ct);

            caseEntity.CaseFolderPath = caseFolderPath;
            caseEntity.CaseSummaryPdfPath = caseSummaryPdfPath;
            caseEntity.EvidenceBundlePath = evidenceBundlePath;
            caseEntity.LICKManifestSignaturesJson = JsonSerializer.Serialize(pack.LICKSignatures);
            caseEntity.UVVerificationReportJson = JsonSerializer.Serialize(pack.UVVerifications);
            caseEntity.OmnivisionChainId = pack.OmnivisionTrace?.ChainId;
            caseEntity.UpdatedAt = DateTime.UtcNow;

            _logger.LogInformation("Evidence pack generated for case {CaseId}: {ArtifactCount} artifacts, {SignatureCount} LICK signatures",
                caseEntity.CaseId, pack.Artifacts.Count, pack.LICKSignatures.Count);

            return pack;
        }

        public async Task<string> GenerateCaseSummaryJsonAsync(MLGCaseEntity caseEntity, CancellationToken ct = default)
        {
            var summary = new CaseSummary
            {
                CaseId = caseEntity.CaseId,
                BankName = caseEntity.BankName,
                BankCode = caseEntity.BankCode,
                AccountToken = caseEntity.AccountToken,
                Amount = caseEntity.Amount,
                Currency = caseEntity.Currency,
                ScenarioType = Enum.TryParse<MLGScenarioType>(caseEntity.ScenarioType, out var st) ? st : MLGScenarioType.IOLTA_LIMBO,
                Severity = (CaseSeverity)caseEntity.Severity,
                Status = Enum.TryParse<CaseStatus>(caseEntity.Status, out var cs) ? cs : CaseStatus.DETECTED,
                DetectedAt = caseEntity.DetectedAt,
                CaseFolderPath = caseEntity.CaseFolderPath
            };

            if (!string.IsNullOrEmpty(caseEntity.KeyIdentifiersJson))
            {
                summary.KeyIdentifiers = JsonSerializer.Deserialize<KeyIdentifiers>(caseEntity.KeyIdentifiersJson) ?? new KeyIdentifiers();
            }
            else
            {
                summary.KeyIdentifiers = new KeyIdentifiers
                {
                    UETR = caseEntity.UETR,
                    ACHTraceNumber = caseEntity.ACHTraceNumber,
                    MT103Reference = caseEntity.MT103Reference
                };
            }

            if (!string.IsNullOrEmpty(caseEntity.TimelineJson))
            {
                summary.Timeline = JsonSerializer.Deserialize<List<TimelineEvent>>(caseEntity.TimelineJson) ?? new List<TimelineEvent>();
            }

            if (!string.IsNullOrEmpty(caseEntity.CustodyEvidenceJson))
            {
                summary.CustodyEvidence = JsonSerializer.Deserialize<CustodyEvidence>(caseEntity.CustodyEvidenceJson);
            }

            if (!string.IsNullOrEmpty(caseEntity.RejectionEvidenceJson))
            {
                summary.RejectionEvidence = JsonSerializer.Deserialize<RejectionEvidence>(caseEntity.RejectionEvidenceJson);
            }

            if (!string.IsNullOrEmpty(caseEntity.MissingNoticeEvidenceJson))
            {
                summary.MissingNoticeEvidence = JsonSerializer.Deserialize<MissingNoticeEvidence>(caseEntity.MissingNoticeEvidenceJson);
            }

            if (!string.IsNullOrEmpty(caseEntity.BankAskJson))
            {
                summary.BankAsk = JsonSerializer.Deserialize<BankAsk>(caseEntity.BankAskJson);
            }

            return JsonSerializer.Serialize(summary, new JsonSerializerOptions { WriteIndented = true });
        }

        public async Task<byte[]> GenerateCaseSummaryPdfAsync(MLGCaseEntity caseEntity, CancellationToken ct = default)
        {
            using var memoryStream = new MemoryStream();

            var pdfContent = GeneratePdfContent(caseEntity);

            using (var writer = new iText.Kernel.Pdf.PdfWriter(memoryStream))
            using (var pdf = new iText.Kernel.Pdf.PdfDocument(writer))
            using (var document = new iText.Layout.Document(pdf))
            {
                var titleFont = iText.Kernel.Font.PdfFontFactory.CreateFont(iText.IO.Font.Constants.StandardFonts.HELVETICA_BOLD);
                var bodyFont = iText.Kernel.Font.PdfFontFactory.CreateFont(iText.IO.Font.Constants.StandardFonts.HELVETICA);

                var title = new iText.Layout.Element.Paragraph("MLG BANKING ANOMALY CASE SUMMARY")
                    .SetFont(titleFont)
                    .SetFontSize(18)
                    .SetTextAlignment(iText.Layout.Properties.TextAlignment.CENTER);
                document.Add(title);

                var subtitle = new iText.Layout.Element.Paragraph($"Case ID: {caseEntity.CaseId}")
                    .SetFont(titleFont)
                    .SetFontSize(14)
                    .SetTextAlignment(iText.Layout.Properties.TextAlignment.CENTER);
                document.Add(subtitle);

                document.Add(new iText.Layout.Element.Paragraph("\n"));

                var scenarioLabel = caseEntity.ScenarioType == "IOLTA_LIMBO" 
                    ? "SCENARIO A: IOLTA LIMBO / BANK-HELD BLOCK" 
                    : "SCENARIO B: SILENT CREDIT → REJECT (NO NOTICE)";

                var scenarioHeader = new iText.Layout.Element.Paragraph(scenarioLabel)
                    .SetFont(titleFont)
                    .SetFontSize(12)
                    .SetBackgroundColor(caseEntity.Severity >= 4 
                        ? new iText.Kernel.Colors.DeviceRgb(255, 200, 200) 
                        : new iText.Kernel.Colors.DeviceRgb(255, 255, 200));
                document.Add(scenarioHeader);

                document.Add(new iText.Layout.Element.Paragraph("\n"));

                var detailsTable = new iText.Layout.Element.Table(2).UseAllAvailableWidth();
                AddTableRow(detailsTable, "Bank:", caseEntity.BankName, bodyFont);
                AddTableRow(detailsTable, "Account Token:", caseEntity.AccountToken, bodyFont);
                AddTableRow(detailsTable, "Amount:", $"{caseEntity.Amount:N2} {caseEntity.Currency}", bodyFont);
                AddTableRow(detailsTable, "Severity:", $"Level {caseEntity.Severity}", bodyFont);
                AddTableRow(detailsTable, "Status:", caseEntity.Status, bodyFont);
                AddTableRow(detailsTable, "Detected At:", caseEntity.DetectedAt.ToString("u"), bodyFont);

                if (!string.IsNullOrEmpty(caseEntity.UETR))
                    AddTableRow(detailsTable, "UETR:", caseEntity.UETR, bodyFont);
                if (!string.IsNullOrEmpty(caseEntity.ACHTraceNumber))
                    AddTableRow(detailsTable, "ACH Trace:", caseEntity.ACHTraceNumber, bodyFont);
                if (!string.IsNullOrEmpty(caseEntity.MT103Reference))
                    AddTableRow(detailsTable, "MT103 Ref:", caseEntity.MT103Reference, bodyFont);

                document.Add(detailsTable);

                document.Add(new iText.Layout.Element.Paragraph("\n"));
                document.Add(new iText.Layout.Element.Paragraph("EVIDENCE SUMMARY")
                    .SetFont(titleFont)
                    .SetFontSize(12));

                if (!string.IsNullOrEmpty(caseEntity.CustodyEvidenceJson))
                {
                    var custody = JsonSerializer.Deserialize<CustodyEvidence>(caseEntity.CustodyEvidenceJson);
                    if (custody != null)
                    {
                        document.Add(new iText.Layout.Element.Paragraph($"Custody Evidence: {custody.Description}")
                            .SetFont(bodyFont)
                            .SetFontSize(10));
                    }
                }

                if (!string.IsNullOrEmpty(caseEntity.RejectionEvidenceJson))
                {
                    var rejection = JsonSerializer.Deserialize<RejectionEvidence>(caseEntity.RejectionEvidenceJson);
                    if (rejection != null)
                    {
                        document.Add(new iText.Layout.Element.Paragraph($"Rejection Evidence: {rejection.Description}")
                            .SetFont(bodyFont)
                            .SetFontSize(10));
                    }
                }

                if (!string.IsNullOrEmpty(caseEntity.MissingNoticeEvidenceJson))
                {
                    var missing = JsonSerializer.Deserialize<MissingNoticeEvidence>(caseEntity.MissingNoticeEvidenceJson);
                    if (missing != null)
                    {
                        document.Add(new iText.Layout.Element.Paragraph($"Missing Notice Evidence: {missing.Description}")
                            .SetFont(bodyFont)
                            .SetFontSize(10));
                    }
                }

                document.Add(new iText.Layout.Element.Paragraph("\n"));
                document.Add(new iText.Layout.Element.Paragraph("TIMELINE")
                    .SetFont(titleFont)
                    .SetFontSize(12));

                if (!string.IsNullOrEmpty(caseEntity.TimelineJson))
                {
                    var timeline = JsonSerializer.Deserialize<List<TimelineEvent>>(caseEntity.TimelineJson);
                    if (timeline != null)
                    {
                        foreach (var evt in timeline.OrderBy(e => e.Order))
                        {
                            document.Add(new iText.Layout.Element.Paragraph(
                                $"T{evt.Order}: {evt.Timestamp:u} - {evt.EventType} ({evt.Source}): {evt.Description}")
                                .SetFont(bodyFont)
                                .SetFontSize(9));
                        }
                    }
                }

                document.Add(new iText.Layout.Element.Paragraph("\n"));
                document.Add(new iText.Layout.Element.Paragraph("BANK ASK")
                    .SetFont(titleFont)
                    .SetFontSize(12));

                if (!string.IsNullOrEmpty(caseEntity.BankAskJson))
                {
                    var bankAsk = JsonSerializer.Deserialize<BankAsk>(caseEntity.BankAskJson);
                    if (bankAsk != null)
                    {
                        foreach (var ask in bankAsk.AskItems)
                        {
                            document.Add(new iText.Layout.Element.Paragraph($"• {ask.Question}")
                                .SetFont(bodyFont)
                                .SetFontSize(10));
                        }
                    }
                }

                document.Add(new iText.Layout.Element.Paragraph("\n"));
                var footer = new iText.Layout.Element.Paragraph(
                    $"Generated: {DateTime.UtcNow:u} | MLG Banking Anomaly Hunt System | KoreNet v7.7.7")
                    .SetFont(bodyFont)
                    .SetFontSize(8)
                    .SetTextAlignment(iText.Layout.Properties.TextAlignment.CENTER);
                document.Add(footer);
            }

            return memoryStream.ToArray();
        }

        private void AddTableRow(iText.Layout.Element.Table table, string label, string value, iText.Kernel.Font.PdfFont font)
        {
            table.AddCell(new iText.Layout.Element.Cell().Add(new iText.Layout.Element.Paragraph(label).SetFont(font).SetFontSize(10)));
            table.AddCell(new iText.Layout.Element.Cell().Add(new iText.Layout.Element.Paragraph(value).SetFont(font).SetFontSize(10)));
        }

        private string GeneratePdfContent(MLGCaseEntity caseEntity)
        {
            var sb = new StringBuilder();
            sb.AppendLine("MLG BANKING ANOMALY CASE SUMMARY");
            sb.AppendLine($"Case ID: {caseEntity.CaseId}");
            sb.AppendLine($"Bank: {caseEntity.BankName}");
            sb.AppendLine($"Amount: {caseEntity.Amount} {caseEntity.Currency}");
            sb.AppendLine($"Scenario: {caseEntity.ScenarioType}");
            sb.AppendLine($"Severity: {caseEntity.Severity}");
            sb.AppendLine($"Detected: {caseEntity.DetectedAt:u}");
            return sb.ToString();
        }

        public async Task<string> GenerateTimelineAnnexAsync(MLGCaseEntity caseEntity, CancellationToken ct = default)
        {
            var timelineEvents = await _dbContext.CaseTimelineEvents
                .Where(e => e.CaseId == caseEntity.Id)
                .OrderBy(e => e.EventOrder)
                .ToListAsync(ct);

            var annex = new
            {
                CaseId = caseEntity.CaseId,
                GeneratedAt = DateTime.UtcNow,
                EventCount = timelineEvents.Count,
                Events = timelineEvents.Select(e => new
                {
                    Order = e.EventOrder,
                    Timestamp = e.EventTimeUtc,
                    EventType = e.EventType,
                    Source = e.Source,
                    Description = e.Description,
                    SourceHash = e.SourceHash,
                    EventData = string.IsNullOrEmpty(e.EventDataJson) ? null : JsonSerializer.Deserialize<object>(e.EventDataJson)
                }).ToList()
            };

            return JsonSerializer.Serialize(annex, new JsonSerializerOptions { WriteIndented = true });
        }

        public async Task<BankAsk> GenerateBankAskAsync(MLGCaseEntity caseEntity, CancellationToken ct = default)
        {
            var bankAsk = new BankAsk
            {
                BankName = caseEntity.BankName,
                BankCode = caseEntity.BankCode,
                AskItems = new List<BankAskItem>()
            };

            if (caseEntity.ScenarioType == "IOLTA_LIMBO")
            {
                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm the exact timestamp when funds were received/credited to the account",
                    Category = "CUSTODY_TIMESTAMP",
                    ReferenceId = caseEntity.UETR ?? caseEntity.ACHTraceNumber ?? caseEntity.MT103Reference,
                    ExpectedResponse = "UTC timestamp of credit posting"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please provide the reason code and explanation for any hold/block placed on the funds",
                    Category = "HOLD_REASON",
                    ExpectedResponse = "Hold reason code and description"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm when notification was sent to the account holder regarding the credit and/or hold",
                    Category = "NOTIFICATION_AUDIT",
                    ExpectedResponse = "Notification timestamps and channels used"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please provide the compliance/operations review timeline and outcome",
                    Category = "REVIEW_TIMELINE",
                    ExpectedResponse = "Review start/end timestamps and decision"
                });
            }
            else
            {
                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm the exact timestamp when funds were credited (posted/provisional/suspense)",
                    Category = "CREDIT_TIMESTAMP",
                    ReferenceId = caseEntity.UETR ?? caseEntity.ACHTraceNumber ?? caseEntity.MT103Reference,
                    ExpectedResponse = "UTC timestamp of credit"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please confirm the exact timestamp and reason code for the rejection/reversal",
                    Category = "REJECT_TIMESTAMP",
                    ExpectedResponse = "UTC timestamp, reason code, and description"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please provide audit trail of all notifications sent regarding this transaction (credit and rejection)",
                    Category = "NOTIFICATION_AUDIT",
                    ExpectedResponse = "Complete notification log with timestamps, channels, and recipients"
                });

                bankAsk.AskItems.Add(new BankAskItem
                {
                    Question = "Please explain why the beneficiary was not notified of the credit and/or rejection within SLA",
                    Category = "SLA_EXPLANATION",
                    ExpectedResponse = "Explanation of notification failure/delay"
                });
            }

            bankAsk.AskItems.Add(new BankAskItem
            {
                Question = "Please provide complete transaction audit trail including all internal status changes",
                Category = "FULL_AUDIT_TRAIL",
                ExpectedResponse = "Complete internal audit log"
            });

            bankAsk.ContactInstructions = $"Please respond to this inquiry within 5 business days. " +
                $"Reference Case ID: {caseEntity.CaseId}. " +
                $"Contact: Media Law Group compliance team.";

            return bankAsk;
        }

        private string GenerateEvidenceBundleJson(MLGCaseEntity caseEntity, List<EvidenceArtifact> artifacts)
        {
            var bundle = new
            {
                CaseId = caseEntity.CaseId,
                GeneratedAt = DateTime.UtcNow,
                ArtifactCount = artifacts.Count,
                Artifacts = artifacts.Select(a => new
                {
                    ArtifactId = a.ArtifactId,
                    ArtifactType = a.ArtifactType,
                    Hash = a.Hash,
                    StoragePointer = a.StoragePointer,
                    SizeBytes = a.SizeBytes,
                    MimeType = a.MimeType
                }).ToList(),
                Note = "Raw payload hashes and storage pointers only - no secrets embedded"
            };

            return JsonSerializer.Serialize(bundle, new JsonSerializerOptions { WriteIndented = true });
        }

        private EvidenceArtifact CreateArtifact(string artifactType, string storagePath, string content)
        {
            return new EvidenceArtifact
            {
                ArtifactId = $"ART-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                ArtifactType = artifactType,
                Hash = ComputeHash(content),
                StoragePointer = storagePath,
                SizeBytes = Encoding.UTF8.GetByteCount(content),
                MimeType = artifactType.Contains("PDF") ? "application/pdf" : "application/json",
                CreatedAt = DateTime.UtcNow
            };
        }

        private EvidenceArtifact CreateArtifact(string artifactType, string storagePath, byte[] content)
        {
            return new EvidenceArtifact
            {
                ArtifactId = $"ART-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 32),
                ArtifactType = artifactType,
                Hash = ComputeHash(content),
                StoragePointer = storagePath,
                SizeBytes = content.Length,
                MimeType = "application/pdf",
                CreatedAt = DateTime.UtcNow
            };
        }

        private EvidenceManifest GenerateManifest(EvidencePack pack)
        {
            var artifactHashes = pack.Artifacts.Select(a => a.Hash).ToList();
            var combinedHash = ComputeHash(string.Join("|", artifactHashes));

            return new EvidenceManifest
            {
                ManifestId = $"MAN-{pack.PackId}",
                ManifestHash = combinedHash,
                ArtifactCount = pack.Artifacts.Count,
                TotalSizeBytes = pack.Artifacts.Sum(a => a.SizeBytes),
                GeneratedAt = DateTime.UtcNow,
                ArtifactHashes = artifactHashes
            };
        }

        private string GetCaseFolderPath(MLGCaseEntity caseEntity)
        {
            var basePath = _config.Output.BasePath;
            var folderStructure = _config.Output.FolderStructure
                .Replace("{bank}", caseEntity.BankCode)
                .Replace("{yyyy}", caseEntity.DetectedAt.Year.ToString())
                .Replace("{mm}", caseEntity.DetectedAt.Month.ToString("D2"))
                .Replace("{case_id}", caseEntity.CaseId);

            return Path.Combine(basePath, folderStructure);
        }

        private async Task SaveEvidenceArtifactsToDbAsync(MLGCaseEntity caseEntity, EvidencePack pack, CancellationToken ct)
        {
            foreach (var artifact in pack.Artifacts)
            {
                var entity = new MLGEvidenceArtifactEntity
                {
                    ArtifactId = artifact.ArtifactId,
                    CaseId = caseEntity.Id,
                    ArtifactType = artifact.ArtifactType,
                    Hash = artifact.Hash,
                    StoragePointer = artifact.StoragePointer,
                    LICKSignaturesJson = JsonSerializer.Serialize(pack.LICKSignatures),
                    UVVerificationsJson = JsonSerializer.Serialize(pack.UVVerifications),
                    OmnivisionTraceId = pack.OmnivisionTrace?.TraceId,
                    CreatedAt = DateTime.UtcNow
                };

                _dbContext.EvidenceArtifacts.Add(entity);
            }

            await _dbContext.SaveChangesAsync(ct);
        }

        private string ComputeHash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }

        private string ComputeHash(byte[] input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(input);
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }
    }
}
