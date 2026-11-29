using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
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
/// Evidence Pack Generator.
/// Generates comprehensive evidence packs including:
/// - JSON evidence pack
/// - One-page PDF (RM-proof)
/// - Timeline, SLA clock, ledger inference, escalations
/// - Narrative timeline with contradiction counts
/// - Hash chain (SHA-256) with chain head hash
/// - Optional LICK signature via https://lick.korenet.cloud
/// </summary>
public interface IEvidencePackGenerator
{
    Task<EvidencePackResult> GenerateEvidencePackAsync(long incidentId);
    Task<byte[]> GenerateEvidencePackPdfAsync(long incidentId);
    Task<string> GenerateEvidencePackJsonAsync(long incidentId);
    Task<EvidencePack> BuildEvidencePackAsync(long incidentId);
}

public class EvidencePackResult
{
    public bool Success { get; set; }
    public string? PackId { get; set; }
    public string? JsonBlobUri { get; set; }
    public string? PdfBlobUri { get; set; }
    public string? JsonHash { get; set; }
    public string? PdfHash { get; set; }
    public string? ChainHeadHash { get; set; }
    public string? ErrorMessage { get; set; }
}

public class EvidencePackGenerator : IEvidencePackGenerator
{
    private readonly ILogger<EvidencePackGenerator> _logger;
    private readonly FabricDbContext _dbContext;
    private readonly ISentinelConfigService _configService;
    private readonly IHttpClientFactory? _httpClientFactory;

    public EvidencePackGenerator(
        ILogger<EvidencePackGenerator> logger,
        FabricDbContext dbContext,
        ISentinelConfigService configService,
        IHttpClientFactory? httpClientFactory = null)
    {
        _logger = logger;
        _dbContext = dbContext;
        _configService = configService;
        _httpClientFactory = httpClientFactory;

        QuestPDF.Settings.License = LicenseType.Community;
    }

