using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Sentinel.Contracts.DTOs;
using Microsoft.Extensions.Logging;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using Sentinel.Escalation.Module.Config;
using Sentinel.Escalation.Module.Data.Entities;

namespace Sentinel.Escalation.Module.Services;

/// <summary>
/// Document generation service for Sentinel escalation workflow.
/// Generates PDFs with letterhead, signature, and SHA256 hash manifests.
/// </summary>
public sealed class SentinelDocumentService
{
    private readonly ILogger<SentinelDocumentService> _logger;
    private readonly SentinelConfigBundle _config;
    private readonly IArtifactStorageService _storageService;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = true
    };

    public SentinelDocumentService(
        ILogger<SentinelDocumentService> logger,
        SentinelConfigBundle config,
        IArtifactStorageService storageService)
    {
        _logger = logger;
        _config = config;
        _storageService = storageService;

        // Configure QuestPDF license
        QuestPDF.Settings.License = LicenseType.Community;
    }

    /// <summary>
    /// Generate Technical Inquiry Pack for Tier 1 (optional).
    /// </summary>
    public async Task<DocumentGenerationResult?> GenerateTechnicalInquiryPackAsync(
        SentinelCaseEntity caseEntity,
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Generating Technical Inquiry Pack for case {KoreId}", caseEntity.KoreId);

        var document = CreateTechnicalInquiryDocument(caseEntity, request);
        return await GenerateAndStoreDocumentAsync(
            document,
            caseEntity,
            "TECHNICAL_INQUIRY_PACK",
            request,
            cancellationToken);
    }

    /// <summary>
    /// Generate Ops Evidence Pack for Tier 2 (mandatory).
    /// </summary>
    public async Task<DocumentGenerationResult> GenerateOpsEvidencePackAsync(
        SentinelCaseEntity caseEntity,
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Generating Ops Evidence Pack for case {KoreId}", caseEntity.KoreId);

        ValidateRequiredFields(caseEntity, request);

        var document = CreateOpsEvidenceDocument(caseEntity, request);
        return await GenerateAndStoreDocumentAsync(
            document,
            caseEntity,
            "OPS_EVIDENCE_PACK",
            request,
            cancellationToken);
    }

    /// <summary>
    /// Generate Compliance Notice for Tier 3 (mandatory).
    /// </summary>
    public async Task<DocumentGenerationResult> GenerateComplianceNoticeAsync(
        SentinelCaseEntity caseEntity,
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Generating Compliance Notice for case {KoreId}", caseEntity.KoreId);

        ValidateRequiredFields(caseEntity, request);

        var document = CreateComplianceNoticeDocument(caseEntity, request);
        return await GenerateAndStoreDocumentAsync(
            document,
            caseEntity,
            "COMPLIANCE_NOTICE",
            request,
            cancellationToken);
    }

    /// <summary>
    /// Generate Executive Brief for Tier 4 (mandatory).
    /// </summary>
    public async Task<DocumentGenerationResult> GenerateExecutiveBriefAsync(
        SentinelCaseEntity caseEntity,
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Generating Executive Brief for case {KoreId}", caseEntity.KoreId);

        ValidateRequiredFields(caseEntity, request);

        var document = CreateExecutiveBriefDocument(caseEntity, request);
        return await GenerateAndStoreDocumentAsync(
            document,
            caseEntity,
            "EXECUTIVE_BRIEF",
            request,
            cancellationToken);
    }

    /// <summary>
    /// Generate Regulatory Readiness Pack for Tier 5 (mandatory, PREP ONLY).
    /// </summary>
    public async Task<DocumentGenerationResult> GenerateRegulatoryReadinessPackAsync(
        SentinelCaseEntity caseEntity,
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Generating Regulatory Readiness Pack for case {KoreId} (PREP ONLY)", caseEntity.KoreId);

        ValidateRequiredFields(caseEntity, request);

        var document = CreateRegulatoryReadinessDocument(caseEntity, request);
        return await GenerateAndStoreDocumentAsync(
            document,
            caseEntity,
            "REGULATORY_READINESS_PACK",
            request,
            cancellationToken);
    }

    private void ValidateRequiredFields(SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        var errors = new List<string>();

        if (string.IsNullOrEmpty(caseEntity.KoreId))
            errors.Add("kore_id is required for document generation");
        if (string.IsNullOrEmpty(caseEntity.CorrelationId))
            errors.Add("correlation_id is required for document generation");
        if (string.IsNullOrEmpty(caseEntity.LedgerHashSha256))
            errors.Add("ledger_hash_sha256 is required for document generation");
        if (request.Action.Evidence == null || string.IsNullOrEmpty(request.Action.Evidence.AbsenceOfAckProof))
            errors.Add("absence_of_ack_proof is required for document generation");

        if (errors.Count > 0)
        {
            throw new DocumentGenerationException(
                $"Cannot generate document - missing required fields: {string.Join(", ", errors)}");
        }
    }

    private async Task<DocumentGenerationResult> GenerateAndStoreDocumentAsync(
        IDocument document,
        SentinelCaseEntity caseEntity,
        string documentType,
        SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        // Generate PDF bytes
        var pdfBytes = document.GeneratePdf();

        // Compute SHA256 hash
        var pdfHash = ComputeSha256Hash(pdfBytes);

        // Compute input payload hash
        var inputPayloadHash = ComputeSha256Hash(
            Encoding.UTF8.GetBytes(JsonSerializer.Serialize(request, JsonOptions)));

        // Create hash manifest
        var manifest = new HashManifest
        {
            DocumentType = documentType,
            KoreId = caseEntity.KoreId,
            CorrelationId = caseEntity.CorrelationId,
            GeneratedAtUtc = DateTimeOffset.UtcNow,
            PdfSha256 = pdfHash,
            InputPayloadSha256 = inputPayloadHash,
            TemplateId = documentType,
            LedgerHashSha256 = caseEntity.LedgerHashSha256,
            Algorithm = "SHA256"
        };

        var manifestJson = JsonSerializer.Serialize(manifest, JsonOptions);
        var manifestBytes = Encoding.UTF8.GetBytes(manifestJson);

        // Store PDF and manifest
        var timestamp = DateTimeOffset.UtcNow.ToString("yyyyMMddHHmmss");
        var pdfFileName = $"sentinel/{caseEntity.KoreId}/{documentType}_{timestamp}.pdf";
        var manifestFileName = $"sentinel/{caseEntity.KoreId}/{documentType}_{timestamp}_hash-manifest.json";

        var pdfUri = await _storageService.StoreArtifactAsync(pdfFileName, pdfBytes, "application/pdf", cancellationToken);
        var manifestUri = await _storageService.StoreArtifactAsync(manifestFileName, manifestBytes, "application/json", cancellationToken);

        _logger.LogInformation(
            "Document generated for case {KoreId}: Type={DocumentType}, Hash={Hash}",
            caseEntity.KoreId, documentType, pdfHash);

        return new DocumentGenerationResult
        {
            ArtifactUri = pdfUri,
            ArtifactHash = pdfHash,
            HashManifestUri = manifestUri,
            DocumentType = documentType
        };
    }

    private static string ComputeSha256Hash(byte[] data)
    {
        var hash = SHA256.HashData(data);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private IDocument CreateTechnicalInquiryDocument(SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        return Document.Create(container =>
        {
            container.Page(page =>
            {
                ConfigurePage(page);

                page.Header().Element(c => CreateHeader(c, "TECHNICAL INQUIRY PACK", "TIER 1"));

                page.Content().Column(column =>
                {
                    column.Spacing(10);

                    AddCaseOverview(column, caseEntity);
                    AddTechnicalDetails(column, caseEntity, request);
                    AddEvidenceSummary(column, request);
                    AddTimeline(column, caseEntity);
                });

                page.Footer().Element(c => CreateFooter(c, caseEntity));
            });
        });
    }

    private IDocument CreateOpsEvidenceDocument(SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        return Document.Create(container =>
        {
            container.Page(page =>
            {
                ConfigurePage(page);

                page.Header().Element(c => CreateHeader(c, "OPERATIONS EVIDENCE PACK", "TIER 2"));

                page.Content().Column(column =>
                {
                    column.Spacing(10);

                    AddCaseOverview(column, caseEntity);
                    AddOperationalDetails(column, caseEntity);
                    AddEvidenceSummary(column, request);
                    AddAckStatusSection(column, caseEntity);
                    AddTimeline(column, caseEntity);
                    AddRecommendations(column, "Operations team review required. Escalation to Tier 3 if no response within SLA.");
                });

                page.Footer().Element(c => CreateFooter(c, caseEntity));
            });
        });
    }

    private IDocument CreateComplianceNoticeDocument(SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        return Document.Create(container =>
        {
            container.Page(page =>
            {
                ConfigurePage(page);

                page.Header().Element(c => CreateHeader(c, "COMPLIANCE NOTICE", "TIER 3"));

                page.Content().Column(column =>
                {
                    column.Spacing(10);

                    // Formal notice header
                    column.Item().Background(Colors.Red.Lighten4).Padding(10).Column(inner =>
                    {
                        inner.Item().Text("FORMAL COMPLIANCE NOTICE").Bold().FontSize(14);
                        inner.Item().Text($"This document serves as formal record of non-response for case {caseEntity.KoreId}");
                    });

                    AddCaseOverview(column, caseEntity);
                    AddComplianceDetails(column, caseEntity);
                    AddEvidenceSummary(column, request);
                    AddAckStatusSection(column, caseEntity);
                    AddTimeline(column, caseEntity);
                    AddComplianceStatement(column);
                });

                page.Footer().Element(c => CreateFooter(c, caseEntity));
            });
        });
    }

    private IDocument CreateExecutiveBriefDocument(SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        return Document.Create(container =>
        {
            container.Page(page =>
            {
                ConfigurePage(page);

                page.Header().Element(c => CreateHeader(c, "EXECUTIVE BRIEF", "TIER 4"));

                page.Content().Column(column =>
                {
                    column.Spacing(10);

                    // Executive summary
                    column.Item().Background(Colors.Orange.Lighten4).Padding(10).Column(inner =>
                    {
                        inner.Item().Text("EXECUTIVE SUMMARY").Bold().FontSize(14);
                        inner.Item().Text($"Prolonged non-response case requiring executive attention.");
                        inner.Item().Text($"Case ID: {caseEntity.KoreId}");
                        inner.Item().Text($"Amount: {caseEntity.Currency} {caseEntity.Amount:N2}");
                        inner.Item().Text($"Bank: {caseEntity.Bank}");
                        inner.Item().Text($"Days in escalation: {(DateTimeOffset.UtcNow - caseEntity.CreatedAtUtc).Days}");
                    });

                    AddCaseOverview(column, caseEntity);
                    AddExecutiveDetails(column, caseEntity);
                    AddEvidenceSummary(column, request);
                    AddTimeline(column, caseEntity);
                    AddExecutiveRecommendations(column, caseEntity);
                });

                page.Footer().Element(c => CreateFooter(c, caseEntity));
            });
        });
    }

    private IDocument CreateRegulatoryReadinessDocument(SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        return Document.Create(container =>
        {
            container.Page(page =>
            {
                ConfigurePage(page);

                page.Header().Element(c => CreateHeader(c, "REGULATORY READINESS PACK", "TIER 5 - PREP ONLY"));

                page.Content().Column(column =>
                {
                    column.Spacing(10);

                    // PREP ONLY warning
                    column.Item().Background(Colors.Red.Medium).Padding(10).Column(inner =>
                    {
                        inner.Item().Text("PREPARATION ONLY - NOT FOR SUBMISSION").Bold().FontSize(14).FontColor(Colors.White);
                        inner.Item().Text("This pack requires Bryan human gate acknowledgment before submission.").FontColor(Colors.White);
                        inner.Item().Text("Status: TIER_5_REGULATORY_READY_DRAFT").FontColor(Colors.White);
                    });

                    AddCaseOverview(column, caseEntity);
                    AddRegulatoryDetails(column, caseEntity);
                    AddFullEvidenceChain(column, caseEntity, request);
                    AddComplianceStatement(column);
                    AddTimeline(column, caseEntity);
                    AddRegulatoryNextSteps(column);
                });

                page.Footer().Element(c => CreateFooter(c, caseEntity));
            });
        });
    }

    private static void ConfigurePage(PageDescriptor page)
    {
        page.Size(PageSizes.A4);
        page.Margin(40);
        page.DefaultTextStyle(x => x.FontSize(10));
    }

    private void CreateHeader(IContainer container, string title, string tier)
    {
        container.Column(column =>
        {
            // Letterhead
            column.Item().Row(row =>
            {
                row.RelativeItem().Column(inner =>
                {
                    inner.Item().Text("KORE COLLECTIVE").Bold().FontSize(16);
                    inner.Item().Text("Sentinel Escalation Workflow").FontSize(10);
                });
                row.ConstantItem(150).AlignRight().Column(inner =>
                {
                    inner.Item().Text(tier).Bold().FontSize(12);
                    inner.Item().Text(DateTimeOffset.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")).FontSize(8);
                });
            });

            column.Item().PaddingVertical(5).LineHorizontal(1);

            // Document title
            column.Item().PaddingTop(10).Text(title).Bold().FontSize(18);
        });
    }

    private void CreateFooter(IContainer container, SentinelCaseEntity caseEntity)
    {
        container.Column(column =>
        {
            column.Item().LineHorizontal(0.5f);
            column.Item().PaddingTop(5).Row(row =>
            {
                row.RelativeItem().Text($"KoreID: {caseEntity.KoreId}").FontSize(8);
                row.RelativeItem().AlignCenter().Text(text =>
                {
                    text.Span("Page ").FontSize(8);
                    text.CurrentPageNumber().FontSize(8);
                    text.Span(" of ").FontSize(8);
                    text.TotalPages().FontSize(8);
                });
                row.RelativeItem().AlignRight().Text($"Ledger Hash: {caseEntity.LedgerHashSha256[..16]}...").FontSize(8);
            });

            // Signature block if configured
            if (_config.Documents.PdfGeneration.Signature.Enabled)
            {
                column.Item().PaddingTop(20).Row(row =>
                {
                    row.RelativeItem();
                    row.ConstantItem(200).Column(sig =>
                    {
                        sig.Item().LineHorizontal(0.5f);
                        sig.Item().Text(_config.Documents.PdfGeneration.Signature.SignatoryName).FontSize(10);
                        sig.Item().Text(_config.Documents.PdfGeneration.Signature.SignatoryTitle).FontSize(8);
                    });
                });
            }

            column.Item().PaddingTop(5).Text("CONFIDENTIAL - For authorized recipients only").FontSize(7).Italic();
        });
    }

    private static void AddCaseOverview(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().Text("CASE OVERVIEW").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "KoreID", caseEntity.KoreId);
            AddTableRow(table, "Correlation ID", caseEntity.CorrelationId);
            AddTableRow(table, "UETR", caseEntity.Uetr ?? "N/A");
            AddTableRow(table, "Bank", caseEntity.Bank);
            AddTableRow(table, "SWIFT BIC", caseEntity.SwiftBic ?? "N/A");
            AddTableRow(table, "Channel", caseEntity.Channel);
            AddTableRow(table, "Amount", $"{caseEntity.Currency} {caseEntity.Amount:N2}");
            AddTableRow(table, "Value Date", caseEntity.ValueDate.ToString("yyyy-MM-dd"));
            AddTableRow(table, "Posted At", caseEntity.PostedAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "Current State", caseEntity.CurrentState.ToString());
            AddTableRow(table, "Current Tier", caseEntity.CurrentTier.ToString());
            AddTableRow(table, "Materiality", caseEntity.Materiality.ToString());
        });
    }

    private static void AddTableRow(TableDescriptor table, string label, string value)
    {
        table.Cell().Border(0.5f).Padding(5).Text(label).Bold();
        table.Cell().Border(0.5f).Padding(5).Text(value);
    }

    private static void AddTechnicalDetails(ColumnDescriptor column, SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        column.Item().PaddingTop(10).Text("TECHNICAL DETAILS").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "Ledger Hash (SHA256)", caseEntity.LedgerHashSha256);
            AddTableRow(table, "Posting Reference", caseEntity.PostingReference ?? "N/A");
            AddTableRow(table, "ACK Status", caseEntity.AckStatus.ToString());
        });
    }

    private static void AddOperationalDetails(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().PaddingTop(10).Text("OPERATIONAL DETAILS").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "SLA Profile", caseEntity.SlaProfile ?? "default");
            AddTableRow(table, "SLA Deadline", caseEntity.SlaDeadlineAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "Tier Entered At", caseEntity.TierEnteredAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "Time in Current Tier", $"{(DateTimeOffset.UtcNow - caseEntity.TierEnteredAtUtc).TotalHours:F1} hours");
        });
    }

    private static void AddComplianceDetails(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().PaddingTop(10).Text("COMPLIANCE DETAILS").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "Case Created", caseEntity.CreatedAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "Days Open", ((DateTimeOffset.UtcNow - caseEntity.CreatedAtUtc).Days).ToString());
            AddTableRow(table, "Last Response", caseEntity.LastResponseClassification?.ToString() ?? "NONE");
            AddTableRow(table, "Risk Flags", caseEntity.RiskFlagsJson);
        });
    }

    private static void AddExecutiveDetails(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().PaddingTop(10).Text("EXECUTIVE DETAILS").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "Total Exposure", $"{caseEntity.Currency} {caseEntity.Amount:N2}");
            AddTableRow(table, "Materiality Level", caseEntity.Materiality.ToString());
            AddTableRow(table, "Escalation Duration", $"{(DateTimeOffset.UtcNow - caseEntity.CreatedAtUtc).Days} days");
            AddTableRow(table, "Response Classification", caseEntity.LastResponseClassification?.ToString() ?? "UNEXPLAINED_NON_RESPONSE");
        });
    }

    private static void AddRegulatoryDetails(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().PaddingTop(10).Text("REGULATORY DETAILS").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "Regulatory Status", "TIER_5_REGULATORY_READY_DRAFT");
            AddTableRow(table, "Human Gate Required", "YES - Bryan only");
            AddTableRow(table, "Submission Status", "PENDING HUMAN ACKNOWLEDGMENT");
            AddTableRow(table, "Total Escalation Time", $"{(DateTimeOffset.UtcNow - caseEntity.CreatedAtUtc).Days} days");
        });
    }

    private static void AddEvidenceSummary(ColumnDescriptor column, SentinelCaseActionRequestDto request)
    {
        column.Item().PaddingTop(10).Text("EVIDENCE SUMMARY").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "Absence of ACK Proof", request.Action.Evidence?.AbsenceOfAckProof ?? "N/A");
            AddTableRow(table, "UV Event Chain", request.Action.Evidence?.UvEventChain ?? "N/A");
            AddTableRow(table, "LICK Signature Hash", request.Action.Evidence?.LickSignatureHash ?? "N/A");
            AddTableRow(table, "Attachments Count", (request.Action.Evidence?.Attachments?.Count ?? 0).ToString());
        });
    }

    private static void AddFullEvidenceChain(ColumnDescriptor column, SentinelCaseEntity caseEntity, SentinelCaseActionRequestDto request)
    {
        column.Item().PaddingTop(10).Text("FULL EVIDENCE CHAIN").Bold().FontSize(12);

        // Evidence pack URIs
        var evidenceUris = JsonSerializer.Deserialize<List<string>>(caseEntity.EvidencePackUrisJson) ?? new List<string>();
        if (evidenceUris.Count > 0)
        {
            column.Item().Text("Evidence Pack Documents:").Bold();
            foreach (var uri in evidenceUris)
            {
                column.Item().Text($"  - {uri}").FontSize(8);
            }
        }

        // Current evidence
        AddEvidenceSummary(column, request);
    }

    private static void AddAckStatusSection(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().PaddingTop(10).Text("ACKNOWLEDGMENT STATUS").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(150);
                columns.RelativeColumn();
            });

            AddTableRow(table, "ACK Status", caseEntity.AckStatus.ToString());
            AddTableRow(table, "ACK Types Seen", caseEntity.AckTypesSeenJson);
        });
    }

    private static void AddTimeline(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().PaddingTop(10).Text("TIMELINE").Bold().FontSize(12);
        column.Item().Table(table =>
        {
            table.ColumnsDefinition(columns =>
            {
                columns.ConstantColumn(180);
                columns.RelativeColumn();
            });

            AddTableRow(table, "Transaction Posted", caseEntity.PostedAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "Case Created", caseEntity.CreatedAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "Current Tier Entered", caseEntity.TierEnteredAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "SLA Deadline", caseEntity.SlaDeadlineAtUtc.ToString("yyyy-MM-dd HH:mm:ss UTC"));
            AddTableRow(table, "Document Generated", DateTimeOffset.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC"));
        });
    }

    private static void AddRecommendations(ColumnDescriptor column, string recommendation)
    {
        column.Item().PaddingTop(10).Text("RECOMMENDATIONS").Bold().FontSize(12);
        column.Item().Background(Colors.Blue.Lighten4).Padding(10).Text(recommendation);
    }

    private static void AddComplianceStatement(ColumnDescriptor column)
    {
        column.Item().PaddingTop(10).Text("COMPLIANCE STATEMENT").Bold().FontSize(12);
        column.Item().Background(Colors.Grey.Lighten3).Padding(10).Column(inner =>
        {
            inner.Item().Text("This document has been generated as part of the Sentinel Escalation Workflow.");
            inner.Item().Text("All information contained herein is factual and based on system records.");
            inner.Item().Text("This document does not constitute an accusation but serves as a formal record.");
            inner.Item().Text("The SHA256 hash of this document is included in the hash manifest for audit purposes.");
        });
    }

    private static void AddExecutiveRecommendations(ColumnDescriptor column, SentinelCaseEntity caseEntity)
    {
        column.Item().PaddingTop(10).Text("EXECUTIVE RECOMMENDATIONS").Bold().FontSize(12);
        column.Item().Background(Colors.Orange.Lighten4).Padding(10).Column(inner =>
        {
            inner.Item().Text("1. Review case details and escalation history").Bold();
            inner.Item().Text("2. Consider direct engagement with counterparty executive team");
            inner.Item().Text("3. If no resolution, case will escalate to Tier 5 (Regulatory Readiness)");
            inner.Item().Text($"4. Current exposure: {caseEntity.Currency} {caseEntity.Amount:N2}");
        });
    }

    private static void AddRegulatoryNextSteps(ColumnDescriptor column)
    {
        column.Item().PaddingTop(10).Text("NEXT STEPS").Bold().FontSize(12);
        column.Item().Background(Colors.Red.Lighten4).Padding(10).Column(inner =>
        {
            inner.Item().Text("1. This pack is PREPARATION ONLY - not for external submission").Bold();
            inner.Item().Text("2. Bryan human gate acknowledgment required to proceed");
            inner.Item().Text("3. Use MARK_READY_FOR_SUBMISSION action with Bryan credentials");
            inner.Item().Text("4. Only after human gate approval can this pack be submitted externally");
        });
    }
}

/// <summary>
/// Result of document generation.
/// </summary>
public sealed class DocumentGenerationResult
{
    public string ArtifactUri { get; set; } = string.Empty;
    public string ArtifactHash { get; set; } = string.Empty;
    public string HashManifestUri { get; set; } = string.Empty;
    public string DocumentType { get; set; } = string.Empty;
}

/// <summary>
/// Hash manifest for document audit trail.
/// </summary>
public sealed class HashManifest
{
    public string DocumentType { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public DateTimeOffset GeneratedAtUtc { get; set; }
    public string PdfSha256 { get; set; } = string.Empty;
    public string InputPayloadSha256 { get; set; } = string.Empty;
    public string TemplateId { get; set; } = string.Empty;
    public string LedgerHashSha256 { get; set; } = string.Empty;
    public string Algorithm { get; set; } = "SHA256";
}

/// <summary>
/// Exception thrown when document generation fails.
/// </summary>
public sealed class DocumentGenerationException : Exception
{
    public DocumentGenerationException(string message) : base(message) { }
    public DocumentGenerationException(string message, Exception innerException) : base(message, innerException) { }
}
