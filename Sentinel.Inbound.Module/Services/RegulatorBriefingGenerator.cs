using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Azure.Storage.Blobs;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using Sentinel.Inbound.Module.Config;
using Fabric.Data.Data;
using Sentinel.Inbound.Module.Data.Entities;
using Sentinel.Inbound.Module.Models;

namespace Sentinel.Inbound.Module.Services;

/// <summary>
/// Regulator Briefing Generator.
/// Generates per-bank regulator briefings that are:
/// - Jurisdiction-aware
/// - Bank-specific
/// - Evidence-hashed
/// - One-click exportable (PDF + JSON)
/// - Non-argumentative, factual, and regulator-readable
/// 
/// NO LEGAL OPINIONS. FACTS ONLY.
/// REGULATORS DECIDE. SENTINEL RECORDS.
/// </summary>
public interface IRegulatorBriefingGenerator
{
    Task<RegulatorBriefingResult> GenerateBriefingAsync(long incidentId, string bankBrand);
    Task<List<RegulatorBriefingResult>> GenerateAllBriefingsAsync(long incidentId);
    Task<byte[]> GetBriefingPdfAsync(long incidentId, string bankBrand);
    Task<string> GetBriefingJsonAsync(long incidentId, string bankBrand);
    Task<RegulatorTarget> GetRegulatorTargetAsync(string bankBrand);
}

public class RegulatorBriefingResult
{
    public bool Success { get; set; }
    public string? BriefingId { get; set; }
    public string? BankBrand { get; set; }
    public string? RegulatorName { get; set; }
    public string? PdfBlobUri { get; set; }
    public string? JsonBlobUri { get; set; }
    public string? PdfHash { get; set; }
    public string? JsonHash { get; set; }
    public string? EvidenceChainHeadHash { get; set; }
    public string? ErrorMessage { get; set; }
}

public class RegulatorBriefingGenerator : IRegulatorBriefingGenerator
{
    private readonly ILogger<RegulatorBriefingGenerator> _logger;
    private readonly FabricDbContext _dbContext;
    private readonly ISentinelConfigService _configService;
    private readonly IEvidencePackGenerator _evidencePackGenerator;

    private const string BreachConditionText =
        "Settlement into the receiving bank was confirmed. " +
        "Funds were neither posted to the customer ledger, " +
        "nor formally rejected, nor frozen under a served legal notice " +
        "within the bank's own operational SLA.";

    public RegulatorBriefingGenerator(
        ILogger<RegulatorBriefingGenerator> logger,
        FabricDbContext dbContext,
        ISentinelConfigService configService,
        IEvidencePackGenerator evidencePackGenerator)
    {
        _logger = logger;
        _dbContext = dbContext;
        _configService = configService;
        _evidencePackGenerator = evidencePackGenerator;

        QuestPDF.Settings.License = LicenseType.Community;
    }