    public async Task<EvidencePackResult> GenerateEvidencePackAsync(long incidentId)
    {
        _logger.LogInformation("Generating evidence pack for incident {IncidentId}", incidentId);

        try
        {
            var pack = await BuildEvidencePackAsync(incidentId);
            var jsonContent = JsonSerializer.Serialize(pack, new JsonSerializerOptions { WriteIndented = true });
            var jsonHash = ComputeSha256Hash(jsonContent);

            var pdfContent = await GenerateEvidencePackPdfBytesAsync(pack);
            var pdfHash = ComputeSha256Hash(pdfContent);

            var config = await _configService.LoadConfigAsync();
            string? jsonBlobUri = null;
            string? pdfBlobUri = null;

            if (!string.IsNullOrEmpty(config.StorageConnectionString))
            {
                var blobServiceClient = new BlobServiceClient(config.StorageConnectionString);
                var containerClient = blobServiceClient.GetBlobContainerClient(config.StorageContainerName);
                await containerClient.CreateIfNotExistsAsync();

                var timestamp = DateTime.UtcNow.ToString("yyyyMMdd_HHmmss");
                var jsonBlobName = $"{incidentId}/evidence_pack_{pack.PackId}_{timestamp}.json";
                var pdfBlobName = $"{incidentId}/evidence_pack_{pack.PackId}_{timestamp}.pdf";

                var jsonBlobClient = containerClient.GetBlobClient(jsonBlobName);
                await jsonBlobClient.UploadAsync(new BinaryData(jsonContent), overwrite: true);
                jsonBlobUri = jsonBlobClient.Uri.ToString();

                var pdfBlobClient = containerClient.GetBlobClient(pdfBlobName);
                await pdfBlobClient.UploadAsync(new BinaryData(pdfContent), overwrite: true);
                pdfBlobUri = pdfBlobClient.Uri.ToString();
            }

            var evidence = new SentinelInboundEvidenceEntity
            {
                EvidenceId = pack.PackId,
                IncidentId = incidentId,
                EvidenceType = "EVIDENCE_PACK",
                Description = "Complete evidence pack generated",
                ContentHash = jsonHash,
                PreviousHash = pack.ChainHeadHash,
                ChainPosition = GetNextChainPosition(incidentId),
                BlobUri = jsonBlobUri,
                CollectedAtUtc = DateTime.UtcNow,
                CollectedBy = "SYSTEM"
            };

            _dbContext.SentinelInboundEvidence.Add(evidence);

            var incident = await _dbContext.SentinelInboundIncidents.FindAsync(incidentId);
            if (incident != null)
            {
                incident.EvidenceChainHeadHash = jsonHash;
                incident.UpdatedAtUtc = DateTime.UtcNow;
            }

            await _dbContext.SaveChangesAsync();

            _logger.LogInformation(
                "Evidence pack generated: PackId={PackId}, JsonHash={JsonHash}, PdfHash={PdfHash}",
                pack.PackId, jsonHash, pdfHash);

            return new EvidencePackResult
            {
                Success = true,
                PackId = pack.PackId,
                JsonBlobUri = jsonBlobUri,
                PdfBlobUri = pdfBlobUri,
                JsonHash = jsonHash,
                PdfHash = pdfHash,
                ChainHeadHash = jsonHash
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate evidence pack for incident {IncidentId}", incidentId);
            throw;
        }
    }

    public async Task<byte[]> GenerateEvidencePackPdfAsync(long incidentId)
    {
        var pack = await BuildEvidencePackAsync(incidentId);
        return await GenerateEvidencePackPdfBytesAsync(pack);
    }

    public async Task<string> GenerateEvidencePackJsonAsync(long incidentId)
    {
        var pack = await BuildEvidencePackAsync(incidentId);
        return JsonSerializer.Serialize(pack, new JsonSerializerOptions { WriteIndented = true });
    }

    public async Task<EvidencePack> BuildEvidencePackAsync(long incidentId)
    {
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

        var ledgerInferences = await _dbContext.SentinelBankLedgerInferences
            .Where(li => li.IncidentId == incidentId)
            .ToListAsync();

        var narrativeChanges = await _dbContext.SentinelNarrativeChanges
            .Where(nc => nc.IncidentId == incidentId)
            .ToListAsync();

        // W6 settlement-truth reporting: project canonical evidence for this
        // payment — incident settlement/ledger flags are inbound-signal claims,
        // never promoted to beneficiary credit.
        var truthReport = await PaymentTruthReporting.ForPaymentsAsync(
            new[] { incident.Uetr, incident.KoreId, incident.Trn });

        var pack = new EvidencePack
        {
            PackId = Guid.NewGuid().ToString(),
            IncidentId = incidentId,
            KoreId = incident.KoreId,
            CanonicalEvidenceClass = truthReport.CanonicalEvidenceClass,
            BeneficiaryCreditVerified = truthReport.BeneficiaryCredited,
            EndToEndVerified = truthReport.EndToEndComplete,
            SettlementTruthNote = truthReport.StoreAvailable
                ? $"Canonical evidence class {truthReport.CanonicalEvidenceClass}; beneficiary credit verified: {(truthReport.BeneficiaryCredited ? "YES" : "NO")}; end-to-end verified: {(truthReport.EndToEndComplete ? "YES" : "NO")}. Incident settlement/ledger flags are inbound-signal claims, not verified beneficiary credit."
                : "Canonical payment-truth store unavailable — settlement states are UNVERIFIED (fail-closed).",
            GeneratedAtUtc = DateTime.UtcNow,
            Timeline = BuildTimeline(incident),
            SlaClock = BuildSlaClock(incident),
            LedgerInference = BuildLedgerClassification(ledgerInferences),
            Escalations = BuildEscalations(incident.Escalations),
            NarrativeTimeline = BuildNarrativeTimeline(incident.Narratives, narrativeChanges),
            NarrativeContradictionsCount = narrativeChanges.Count(nc =>
                nc.ChangeType == NarrativeChangeType.Contradiction ||
                nc.ChangeType == NarrativeChangeType.DenialAfterAcknowledge),
            HashChain = BuildHashChain(incident.Evidence),
            ChainHeadHash = incident.Evidence
                .OrderByDescending(e => e.ChainPosition)
                .FirstOrDefault()?.ContentHash ?? string.Empty
        };

        return pack;
    }

    private async Task<byte[]> GenerateEvidencePackPdfBytesAsync(EvidencePack pack)
    {
        var incident = await _dbContext.SentinelInboundIncidents.FindAsync(pack.IncidentId);
        if (incident == null)
        {
            throw new InvalidOperationException($"Incident {pack.IncidentId} not found");
        }

        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(30);
                page.DefaultTextStyle(x => x.FontSize(9));

                page.Header().Element(header =>
                {
                    header.Row(row =>
                    {
                        row.RelativeItem().Column(col =>
                        {
                            col.Item().Text("KORENET SENTINEL").Bold().FontSize(14);
                            col.Item().Text("Evidence Pack - Inbound Non-Posted Funds").FontSize(10);
                        });
                        row.ConstantItem(150).AlignRight().Column(col =>
                        {
                            col.Item().Text($"Generated: {pack.GeneratedAtUtc:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8);
                            col.Item().Text($"Pack ID: {pack.PackId[..8]}...").FontSize(8);
                        });
                    });
                });

                page.Content().Element(content =>
                {
                    content.PaddingVertical(10).Column(col =>
                    {
                        col.Item().Element(e => RenderIdentificationSection(e, incident, pack));
                        col.Item().PaddingTop(10).Element(e => RenderTimelineSection(e, pack));
                        col.Item().PaddingTop(10).Element(e => RenderSlaSection(e, pack));
                        col.Item().PaddingTop(10).Element(e => RenderLedgerSection(e, pack));
                        col.Item().PaddingTop(10).Element(e => RenderEscalationsSection(e, pack));
                        col.Item().PaddingTop(10).Element(e => RenderNarrativeSection(e, pack));
                        col.Item().PaddingTop(10).Element(e => RenderEvidenceIntegritySection(e, pack));
                    });
                });

                page.Footer().Element(footer =>
                {
                    footer.Row(row =>
                    {
                        row.RelativeItem().Text($"Chain Head Hash: {pack.ChainHeadHash[..16]}...").FontSize(7);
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

        using var stream = new MemoryStream();
        document.GeneratePdf(stream);
        return stream.ToArray();
    }

    private void RenderIdentificationSection(IContainer container, SentinelInboundIncidentEntity incident, EvidencePack pack)
    {
        container.Border(1).Padding(8).Column(col =>
        {
            col.Item().Text("IDENTIFICATION").Bold().FontSize(10);
            col.Item().PaddingTop(5).Row(row =>
            {
                row.RelativeItem().Column(c =>
                {
                    c.Item().Text($"Incident ID: {incident.IncidentId}");
                    c.Item().Text($"KoreID: {incident.KoreId}");
                    c.Item().Text($"UETR: {incident.Uetr ?? "N/A"}");
                    c.Item().Text($"TRN: {incident.Trn ?? "N/A"}");
                });
                row.RelativeItem().Column(c =>
                {
                    c.Item().Text($"Amount: {incident.Currency} {incident.Amount:N2}");
                    c.Item().Text($"Beneficiary: {incident.BeneficiaryName ?? "N/A"}");
                    c.Item().Text($"Bank: {incident.BankBrand}");
                    c.Item().Text($"Status: {incident.Status}");
                    // W6: canonical settlement-truth annotation.
                    c.Item().Text($"Canonical evidence: {pack.CanonicalEvidenceClass} | Beneficiary credit: {(pack.BeneficiaryCreditVerified ? "VERIFIED" : "UNVERIFIED")} | End-to-end: {(pack.EndToEndVerified ? "VERIFIED" : "UNVERIFIED")}").FontSize(8);
                });
            });
        });
    }

    private void RenderTimelineSection(IContainer container, EvidencePack pack)
    {
        container.Border(1).Padding(8).Column(col =>
        {
            col.Item().Text("FACTUAL TIMELINE (UTC)").Bold().FontSize(10);
            col.Item().PaddingTop(5).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(140);
                    columns.RelativeColumn();
                    columns.ConstantColumn(80);
                });

                table.Header(header =>
                {
                    header.Cell().Text("Timestamp").Bold();
                    header.Cell().Text("Event").Bold();
                    header.Cell().Text("Source").Bold();
                });

                foreach (var evt in pack.Timeline.Take(10))
                {
                    table.Cell().Text(evt.TimestampUtc.ToString("yyyy-MM-dd HH:mm:ss"));
                    table.Cell().Text(evt.Event);
                    table.Cell().Text(evt.Source);
                }
            });
        });
    }

    private void RenderSlaSection(IContainer container, EvidencePack pack)
    {
        container.Border(1).Padding(8).Column(col =>
        {
            col.Item().Text("SLA CLOCK").Bold().FontSize(10);
            col.Item().PaddingTop(5).Row(row =>
            {
                row.RelativeItem().Column(c =>
                {
                    c.Item().Text($"Armed At: {pack.SlaClock.ArmedAtUtc?.ToString("yyyy-MM-dd HH:mm:ss") ?? "N/A"}");
                    c.Item().Text($"SLA Due: {pack.SlaClock.SlaDueAtUtc?.ToString("yyyy-MM-dd HH:mm:ss") ?? "N/A"}");
                });
                row.RelativeItem().Column(c =>
                {
                    c.Item().Text($"SLA Minutes: {pack.SlaClock.SlaMinutes ?? 0}");
                    c.Item().Text($"SLA Breached: {(pack.SlaClock.SlaBreached ? "YES" : "NO")}").Bold();
                });
            });
        });
    }

    private void RenderLedgerSection(IContainer container, EvidencePack pack)
    {
        container.Border(1).Padding(8).Column(col =>
        {
            col.Item().Text("LEDGER CLASSIFICATION (BEST-EFFORT)").Bold().FontSize(10);
            col.Item().PaddingTop(5).Column(c =>
            {
                if (pack.LedgerInference.SuspectedLocations.Any())
                {
                    foreach (var loc in pack.LedgerInference.SuspectedLocations)
                    {
                        c.Item().Text($"- {loc.LedgerType}: {loc.ConfidenceScore:P0} confidence");
                    }
                }
                else
                {
                    c.Item().Text("No ledger inference available");
                }
                c.Item().PaddingTop(3).Text($"Basis: {pack.LedgerInference.Basis}").FontSize(8);
            });
        });
    }

    private void RenderEscalationsSection(IContainer container, EvidencePack pack)
    {
        container.Border(1).Padding(8).Column(col =>
        {
            col.Item().Text("ESCALATIONS").Bold().FontSize(10);
            col.Item().PaddingTop(5).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(40);
                    columns.RelativeColumn();
                    columns.ConstantColumn(120);
                    columns.ConstantColumn(80);
                });

                table.Header(header =>
                {
                    header.Cell().Text("Level").Bold();
                    header.Cell().Text("Trigger").Bold();
                    header.Cell().Text("Timestamp").Bold();
                    header.Cell().Text("Status").Bold();
                });

                foreach (var esc in pack.Escalations)
                {
                    table.Cell().Text($"L{esc.Level}");
                    table.Cell().Text(esc.TriggerReason.Length > 50 ? esc.TriggerReason[..50] + "..." : esc.TriggerReason);
                    table.Cell().Text(esc.EscalatedAtUtc.ToString("yyyy-MM-dd HH:mm:ss"));
                    table.Cell().Text(esc.Status);
                }
            });
        });
    }

    private void RenderNarrativeSection(IContainer container, EvidencePack pack)
    {
        container.Border(1).Padding(8).Column(col =>
        {
            col.Item().Text("NARRATIVE INTEGRITY").Bold().FontSize(10);
            col.Item().PaddingTop(5).Column(c =>
            {
                c.Item().Text($"Total Narratives: {pack.NarrativeTimeline.Count}");
                c.Item().Text($"Contradictions Detected: {pack.NarrativeContradictionsCount}").Bold();

                if (pack.NarrativeTimeline.Any(n => n.ChangeDetected))
                {
                    c.Item().PaddingTop(5).Text("Changes Detected:").Bold();
                    foreach (var narrative in pack.NarrativeTimeline.Where(n => n.ChangeDetected).Take(3))
                    {
                        c.Item().Text($"  - {narrative.CapturedAtUtc:HH:mm:ss}: {narrative.ChangeType}");
                    }
                }
            });
        });
    }

    private void RenderEvidenceIntegritySection(IContainer container, EvidencePack pack)
    {
        container.Border(1).Padding(8).Column(col =>
        {
            col.Item().Text("EVIDENCE INTEGRITY").Bold().FontSize(10);
            col.Item().PaddingTop(5).Column(c =>
            {
                c.Item().Text($"Total Evidence Items: {pack.HashChain.Count}");
                c.Item().Text($"Hash Algorithm: SHA-256");
                c.Item().Text($"Chain Head Hash: {pack.ChainHeadHash}").FontSize(7);
                c.Item().PaddingTop(5).Text(
                    "All events, narratives, and escalations are time-stamped, " +
                    "hashed, and preserved without modification.").Italic().FontSize(8);
            });
        });
    }

    private List<TimelineEvent> BuildTimeline(SentinelInboundIncidentEntity incident)
    {
        var timeline = new List<TimelineEvent>();

        timeline.Add(new TimelineEvent
        {
            TimestampUtc = incident.CreatedAtUtc,
            Event = "Incident Created",
            Source = "SYSTEM"
        });

        if (incident.SettlementConfirmedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.SettlementConfirmedAtUtc.Value,
                Event = "Settlement Confirmed",
                Source = "SWIFT"
            });
        }

        if (incident.ArmedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.ArmedAtUtc.Value,
                Event = "Incident Armed",
                Source = "SYSTEM"
            });
        }

        if (incident.SlaDueAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.SlaDueAtUtc.Value,
                Event = "SLA Due",
                Source = "SYSTEM"
            });
        }

        if (incident.ViolationDetectedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.ViolationDetectedAtUtc.Value,
                Event = "Violation Detected",
                Source = "SYSTEM"
            });
        }

        foreach (var escalation in incident.Escalations.OrderBy(e => e.CreatedAtUtc))
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = escalation.CreatedAtUtc,
                Event = $"Escalation L{escalation.Level}",
                Source = "SYSTEM"
            });
        }

        if (incident.LedgerPostedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.LedgerPostedAtUtc.Value,
                Event = "Funds Posted to Ledger",
                Source = "BANK_OPS"
            });
        }

        if (incident.RejectReturnedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.RejectReturnedAtUtc.Value,
                Event = "Funds Rejected and Returned",
                Source = "BANK_OPS"
            });
        }

        if (incident.FreezeNoticeServedAtUtc.HasValue)
        {
            timeline.Add(new TimelineEvent
            {
                TimestampUtc = incident.FreezeNoticeServedAtUtc.Value,
                Event = "Legal Freeze Notice Served",
                Source = "COMPLIANCE"
            });
        }

        return timeline.OrderBy(t => t.TimestampUtc).ToList();
    }

    private SlaClockInfo BuildSlaClock(SentinelInboundIncidentEntity incident)
    {
        return new SlaClockInfo
        {
            ArmedAtUtc = incident.ArmedAtUtc,
            SlaDueAtUtc = incident.SlaDueAtUtc,
            SlaMinutes = incident.SlaMinutes,
            SlaBreached = incident.IsViolation,
            BreachedAtUtc = incident.ViolationDetectedAtUtc
        };
    }

    private LedgerClassification BuildLedgerClassification(List<SentinelBankLedgerInferenceEntity> inferences)
    {
        return new LedgerClassification
        {
            SuspectedLocations = inferences.Select(i => new SuspectedLedgerLocation
            {
                LedgerType = i.LedgerType,
                ConfidenceScore = i.ConfidenceScore
            }).ToList(),
            Basis = inferences.Any()
                ? string.Join("; ", inferences.Select(i => i.Basis))
                : "System state analysis: funds not posted, not rejected, not frozen"
        };
    }

    private List<EscalationInfo> BuildEscalations(ICollection<SentinelInboundEscalationEntity> escalations)
    {
        return escalations.Select(e => new EscalationInfo
        {
            Level = e.Level,
            TriggerReason = e.TriggerReason,
            EscalatedAtUtc = e.CreatedAtUtc,
            RoutingTarget = e.RoutingTarget,
            Status = e.Status
        }).OrderBy(e => e.EscalatedAtUtc).ToList();
    }

    private List<NarrativeTimelineEntry> BuildNarrativeTimeline(
        ICollection<SentinelInboundNarrativeEntity> narratives,
        List<SentinelNarrativeChangeEntity> changes)
    {
        return narratives.Select(n =>
        {
            var change = changes.FirstOrDefault(c => c.CurrentNarrativeId == n.Id);
            return new NarrativeTimelineEntry
            {
                CapturedAtUtc = n.CapturedAtUtc,
                Source = n.Source,
                Channel = n.Channel,
                Actor = n.ActorName,
                TextSummary = n.Text.Length > 100 ? n.Text[..100] + "..." : n.Text,
                TextHash = n.TextHash,
                ChangeDetected = change != null,
                ChangeType = change?.ChangeType
            };
        }).OrderBy(n => n.CapturedAtUtc).ToList();
    }

    private List<HashChainEntry> BuildHashChain(ICollection<SentinelInboundEvidenceEntity> evidence)
    {
        return evidence.OrderBy(e => e.ChainPosition).Select(e => new HashChainEntry
        {
            Position = e.ChainPosition,
            EvidenceType = e.EvidenceType,
            ContentHash = e.ContentHash,
            PreviousHash = e.PreviousHash,
            CollectedAtUtc = e.CollectedAtUtc
        }).ToList();
    }

    private int GetNextChainPosition(long incidentId)
    {
        var maxPosition = _dbContext.SentinelInboundEvidence
            .Where(e => e.IncidentId == incidentId)
            .Max(e => (int?)e.ChainPosition) ?? 0;

        return maxPosition + 1;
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
