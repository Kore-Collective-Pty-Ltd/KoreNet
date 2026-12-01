using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using Fabric.Data.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Production implementation of incident pack generation.
/// Generates RM-proof JSON and PDF documentation for bank escalations.
/// PDF content follows strict guidelines: NO accusations, NO internal jargon.
/// </summary>
public class IncidentPackService : IIncidentPackService
{
    private readonly FabricDbContext _dbContext;
    private readonly ILogger<IncidentPackService> _logger;

    public IncidentPackService(
        FabricDbContext dbContext,
        ILogger<IncidentPackService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;

        // Configure QuestPDF license (Community license for open source)
        QuestPDF.Settings.License = LicenseType.Community;
    }

    /// <inheritdoc />
    public async Task<IncidentPack> GenerateIncidentPackAsync(
        Guid transactionId,
        int escalationTier,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation(
            "Generating incident pack for transaction {TransactionId}, tier {Tier}",
            transactionId, escalationTier);

        var transaction = await _dbContext.SentinelTransactions
            .Include(t => t.StateTransitions)
            .Include(t => t.ExternalObservations)
            .Include(t => t.ExpectedEvidences)
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        if (transaction == null)
        {
            throw new InvalidOperationException($"Transaction {transactionId} not found");
        }

        var now = DateTime.UtcNow;

        // Build pack components
        var transactionSummary = BuildTransactionSummary(transaction);
        var stateTimelineJson = await BuildStateTimelineJsonAsync(transactionId, cancellationToken);
        var evidenceTableJson = await BuildEvidenceTableJsonAsync(transactionId, cancellationToken);
        var missingEvidenceJson = await BuildMissingEvidenceJsonAsync(transactionId, cancellationToken);

        var missingEvidence = await _dbContext.SentinelExpectedEvidences
            .Where(e => e.TransactionId == transactionId && e.Status == ExpectedEvidenceStatus.MISSED)
            .ToListAsync(cancellationToken);

        var factualAsk = GenerateFactualAsk(transaction, missingEvidence);

        // Build JSON content
        var jsonContent = JsonSerializer.Serialize(new
        {
            packVersion = "1.0",
            generatedAt = now,
            escalationTier = escalationTier,
            transaction = new
            {
                id = transaction.Id,
                koreId = transaction.KoreId,
                amount = transaction.Amount,
                currency = transaction.Currency,
                railType = transaction.RailType.ToString(),
                direction = transaction.Direction.ToString(),
                currentState = transaction.CurrentState.ToString(),
                externalReference = transaction.ExternalPrimaryReference,
                createdAt = transaction.CreatedAt
            },
            summary = transactionSummary,
            stateTimeline = JsonSerializer.Deserialize<object>(stateTimelineJson),
            evidenceTable = JsonSerializer.Deserialize<object>(evidenceTableJson),
            missingEvidence = JsonSerializer.Deserialize<object>(missingEvidenceJson),
            factualAsk = factualAsk
        }, new JsonSerializerOptions { WriteIndented = true });

        // Compute pack hash
        var packHash = ComputePackHash(jsonContent);

        // Create incident pack entity
        var pack = new IncidentPack
        {
            Id = Guid.NewGuid(),
            TransactionId = transactionId,
            PackType = GetPackTypeForTier(escalationTier),
            EscalationTier = escalationTier,
            GeneratedAt = now,
            PackHash = packHash,
            JsonContent = jsonContent,
            TransactionSummary = transactionSummary,
            StateTimelineJson = stateTimelineJson,
            EvidenceTableJson = evidenceTableJson,
            MissingEvidenceJson = missingEvidenceJson,
            FactualAsk = factualAsk,
            CorrelationId = transaction.CorrelationId,
            CreatedAt = now
        };

        // Generate PDF
        var pdfContent = await GeneratePdfAsync(pack, cancellationToken);
        pack.PdfContent = pdfContent;
        pack.PdfSizeBytes = pdfContent.Length;

        _dbContext.SentinelIncidentPacks.Add(pack);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation(
            "Generated incident pack {PackId} for transaction {TransactionId}",
            pack.Id, transactionId);

        return pack;
    }

    private string GetPackTypeForTier(int tier)
    {
        return tier switch
        {
            0 => "OBSERVATION",
            1 => "TECHNICAL_INQUIRY",
            2 => "OPERATIONS_EVIDENCE",
            3 => "COMPLIANCE_NOTICE",
            4 => "EXECUTIVE_BRIEF",
            5 => "REGULATORY_PACK",
            _ => "STANDARD"
        };
    }