    public async Task<RegulatorBriefingResult> GenerateBriefingAsync(long incidentId, string bankBrand)
    {
        _logger.LogInformation(
            "Generating regulator briefing: IncidentId={IncidentId}, Bank={Bank}",
            incidentId, bankBrand);

        try
        {
            var incident = await _dbContext.SentinelInboundIncidents
                .Include(i => i.Transitions)
                .Include(i => i.Evidence)
                .Include(i => i.Narratives)
                .Include(i => i.Escalations)
                .FirstOrDefaultAsync(i => i.Id == incidentId);

            if (incident == null)
            {
                return new RegulatorBriefingResult
                {
                    Success = false,
                    ErrorMessage = $"Incident {incidentId} not found"
                };
            }

            var existingBriefing = await _dbContext.SentinelRegulatorBriefings
                .FirstOrDefaultAsync(rb => rb.IncidentId == incidentId && rb.BankBrand == bankBrand);

            if (existingBriefing != null)
            {
                _logger.LogInformation(
                    "Briefing already exists for incident {IncidentId}, bank {Bank}",
                    incidentId, bankBrand);

                return new RegulatorBriefingResult
                {
                    Success = true,
                    BriefingId = existingBriefing.BriefingId,
                    BankBrand = bankBrand,
                    RegulatorName = existingBriefing.RegulatorName,
                    PdfBlobUri = existingBriefing.PdfBlobUri,
                    JsonBlobUri = existingBriefing.BriefingJsonBlobUri,
                    PdfHash = existingBriefing.PdfHash,
                    JsonHash = existingBriefing.BriefingJsonHash,
                    EvidenceChainHeadHash = existingBriefing.EvidenceChainHeadHash
                };
            }

            var regulatorTarget = await GetRegulatorTargetAsync(bankBrand);
            var briefing = await BuildBriefingAsync(incident, bankBrand, regulatorTarget);

            var jsonContent = JsonSerializer.Serialize(briefing, new JsonSerializerOptions { WriteIndented = true });
            var jsonHash = ComputeSha256Hash(jsonContent);

            var pdfContent = GenerateBriefingPdf(briefing, incident);
            var pdfHash = ComputeSha256Hash(pdfContent);

            var config = await _configService.LoadConfigAsync();
            string? jsonBlobUri = null;
            string? pdfBlobUri = null;

            if (!string.IsNullOrEmpty(config.StorageConnectionString))
            {
                var blobServiceClient = new BlobServiceClient(config.StorageConnectionString);
                var containerClient = blobServiceClient.GetBlobContainerClient(config.StorageContainerName);
                await containerClient.CreateIfNotExistsAsync();

                var timestamp = DateTime.UtcNow.ToString("yyyyMMdd");
                var jsonBlobName = $"{incidentId}/{bankBrand}/REGULATOR_BRIEFING_{bankBrand}_{incident.KoreId}.json";
                var pdfBlobName = $"{incidentId}/{bankBrand}/REGULATOR_BRIEFING_{bankBrand}_{incident.KoreId}_{timestamp}.pdf";

                var jsonBlobClient = containerClient.GetBlobClient(jsonBlobName);
                await jsonBlobClient.UploadAsync(new BinaryData(jsonContent), overwrite: true);
                jsonBlobUri = jsonBlobClient.Uri.ToString();

                var pdfBlobClient = containerClient.GetBlobClient(pdfBlobName);
                await pdfBlobClient.UploadAsync(new BinaryData(pdfContent), overwrite: true);
                pdfBlobUri = pdfBlobClient.Uri.ToString();
            }

            var chainHeadHash = incident.Evidence
                .OrderByDescending(e => e.ChainPosition)
                .FirstOrDefault()?.ContentHash ?? string.Empty;

            var briefingEntity = new SentinelRegulatorBriefingEntity
            {
                BriefingId = briefing.BriefingId,
                IncidentId = incidentId,
                BankBrand = bankBrand,
                RegulatorName = regulatorTarget.RegulatorName,
                Frameworks = regulatorTarget.Frameworks,
                BriefingJson = jsonContent,
                BriefingJsonHash = jsonHash,
                BriefingJsonBlobUri = jsonBlobUri,
                PdfBlobUri = pdfBlobUri,
                PdfHash = pdfHash,
                EvidenceChainHeadHash = chainHeadHash,
                Status = "GENERATED",
                GeneratedAtUtc = DateTime.UtcNow
            };

            _dbContext.SentinelRegulatorBriefings.Add(briefingEntity);

            var evidence = new SentinelInboundEvidenceEntity
            {
                EvidenceId = Guid.NewGuid().ToString(),
                IncidentId = incidentId,
                EvidenceType = $"REGULATOR_BRIEFING_{bankBrand}",
                Description = $"Regulator briefing generated for {bankBrand}",
                ContentHash = jsonHash,
                PreviousHash = chainHeadHash,
                ChainPosition = GetNextChainPosition(incidentId),
                BlobUri = jsonBlobUri,
                CollectedAtUtc = DateTime.UtcNow,
                CollectedBy = "SYSTEM"
            };

            _dbContext.SentinelInboundEvidence.Add(evidence);

            incident.UpdatedAtUtc = DateTime.UtcNow;

            await _dbContext.SaveChangesAsync();

            _logger.LogInformation(
                "Regulator briefing generated: BriefingId={BriefingId}, Bank={Bank}, Regulator={Regulator}",
                briefing.BriefingId, bankBrand, regulatorTarget.RegulatorName);

            return new RegulatorBriefingResult
            {
                Success = true,
                BriefingId = briefing.BriefingId,
                BankBrand = bankBrand,
                RegulatorName = regulatorTarget.RegulatorName,
                PdfBlobUri = pdfBlobUri,
                JsonBlobUri = jsonBlobUri,
                PdfHash = pdfHash,
                JsonHash = jsonHash,
                EvidenceChainHeadHash = chainHeadHash
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate regulator briefing for incident {IncidentId}", incidentId);
            throw;
        }
    }

    public async Task<List<RegulatorBriefingResult>> GenerateAllBriefingsAsync(long incidentId)
    {
        var incident = await _dbContext.SentinelInboundIncidents.FindAsync(incidentId);
        if (incident == null)
        {
            return new List<RegulatorBriefingResult>
            {
                new() { Success = false, ErrorMessage = $"Incident {incidentId} not found" }
            };
        }

        var results = new List<RegulatorBriefingResult>();

        var result = await GenerateBriefingAsync(incidentId, incident.BankBrand);
        results.Add(result);

        return results;
    }

    public async Task<byte[]> GetBriefingPdfAsync(long incidentId, string bankBrand)
    {
        var briefing = await _dbContext.SentinelRegulatorBriefings
            .FirstOrDefaultAsync(rb => rb.IncidentId == incidentId && rb.BankBrand == bankBrand);

        if (briefing == null)
        {
            var result = await GenerateBriefingAsync(incidentId, bankBrand);
            if (!result.Success)
            {
                throw new InvalidOperationException(result.ErrorMessage);
            }

            briefing = await _dbContext.SentinelRegulatorBriefings
                .FirstOrDefaultAsync(rb => rb.IncidentId == incidentId && rb.BankBrand == bankBrand);
        }

        if (briefing?.PdfBlobUri != null)
        {
            var config = await _configService.LoadConfigAsync();
            var blobServiceClient = new BlobServiceClient(config.StorageConnectionString);
            var blobClient = new BlobClient(new Uri(briefing.PdfBlobUri), new Azure.Identity.DefaultAzureCredential());
            var response = await blobClient.DownloadContentAsync();
            return response.Value.Content.ToArray();
        }

        var incident = await _dbContext.SentinelInboundIncidents
            .Include(i => i.Transitions)
            .Include(i => i.Evidence)
            .Include(i => i.Narratives)
            .Include(i => i.Escalations)
            .FirstOrDefaultAsync(i => i.Id == incidentId);

        if (incident == null)
        {
            throw new InvalidOperationException($"Incident {incidentId} not found");
        }

        var regulatorTarget = await GetRegulatorTargetAsync(bankBrand);
        var briefingModel = await BuildBriefingAsync(incident, bankBrand, regulatorTarget);
        return GenerateBriefingPdf(briefingModel, incident);
    }

    public async Task<string> GetBriefingJsonAsync(long incidentId, string bankBrand)
    {
        var briefing = await _dbContext.SentinelRegulatorBriefings
            .FirstOrDefaultAsync(rb => rb.IncidentId == incidentId && rb.BankBrand == bankBrand);

        if (briefing != null)
        {
            return briefing.BriefingJson;
        }

        var result = await GenerateBriefingAsync(incidentId, bankBrand);
        if (!result.Success)
        {
            throw new InvalidOperationException(result.ErrorMessage);
        }

        briefing = await _dbContext.SentinelRegulatorBriefings
            .FirstOrDefaultAsync(rb => rb.IncidentId == incidentId && rb.BankBrand == bankBrand);

        return briefing?.BriefingJson ?? throw new InvalidOperationException("Briefing not found after generation"); // Production: operation guard
    }

    public async Task<RegulatorTarget> GetRegulatorTargetAsync(string bankBrand)
    {
        var config = await _configService.LoadConfigAsync();

        return bankBrand.ToUpperInvariant() switch
        {
            "FNB" => new RegulatorTarget
            {
                BankBrand = BankBrand.Fnb,
                RegulatorName = config.Regulator.FnbRegulatorName,
                Frameworks = config.Regulator.FnbRegulatorFrameworks,
                EmailTo = config.Regulator.FnbRegulatorEmailTo,
                EmailCc = config.Regulator.FnbRegulatorEmailCc,
                WebhookUrl = config.Regulator.FnbRegulatorWebhookUrl,
                TicketUrl = config.Regulator.FnbRegulatorTicketUrl
            },
            "ABSA" => new RegulatorTarget
            {
                BankBrand = BankBrand.Absa,
                RegulatorName = config.Regulator.AbsaRegulatorName,
                Frameworks = config.Regulator.AbsaRegulatorFrameworks,
                EmailTo = config.Regulator.AbsaRegulatorEmailTo,
                EmailCc = config.Regulator.AbsaRegulatorEmailCc,
                WebhookUrl = config.Regulator.AbsaRegulatorWebhookUrl,
                TicketUrl = config.Regulator.AbsaRegulatorTicketUrl
            },
            _ => new RegulatorTarget
            {
                BankBrand = BankBrand.Other,
                RegulatorName = "South African Reserve Bank – Prudential Authority",
                Frameworks = "National Payment System Act; SARB Directives; PA Standards"
            }
        };
    }

    private async Task<RegulatorBriefing> BuildBriefingAsync(
        SentinelInboundIncidentEntity incident,
        string bankBrand,
        RegulatorTarget regulatorTarget)
    {
        var ledgerInferences = await _dbContext.SentinelBankLedgerInferences
            .Where(li => li.IncidentId == incident.Id)
            .ToListAsync();

        var narrativeChanges = await _dbContext.SentinelNarrativeChanges
            .Where(nc => nc.IncidentId == incident.Id)
            .Include(nc => nc.PreviousNarrative)
            .Include(nc => nc.CurrentNarrative)
            .ToListAsync();

        // W6 settlement-truth reporting: project canonical evidence for this
        // payment. Inbound-signal settlement/ledger flags are caller claims —
        // the briefing now carries the true evidence class alongside them.
        var truthReport = await PaymentTruthReporting.ForPaymentsAsync(
            new[] { incident.Uetr, incident.KoreId, incident.Trn }, CancellationToken.None);

        var briefing = new RegulatorBriefing
        {
            BriefingId = Guid.NewGuid().ToString(),
            GeneratedAtUtc = DateTime.UtcNow,
            CanonicalEvidenceClass = truthReport.CanonicalEvidenceClass,
            BeneficiaryCreditVerified = truthReport.BeneficiaryCredited,
            EndToEndVerified = truthReport.EndToEndComplete,
            SettlementTruthNote = truthReport.StoreAvailable
                ? (truthReport.BeneficiaryCredited || truthReport.EndToEndComplete
                    ? $"Canonical evidence class {truthReport.CanonicalEvidenceClass} recorded."
                    : $"No authenticated beneficiary-credit or end-to-end evidence recorded (canonicalEvidenceClass={truthReport.CanonicalEvidenceClass}). Settlement/ledger flags in this briefing are inbound-signal claims, not verified beneficiary credit.")
                : "Canonical payment-truth store unavailable — settlement states in this briefing are UNVERIFIED (fail-closed).",
            Identification = new BriefingIdentification
            {
                Bank = bankBrand,
                Regulator = regulatorTarget.RegulatorName,
                Frameworks = regulatorTarget.Frameworks,
                IncidentId = incident.Id,
                KoreId = incident.KoreId,
                Uetr = incident.Uetr,
                Trn = incident.Trn,
                Amount = incident.Amount,
                Currency = incident.Currency,
                BeneficiaryLegalName = incident.BeneficiaryName
            },
            FactualTimeline = BuildFactualTimeline(incident),
            BreachConditionDescription = BreachConditionText,
            LedgerClassification = BuildLedgerClassification(ledgerInferences),
            CurrentStatus = DetermineCurrentStatus(incident),
            EvidenceIntegrity = new EvidenceIntegrity
            {
                TotalEvidenceItems = incident.Evidence.Count,
                HashAlgorithm = "SHA-256",
                EvidenceChainHeadHash = incident.Evidence
                    .OrderByDescending(e => e.ChainPosition)
                    .FirstOrDefault()?.ContentHash ?? string.Empty
            }
        };

        if (narrativeChanges.Any())
        {
            briefing.NarrativeIntegrityFindings = BuildNarrativeFindings(narrativeChanges);
        }

        return briefing;
    }

    private List<TimelineEvent> BuildFactualTimeline(SentinelInboundIncidentEntity incident)
    {
        var timeline = new List<TimelineEvent>();

        if (incident.SettlementConfirmedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.SettlementConfirmedAtUtc.Value,
                Event = "Settlement Confirmed (inbound-signal claim — unverified)",
                Source = "Inbound Signal"
            });
        }