    /// <inheritdoc />
    public async Task<byte[]> GeneratePdfAsync(
        IncidentPack incidentPack,
        CancellationToken cancellationToken = default)
    {
        var transaction = await _dbContext.SentinelTransactions
            .FirstOrDefaultAsync(t => t.Id == incidentPack.TransactionId, cancellationToken);

        var stateTimeline = JsonSerializer.Deserialize<List<StateTimelineEntry>>(
            incidentPack.StateTimelineJson) ?? new List<StateTimelineEntry>();

        var evidenceTable = JsonSerializer.Deserialize<List<EvidenceTableEntry>>(
            incidentPack.EvidenceTableJson) ?? new List<EvidenceTableEntry>();

        var missingEvidence = JsonSerializer.Deserialize<List<MissingEvidenceEntry>>(
            incidentPack.MissingEvidenceJson) ?? new List<MissingEvidenceEntry>();

        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(40);
                page.DefaultTextStyle(x => x.FontSize(10));

                page.Header().Element(ComposeHeader);
                page.Content().Element(c => ComposeContent(c, incidentPack, transaction, stateTimeline, evidenceTable, missingEvidence));
                page.Footer().Element(ComposeFooter);
            });
        });

        using var stream = new MemoryStream();
        document.GeneratePdf(stream);
        return stream.ToArray();
    }

    private void ComposeHeader(IContainer container)
    {
        container.Row(row =>
        {
            row.RelativeItem().Column(column =>
            {
                column.Item().Text("KORE COLLECTIVE (PTY) LTD")
                    .Bold().FontSize(14);
                column.Item().Text("Registration: 2020/118214/07")
                    .FontSize(8);
                column.Item().Text("Transaction Inquiry Pack")
                    .FontSize(12).SemiBold();
            });

            row.ConstantItem(100).AlignRight().Text(text =>
            {
                text.Span("Generated: ").FontSize(8);
                text.Span(DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm UTC")).FontSize(8);
            });
        });
    }

    private void ComposeContent(
        IContainer container,
        IncidentPack pack,
        SentinelTransaction? transaction,
        List<StateTimelineEntry> stateTimeline,
        List<EvidenceTableEntry> evidenceTable,
        List<MissingEvidenceEntry> missingEvidence)
    {
        container.PaddingVertical(20).Column(column =>
        {
            // Section 1: Transaction Summary
            column.Item().Text("1. Transaction Summary").Bold().FontSize(12);
            column.Item().PaddingVertical(5).Text(pack.TransactionSummary);

            if (transaction != null)
            {
                column.Item().PaddingVertical(10).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    table.Cell().Border(1).Padding(5).Text("KoreID").Bold();
                    table.Cell().Border(1).Padding(5).Text(transaction.KoreId);

                    table.Cell().Border(1).Padding(5).Text("Amount").Bold();
                    table.Cell().Border(1).Padding(5).Text($"{transaction.Amount:N2} {transaction.Currency}");

                    table.Cell().Border(1).Padding(5).Text("Rail Type").Bold();
                    table.Cell().Border(1).Padding(5).Text(transaction.RailType.ToString());

                    table.Cell().Border(1).Padding(5).Text("External Reference").Bold();
                    table.Cell().Border(1).Padding(5).Text(transaction.ExternalPrimaryReference ?? "N/A");

                    table.Cell().Border(1).Padding(5).Text("Current State").Bold();
                    table.Cell().Border(1).Padding(5).Text(transaction.CurrentState.ToString());

                    table.Cell().Border(1).Padding(5).Text("Created").Bold();
                    table.Cell().Border(1).Padding(5).Text(transaction.CreatedAt.ToString("yyyy-MM-dd HH:mm UTC"));
                });
            }

            // Section 2: State Timeline
            column.Item().PaddingTop(20).Text("2. State Timeline").Bold().FontSize(12);
            column.Item().PaddingVertical(10).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(2);
                });

                table.Header(header =>
                {
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Timestamp").Bold();
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("From State").Bold();
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("To State").Bold();
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Trigger").Bold();
                });

                foreach (var entry in stateTimeline)
                {
                    table.Cell().Border(1).Padding(5).Text(entry.Timestamp);
                    table.Cell().Border(1).Padding(5).Text(entry.FromState);
                    table.Cell().Border(1).Padding(5).Text(entry.ToState);
                    table.Cell().Border(1).Padding(5).Text(entry.Trigger);
                }
            });

            // Section 3: Expected vs Observed Evidence
            column.Item().PaddingTop(20).Text("3. Expected vs Observed Evidence").Bold().FontSize(12);
            column.Item().PaddingVertical(10).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(2);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                });

                table.Header(header =>
                {
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Evidence Type").Bold();
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Due By").Bold();
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Status").Bold();
                    header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Observed At").Bold();
                });

                foreach (var entry in evidenceTable)
                {
                    table.Cell().Border(1).Padding(5).Text(entry.EvidenceType);
                    table.Cell().Border(1).Padding(5).Text(entry.DueBy);
                    table.Cell().Border(1).Padding(5).Text(entry.Status);
                    table.Cell().Border(1).Padding(5).Text(entry.ObservedAt ?? "-");
                }
            });

            // Section 4: Missing Evidence
            if (missingEvidence.Count > 0)
            {
                column.Item().PaddingTop(20).Text("4. Missing Evidence").Bold().FontSize(12);
                column.Item().PaddingVertical(10).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                    });

                    table.Header(header =>
                    {
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Evidence Type").Bold();
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Due By").Bold();
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(5).Text("Overdue").Bold();
                    });

                    foreach (var entry in missingEvidence)
                    {
                        table.Cell().Border(1).Padding(5).Text(entry.EvidenceType);
                        table.Cell().Border(1).Padding(5).Text(entry.DueBy);
                        table.Cell().Border(1).Padding(5).Text(entry.OverdueDuration);
                    }
                });
            }

            // Section 5: Factual Ask
            column.Item().PaddingTop(20).Text("5. Request").Bold().FontSize(12);
            column.Item().PaddingVertical(10).Border(1).Padding(10).Text(pack.FactualAsk);

            // Pack reference
            column.Item().PaddingTop(20).Text($"Pack Reference: {pack.Id}").FontSize(8).Italic();
            column.Item().Text($"Pack Hash: {pack.PackHash}").FontSize(8).Italic();
        });
    }

    private void ComposeFooter(IContainer container)
    {
        container.AlignCenter().Text(text =>
        {
            text.Span("Page ");
            text.CurrentPageNumber();
            text.Span(" of ");
            text.TotalPages();
        });
    }

    /// <inheritdoc />
    public async Task<IncidentPack?> GetPackAsync(
        Guid packId,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.SentinelIncidentPacks
            .FirstOrDefaultAsync(p => p.Id == packId, cancellationToken);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<IncidentPack>> GetPacksForTransactionAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.SentinelIncidentPacks
            .Where(p => p.TransactionId == transactionId)
            .OrderByDescending(p => p.GeneratedAt)
            .ToListAsync(cancellationToken);
    }

    /// <inheritdoc />
    public string BuildTransactionSummary(SentinelTransaction transaction)
    {
        return $"Transaction {transaction.KoreId} for {transaction.Amount:N2} {transaction.Currency} " +
               $"via {transaction.RailType} ({transaction.Direction}). " +
               $"External reference: {transaction.ExternalPrimaryReference ?? "N/A"}. " +
               $"Current state: {transaction.CurrentState}. " +
               $"Created: {transaction.CreatedAt:yyyy-MM-dd HH:mm UTC}.";
    }

    /// <inheritdoc />
    public async Task<string> BuildStateTimelineJsonAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        var transitions = await _dbContext.SentinelStateTransitions
            .Where(t => t.TransactionId == transactionId)
            .OrderBy(t => t.TransitionedAt)
            .ToListAsync(cancellationToken);

        var timeline = transitions.Select(t => new StateTimelineEntry
        {
            Timestamp = t.TransitionedAt.ToString("yyyy-MM-dd HH:mm:ss UTC"),
            FromState = t.FromState.ToString(),
            ToState = t.ToState.ToString(),
            Trigger = t.Trigger ?? "N/A"
        }).ToList();

        return JsonSerializer.Serialize(timeline);
    }

    /// <inheritdoc />
    public async Task<string> BuildEvidenceTableJsonAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        var expectedEvidences = await _dbContext.SentinelExpectedEvidences
            .Where(e => e.TransactionId == transactionId)
            .OrderBy(e => e.DueByUtc)
            .ToListAsync(cancellationToken);

        var table = expectedEvidences.Select(e => new EvidenceTableEntry
        {
            EvidenceType = e.EvidenceType.ToString(),
            DueBy = e.DueByUtc.ToString("yyyy-MM-dd HH:mm UTC"),
            Status = e.Status.ToString(),
            ObservedAt = e.ObservedAt?.ToString("yyyy-MM-dd HH:mm UTC")
        }).ToList();

        return JsonSerializer.Serialize(table);
    }

    /// <inheritdoc />
    public async Task<string> BuildMissingEvidenceJsonAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var missedEvidences = await _dbContext.SentinelExpectedEvidences
            .Where(e => e.TransactionId == transactionId && e.Status == ExpectedEvidenceStatus.MISSED)
            .OrderBy(e => e.DueByUtc)
            .ToListAsync(cancellationToken);

        var missing = missedEvidences.Select(e =>
        {
            var overdue = now - e.DueByUtc;
            return new MissingEvidenceEntry
            {
                EvidenceType = e.EvidenceType.ToString(),
                DueBy = e.DueByUtc.ToString("yyyy-MM-dd HH:mm UTC"),
                OverdueDuration = FormatDuration(overdue)
            };
        }).ToList();

        return JsonSerializer.Serialize(missing);
    }

    private string FormatDuration(TimeSpan duration)
    {
        if (duration.TotalDays >= 1)
            return $"{(int)duration.TotalDays}d {duration.Hours}h";
        if (duration.TotalHours >= 1)
            return $"{(int)duration.TotalHours}h {duration.Minutes}m";
        return $"{(int)duration.TotalMinutes}m";
    }

    /// <inheritdoc />
    public string GenerateFactualAsk(
        SentinelTransaction transaction,
        IReadOnlyList<ExpectedEvidence> missingEvidence)
    {
        // NO accusations, NO internal jargon, just factual request
        var sb = new StringBuilder();

        sb.AppendLine($"Reference: {transaction.KoreId}");
        if (!string.IsNullOrEmpty(transaction.ExternalPrimaryReference))
        {
            sb.AppendLine($"External Reference: {transaction.ExternalPrimaryReference}");
        }
        sb.AppendLine();

        if (missingEvidence.Count > 0)
        {
            sb.AppendLine("We are awaiting confirmation of the following:");
            foreach (var evidence in missingEvidence)
            {
                var evidenceDescription = GetEvidenceDescription(evidence.EvidenceType);
                sb.AppendLine($"- {evidenceDescription}");
            }
            sb.AppendLine();
        }

        sb.AppendLine("Please confirm receipt or advise missing reference.");
        sb.AppendLine();
        sb.AppendLine("Thank you for your assistance.");

        return sb.ToString();
    }

    private string GetEvidenceDescription(EvidenceType evidenceType)
    {
        return evidenceType switch
        {
            EvidenceType.MT910 => "Credit confirmation (MT910)",
            EvidenceType.MT950 => "Statement confirmation (MT950)",
            EvidenceType.CAMT053 => "Account statement (camt.053)",
            EvidenceType.CAMT054 => "Credit notification (camt.054)",
            EvidenceType.BANK_ACK => "Bank acknowledgment",
            EvidenceType.PROVIDER_ACK => "Provider acknowledgment",
            EvidenceType.PROVIDER_CREDIT_ACK => "Provider credit confirmation",
            EvidenceType.PROVIDER_SETTLED_ACK => "Provider settlement confirmation",
            EvidenceType.SWIFT_GPI_ACK => "SWIFT gpi acknowledgment",
            EvidenceType.STATEMENT_LINE => "Statement line entry",
            _ => evidenceType.ToString()
        };
    }

    private string ComputePackHash(string content)
    {
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(content));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    // Helper classes for JSON serialization
    private class StateTimelineEntry
    {
        public string Timestamp { get; set; } = string.Empty;
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public string Trigger { get; set; } = string.Empty;
    }

    private class EvidenceTableEntry
    {
        public string EvidenceType { get; set; } = string.Empty;
        public string DueBy { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? ObservedAt { get; set; }
    }

    private class MissingEvidenceEntry
    {
        public string EvidenceType { get; set; } = string.Empty;
        public string DueBy { get; set; } = string.Empty;
        public string OverdueDuration { get; set; } = string.Empty;
    }
}