        if (incident.ArmedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.ArmedAtUtc.Value,
                Event = "Incident Armed",
                Source = "System"
            });
        }

        if (incident.SlaDueAtUtc.HasValue && incident.IsViolation)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.SlaDueAtUtc.Value,
                Event = "SLA Expired",
                Source = "System"
            });
        }

        if (incident.ViolationDetectedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.ViolationDetectedAtUtc.Value,
                Event = "Violation Detected",
                Source = "System"
            });
        }

        foreach (var escalation in incident.Escalations.OrderBy(e => e.CreatedAtUtc))
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = escalation.CreatedAtUtc,
                Event = $"Escalation L{escalation.Level}",
                Source = "System"
            });
        }

        var contradictions = incident.Narratives
            .Where(n => n.Changes.Any(c =>
                c.ChangeType == NarrativeChangeType.Contradiction ||
                c.ChangeType == NarrativeChangeType.DenialAfterAcknowledge))
            .OrderBy(n => n.CapturedAtUtc);

        foreach (var narrative in contradictions)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = narrative.CapturedAtUtc,
                Event = "Narrative Contradiction Detected",
                Source = narrative.Source
            });
        }

        return timeline.OrderBy(t => t.TimestampUtc).ToList();
    }

    private LedgerClassification BuildLedgerClassification(List<SentinelBankLedgerInferenceEntity> inferences)
    {
        if (!inferences.Any())
        {
            return new LedgerClassification
            {
                SuspectedLocations = new List<SuspectedLedgerLocation>
                {
                    new() { LedgerType = LedgerType.IncomingPaymentsControl, ConfidenceScore = 0.6 },
                    new() { LedgerType = LedgerType.Suspense, ConfidenceScore = 0.3 }
                },
                Basis = "System state analysis: funds not posted, not rejected, not frozen"
            };
        }

        return new LedgerClassification
        {
            SuspectedLocations = inferences.Select(i => new SuspectedLedgerLocation
            {
                LedgerType = i.LedgerType,
                ConfidenceScore = i.ConfidenceScore
            }).ToList(),
            Basis = string.Join("; ", inferences.Select(i => i.Basis))
        };
    }

    private NarrativeIntegrityFindings BuildNarrativeFindings(List<SentinelNarrativeChangeEntity> changes)
    {
        var contradictions = changes.Where(c =>
            c.ChangeType == NarrativeChangeType.Contradiction ||
            c.ChangeType == NarrativeChangeType.DenialAfterAcknowledge).ToList();

        var findings = new NarrativeIntegrityFindings
        {
            TotalNarrativeChanges = changes.Count,
            ContradictionsDetected = contradictions.Count,
            Examples = new List<NarrativeContradictionExample>()
        };

        foreach (var contradiction in contradictions.Take(3))
        {
            if (contradiction.PreviousNarrative != null && contradiction.CurrentNarrative != null)
            {
                findings.Examples.Add(new NarrativeContradictionExample
                {
                    TimestampA = contradiction.PreviousNarrative.CapturedAtUtc,
                    StatementA = TruncateText(contradiction.PreviousNarrative.Text, 100),
                    TimestampB = contradiction.CurrentNarrative.CapturedAtUtc,
                    StatementB = TruncateText(contradiction.CurrentNarrative.Text, 100),
                    Classification = contradiction.ChangeType,
                    ConfidenceScore = contradiction.ConfidenceScore
                });
            }
        }

        return findings;
    }

    private string DetermineCurrentStatus(SentinelInboundIncidentEntity incident)
    {
        if (incident.LedgerPosted)
            return "Resolved – Posted";
        if (incident.RejectReturned)
            return "Resolved – Rejected";
        if (incident.FreezeNoticeServed)
            return "Resolved – Legally Frozen";
        return "Unresolved – Funds Not Posted";
    }

    private byte[] GenerateBriefingPdf(RegulatorBriefing briefing, SentinelInboundIncidentEntity incident)
    {
        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(30);
                page.DefaultTextStyle(x => x.FontSize(9));

                page.Header().Element(header =>
                {
                    header.Column(col =>
                    {
                        col.Item().Text("REGULATOR BRIEFING").Bold().FontSize(16).AlignCenter();
                        col.Item().Text("Settlement Confirmed – Funds Not Posted").FontSize(11).AlignCenter();
                        col.Item().PaddingTop(5).Text($"Generated: {briefing.GeneratedAtUtc:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8).AlignCenter();
                    });
                });

                page.Content().Element(content =>
                {
                    content.PaddingVertical(15).Column(col =>
                    {
                        col.Item().Element(e => RenderSection1Identification(e, briefing));
                        col.Item().PaddingTop(15).Element(e => RenderSection2Timeline(e, briefing));
                        col.Item().PaddingTop(15).Element(e => RenderSection3BreachCondition(e, briefing));
                        col.Item().PaddingTop(15).Element(e => RenderSection4LedgerClassification(e, briefing));

                        if (briefing.NarrativeIntegrityFindings != null)
                        {
                            col.Item().PaddingTop(15).Element(e => RenderSection5NarrativeFindings(e, briefing));
                        }

                        col.Item().PaddingTop(15).Element(e => RenderSection6CurrentStatus(e, briefing));
                        col.Item().PaddingTop(15).Element(e => RenderSection7EvidenceIntegrity(e, briefing));
                    });
                });

                page.Footer().Element(footer =>
                {
                    footer.Column(col =>
                    {
                        col.Item().LineHorizontal(0.5f);
                        col.Item().PaddingTop(5).Row(row =>
                        {
                            row.RelativeItem().Text($"Briefing ID: {briefing.BriefingId}").FontSize(7);
                            row.ConstantItem(100).AlignRight().Text(text =>
                            {
                                text.DefaultTextStyle(x => x.FontSize(8));
                                text.Span("Page ");
                                text.CurrentPageNumber();
                                text.Span(" of ");
                                text.TotalPages();
                            });
                        });
                    });
                });
            });
        });

        using var stream = new MemoryStream();
        document.GeneratePdf(stream);
        return stream.ToArray();
    }

    private void RenderSection1Identification(IContainer container, RegulatorBriefing briefing)
    {
        container.Border(1).Padding(10).Column(col =>
        {
            col.Item().Text("SECTION 1 — IDENTIFICATION").Bold().FontSize(11);
            col.Item().PaddingTop(8).Row(row =>
            {
                row.RelativeItem().Column(c =>
                {
                    c.Item().Text($"Bank: {briefing.Identification.Bank}").Bold();
                    c.Item().Text($"Regulator: {briefing.Identification.Regulator}");
                    c.Item().Text($"Frameworks: {briefing.Identification.Frameworks}").FontSize(8);
                });
            });
            col.Item().PaddingTop(8).Row(row =>
            {
                row.RelativeItem().Column(c =>
                {
                    c.Item().Text($"Incident ID: {briefing.Identification.IncidentId}");
                    c.Item().Text($"KoreID: {briefing.Identification.KoreId}");
                    c.Item().Text($"UETR: {briefing.Identification.Uetr ?? "N/A"}");
                    c.Item().Text($"TRN: {briefing.Identification.Trn ?? "N/A"}");
                });
                row.RelativeItem().Column(c =>
                {
                    c.Item().Text($"Amount: {briefing.Identification.Currency} {briefing.Identification.Amount:N2}").Bold();
                    c.Item().Text($"Beneficiary: {briefing.Identification.BeneficiaryLegalName ?? "N/A"}");
                });
            });
        });
    }

    private void RenderSection2Timeline(IContainer container, RegulatorBriefing briefing)
    {
        container.Border(1).Padding(10).Column(col =>
        {
            col.Item().Text("SECTION 2 — FACTUAL TIMELINE (UTC)").Bold().FontSize(11);
            col.Item().PaddingTop(8).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(150);
                    columns.RelativeColumn();
                    columns.ConstantColumn(80);
                });

                table.Header(header =>
                {
                    header.Cell().Text("Timestamp").Bold();
                    header.Cell().Text("Event").Bold();
                    header.Cell().Text("Source").Bold();
                });

                foreach (var evt in briefing.FactualTimeline)
                {
                    table.Cell().Text(evt.TimestampUtc.ToString("yyyy-MM-dd HH:mm:ss"));
                    table.Cell().Text(evt.Event);
                    table.Cell().Text(evt.Source);
                }
            });
        });
    }

    private void RenderSection3BreachCondition(IContainer container, RegulatorBriefing briefing)
    {
        container.Border(1).Padding(10).Column(col =>
        {
            col.Item().Text("SECTION 3 — BREACH CONDITION DESCRIPTION").Bold().FontSize(11);
            col.Item().PaddingTop(8).Text(briefing.BreachConditionDescription).Italic();
        });
    }

    private void RenderSection4LedgerClassification(IContainer container, RegulatorBriefing briefing)
    {
        container.Border(1).Padding(10).Column(col =>
        {
            col.Item().Text("SECTION 4 — LEDGER CLASSIFICATION (BEST-EFFORT)").Bold().FontSize(11);
            col.Item().PaddingTop(8).Text("Suspected ledger location(s):").Bold();

            foreach (var loc in briefing.LedgerClassification.SuspectedLocations)
            {
                col.Item().Text($"  • {loc.LedgerType}: {loc.ConfidenceScore:P0} confidence");
            }

            col.Item().PaddingTop(5).Text($"Basis: {briefing.LedgerClassification.Basis}").FontSize(8);
        });
    }

    private void RenderSection5NarrativeFindings(IContainer container, RegulatorBriefing briefing)
    {
        var findings = briefing.NarrativeIntegrityFindings!;

        container.Border(1).Padding(10).Column(col =>
        {
            col.Item().Text("SECTION 5 — NARRATIVE INTEGRITY FINDINGS").Bold().FontSize(11);
            col.Item().PaddingTop(8).Column(c =>
            {
                c.Item().Text($"Total narrative changes detected: {findings.TotalNarrativeChanges}");
                c.Item().Text($"Contradictions detected: {findings.ContradictionsDetected}").Bold();
            });

            if (findings.Examples.Any())
            {
                col.Item().PaddingTop(8).Text("Examples:").Bold();
                foreach (var example in findings.Examples)
                {
                    col.Item().PaddingTop(5).Border(0.5f).Padding(5).Column(ex =>
                    {
                        ex.Item().Text($"Timestamp A ({example.TimestampA:HH:mm:ss}): \"{example.StatementA}\"").FontSize(8);
                        ex.Item().Text($"Timestamp B ({example.TimestampB:HH:mm:ss}): \"{example.StatementB}\"").FontSize(8);
                        ex.Item().Text($"Classification: {example.Classification} | Confidence: {example.ConfidenceScore:P0}").FontSize(8).Bold();
                    });
                }
            }
        });
    }

    private void RenderSection6CurrentStatus(IContainer container, RegulatorBriefing briefing)
    {
        container.Border(1).Padding(10).Column(col =>
        {
            col.Item().Text("SECTION 6 — CURRENT STATUS").Bold().FontSize(11);
            col.Item().PaddingTop(8).Text(briefing.CurrentStatus).Bold().FontSize(12);
            // W6: canonical settlement-truth annotation — resolution labels
            // reflect incident workflow state, not verified beneficiary credit.
            col.Item().PaddingTop(6).Text($"Canonical evidence class: {briefing.CanonicalEvidenceClass} | Beneficiary credit verified: {(briefing.BeneficiaryCreditVerified ? "YES" : "NO")} | End-to-end verified: {(briefing.EndToEndVerified ? "YES" : "NO")}").FontSize(8);
            col.Item().Text(briefing.SettlementTruthNote).FontSize(8);
        });
    }

    private void RenderSection7EvidenceIntegrity(IContainer container, RegulatorBriefing briefing)
    {
        container.Border(1).Padding(10).Column(col =>
        {
            col.Item().Text("SECTION 7 — EVIDENCE INTEGRITY").Bold().FontSize(11);
            col.Item().PaddingTop(8).Column(c =>
            {
                c.Item().Text($"Total evidence items: {briefing.EvidenceIntegrity.TotalEvidenceItems}");
                c.Item().Text($"Hash algorithm: {briefing.EvidenceIntegrity.HashAlgorithm}");
                c.Item().Text($"Evidence chain head hash:").Bold();
                c.Item().Text(briefing.EvidenceIntegrity.EvidenceChainHeadHash).FontSize(7);
            });
            col.Item().PaddingTop(8).Text(briefing.EvidenceIntegrity.IntegrityStatement).Italic().FontSize(8);
        });
    }

    private int GetNextChainPosition(long incidentId)
    {
        var maxPosition = _dbContext.SentinelInboundEvidence
            .Where(e => e.IncidentId == incidentId)
            .Max(e => (int?)e.ChainPosition) ?? 0;

        return maxPosition + 1;
    }

    private static string TruncateText(string text, int maxLength)
    {
        if (string.IsNullOrEmpty(text)) return string.Empty; // Production: empty string return
        return text.Length <= maxLength ? text : text[..maxLength] + "...";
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
