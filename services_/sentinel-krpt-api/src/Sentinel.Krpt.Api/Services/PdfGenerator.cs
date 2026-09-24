using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using PdfSharpCore.Drawing;
using PdfSharpCore.Pdf;
using Sentinel.Krpt.Api.Config;
using Sentinel.Krpt.Api.Models;

namespace Sentinel.Krpt.Api.Services;

public interface IPdfGenerator
{
    string GenerateDocument(EscalationCase escalationCase, string documentType);
    string GenerateHashManifest(string pdfPath, EscalationCase escalationCase);
}

public sealed class PdfGenerator : IPdfGenerator
{
    private readonly ILogger<PdfGenerator> _logger;
    private readonly MergedSentinelConfig _config;
    private readonly string _artifactsBasePath;

    private const string KoreCollectiveRegistration = "2020/118214/07";
    private const string KoreCollectiveName = "Kore Collective (Pty) Ltd";

    public PdfGenerator(ILogger<PdfGenerator> logger, MergedSentinelConfig config)
    {
        _logger = logger;
        _config = config;
        _artifactsBasePath = Environment.GetEnvironmentVariable("SENTINEL_ARTIFACTS_PATH")
            ?? Path.Combine(AppContext.BaseDirectory, "artifacts");

        EnsureDirectoriesExist();
    }

    private void EnsureDirectoriesExist()
    {
        var directories = new[]
        {
            Path.Combine(_artifactsBasePath, "pdfs"),
            Path.Combine(_artifactsBasePath, "hashes"),
            Path.Combine(_artifactsBasePath, "exports")
        };

        foreach (var dir in directories)
        {
            if (!Directory.Exists(dir))
            {
                Directory.CreateDirectory(dir);
                _logger.LogInformation("Created artifacts directory: {Directory}", dir);
            }
        }
    }

    public string GenerateDocument(EscalationCase escalationCase, string documentType)
    {
        _logger.LogInformation("Generating {DocumentType} for case {KoreId}", documentType, escalationCase.KoreId);

        var pdfPath = documentType.ToUpperInvariant() switch
        {
            "TECHNICAL_INQUIRY_PACK" => GenerateTechnicalInquiryPack(escalationCase),
            "OPS_EVIDENCE_PACK" => GenerateOpsEvidencePack(escalationCase),
            "COMPLIANCE_NOTICE" => GenerateComplianceNotice(escalationCase),
            "EXECUTIVE_BRIEF" => GenerateExecutiveBrief(escalationCase),
            "REGULATORY_READINESS_PACK" => GenerateRegulatoryReadinessPack(escalationCase),
            _ => throw new ArgumentException($"Unknown document type: {documentType}")
        };

        var hashManifestPath = GenerateHashManifest(pdfPath, escalationCase);

        escalationCase.EvidencePackUris.Add(pdfPath);
        escalationCase.AuditHashManifestUri = hashManifestPath;

        _logger.LogInformation("Generated {DocumentType} at {Path} with hash manifest at {HashPath}",
            documentType, pdfPath, hashManifestPath);

        return pdfPath;
    }

    private string GenerateTechnicalInquiryPack(EscalationCase escalationCase)
    {
        var fileName = $"TechnicalInquiryPack_{escalationCase.KoreId}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
        var filePath = Path.Combine(_artifactsBasePath, "pdfs", fileName);

        using var document = new PdfDocument();
        document.Info.Title = $"Technical Inquiry Pack - {escalationCase.KoreId}";
        document.Info.Author = KoreCollectiveName;

        var page = document.AddPage();
        var gfx = XGraphics.FromPdfPage(page);

        DrawLetterhead(gfx, page);
        DrawDocumentTitle(gfx, "Technical Inquiry Pack", 120);

        var yPos = 160.0;
        yPos = DrawSection(gfx, "Transaction Summary", new[]
        {
            $"KoreID: {escalationCase.KoreId}",
            $"Correlation ID: {escalationCase.CorrelationId}",
            $"UETR: {escalationCase.Uetr ?? "N/A"}",
            $"Amount: {escalationCase.Amount:N2} {escalationCase.Currency}",
            $"Value Date: {escalationCase.ValueDate:yyyy-MM-dd}",
            $"Bank/Channel: {escalationCase.Bank} / {escalationCase.Channel}"
        }, yPos);

        yPos = DrawSection(gfx, "Proof of Posting", new[]
        {
            $"Posting Timestamp: {escalationCase.PostedAt:yyyy-MM-dd HH:mm:ss} UTC",
            $"Ledger Hash (SHA256): {escalationCase.LedgerHash}",
            $"Current Tier: {escalationCase.Tier}"
        }, yPos);

        yPos = DrawSection(gfx, "External Acknowledgement Status", new[]
        {
            "ACK Types Monitored: MT910, MT950, CAMT.053, CAMT.054, Treasury Journal, Provider Callbacks",
            $"Status: {escalationCase.AckStatus}",
            $"ACK Types Seen: {(escalationCase.AckTypesSeen.Count > 0 ? string.Join(", ", escalationCase.AckTypesSeen) : "None")}"
        }, yPos);

        yPos = DrawSection(gfx, "Request", new[]
        {
            "Please confirm current processing state and provide any relevant updates.",
            "This is a technical inquiry for audit continuity purposes."
        }, yPos);

        DrawFooter(gfx, page, escalationCase);

        document.Save(filePath);
        return filePath;
    }

    private string GenerateOpsEvidencePack(EscalationCase escalationCase)
    {
        var fileName = $"OpsEvidencePack_{escalationCase.KoreId}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
        var filePath = Path.Combine(_artifactsBasePath, "pdfs", fileName);

        using var document = new PdfDocument();
        document.Info.Title = $"Operations Evidence Pack - {escalationCase.KoreId}";
        document.Info.Author = KoreCollectiveName;

        var page = document.AddPage();
        var gfx = XGraphics.FromPdfPage(page);

        DrawLetterhead(gfx, page);
        DrawDocumentTitle(gfx, "Operations Evidence Pack", 120);

        var yPos = 160.0;
        yPos = DrawSection(gfx, "Transaction Summary", new[]
        {
            $"KoreID: {escalationCase.KoreId}",
            $"Correlation ID: {escalationCase.CorrelationId}",
            $"UETR: {escalationCase.Uetr ?? "N/A"}",
            $"Amount: {escalationCase.Amount:N2} {escalationCase.Currency}",
            $"Value Date: {escalationCase.ValueDate:yyyy-MM-dd}",
            $"Bank/Channel: {escalationCase.Bank} / {escalationCase.Channel}"
        }, yPos);

        yPos = DrawSection(gfx, "Proof of Posting", new[]
        {
            $"Posting Timestamp: {escalationCase.PostedAt:yyyy-MM-dd HH:mm:ss} UTC",
            $"Ledger Hash (SHA256): {escalationCase.LedgerHash}",
            $"Materiality: {escalationCase.Materiality}"
        }, yPos);

        yPos = DrawSection(gfx, "External Acknowledgement Status", new[]
        {
            "ACK Types Monitored: MT910, MT950, CAMT.053, CAMT.054, Treasury Journal, Provider Callbacks",
            $"Status: ACK NOT RECEIVED as of {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC",
            $"Evidence: Absence of ACK proof documented in audit trail"
        }, yPos);

        yPos = DrawSection(gfx, "Request", new[]
        {
            "Please confirm current processing state and classify the block (if any) as one of:",
            "- CONFIRMED_DELAY",
            "- COMPLIANCE_REVIEW",
            "- UNEXPLAINED_NON_RESPONSE",
            "Kindly respond in writing for audit continuity."
        }, yPos);

        DrawFooter(gfx, page, escalationCase);

        document.Save(filePath);
        return filePath;
    }

    private string GenerateComplianceNotice(EscalationCase escalationCase)
    {
        var fileName = $"ComplianceNotice_{escalationCase.KoreId}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
        var filePath = Path.Combine(_artifactsBasePath, "pdfs", fileName);

        using var document = new PdfDocument();
        document.Info.Title = $"Compliance Notice - {escalationCase.KoreId}";
        document.Info.Author = KoreCollectiveName;

        var page = document.AddPage();
        var gfx = XGraphics.FromPdfPage(page);

        DrawLetterhead(gfx, page);
        DrawDocumentTitle(gfx, "Compliance Notice - Request for Written Position", 120);

        var yPos = 160.0;
        yPos = DrawSection(gfx, "Context", new[]
        {
            "This notice records an unresolved acknowledgement gap for the transaction referenced below.",
            "This is not an accusation; it is a request for a written position for audit continuity."
        }, yPos);

        yPos = DrawSection(gfx, "Transaction Identifiers", new[]
        {
            $"KoreID: {escalationCase.KoreId}",
            $"Correlation ID: {escalationCase.CorrelationId}",
            $"UETR: {escalationCase.Uetr ?? "N/A"}",
            $"Amount: {escalationCase.Amount:N2} {escalationCase.Currency}",
            $"Value Date: {escalationCase.ValueDate:yyyy-MM-dd}"
        }, yPos);

        yPos = DrawSection(gfx, "Evidence", new[]
        {
            $"Posting Timestamp: {escalationCase.PostedAt:yyyy-MM-dd HH:mm:ss} UTC",
            $"Ledger Hash (SHA256): {escalationCase.LedgerHash}",
            "Absence of ACK Proof: Documented in audit trail"
        }, yPos);

        yPos = DrawSection(gfx, "Requested Written Position", new[]
        {
            "Please confirm whether:",
            "(1) the transaction is under compliance review/hold, or",
            "(2) the transaction is not located in your processing domain, or",
            "(3) additional information is required to reconcile.",
            "Please respond in writing."
        }, yPos);

        DrawFooter(gfx, page, escalationCase);

        document.Save(filePath);
        return filePath;
    }

    private string GenerateExecutiveBrief(EscalationCase escalationCase)
    {
        var fileName = $"ExecutiveBrief_{escalationCase.KoreId}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
        var filePath = Path.Combine(_artifactsBasePath, "pdfs", fileName);

        using var document = new PdfDocument();
        document.Info.Title = $"Executive Brief - {escalationCase.KoreId}";
        document.Info.Author = KoreCollectiveName;

        var page = document.AddPage();
        var gfx = XGraphics.FromPdfPage(page);

        DrawLetterhead(gfx, page);
        DrawDocumentTitle(gfx, "Executive Brief - Unresolved Acknowledgement Gap", 120);

        var yPos = 160.0;
        yPos = DrawSection(gfx, "One-Page Summary", new[]
        {
            $"Bank: {escalationCase.Bank} | Channel: {escalationCase.Channel}",
            $"KoreID: {escalationCase.KoreId}",
            $"Amount: {escalationCase.Amount:N2} {escalationCase.Currency}",
            $"Value Date: {escalationCase.ValueDate:yyyy-MM-dd}",
            "Current Status: No external acknowledgement recorded despite documented posting evidence."
        }, yPos);

        yPos = DrawSection(gfx, "Timeline", BuildTimeline(escalationCase), yPos);

        yPos = DrawSection(gfx, "Open Questions", new[]
        {
            "1. What is the current processing status of this transaction?",
            "2. Is there a compliance or regulatory hold?",
            "3. What actions are required to resolve this matter?"
        }, yPos);

        yPos = DrawSection(gfx, "Evidence Index", new[]
        {
            $"Evidence Pack URIs: {escalationCase.EvidencePackUris.Count} documents",
            $"Audit Hash Manifest: {escalationCase.AuditHashManifestUri ?? "Pending"}",
            $"Total Events: {escalationCase.Events.Count}"
        }, yPos);

        DrawFooter(gfx, page, escalationCase);

        document.Save(filePath);
        return filePath;
    }

    private string GenerateRegulatoryReadinessPack(EscalationCase escalationCase)
    {
        var fileName = $"RegulatoryReadinessPack_{escalationCase.KoreId}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
        var filePath = Path.Combine(_artifactsBasePath, "pdfs", fileName);

        using var document = new PdfDocument();
        document.Info.Title = $"Regulatory Readiness Pack - {escalationCase.KoreId}";
        document.Info.Author = KoreCollectiveName;

        var page = document.AddPage();
        var gfx = XGraphics.FromPdfPage(page);

        DrawLetterhead(gfx, page);
        DrawDocumentTitle(gfx, "Regulatory Readiness Pack - DRAFT", 120);

        var yPos = 160.0;
        yPos = DrawSection(gfx, "IMPORTANT NOTICE", new[]
        {
            "THIS DOCUMENT IS A DRAFT PREPARED FOR REGULATORY READINESS.",
            "IT HAS NOT BEEN SUBMITTED TO ANY REGULATORY AUTHORITY.",
            "SUBMISSION REQUIRES EXPLICIT HUMAN GATE AUTHORIZATION.",
            $"Required Authorizer: {_config.Core.Authority.HumanGate.RequiredActor}"
        }, yPos);

        yPos = DrawSection(gfx, "Case Summary", new[]
        {
            $"KoreID: {escalationCase.KoreId}",
            $"Correlation ID: {escalationCase.CorrelationId}",
            $"Bank: {escalationCase.Bank} | Channel: {escalationCase.Channel}",
            $"Amount: {escalationCase.Amount:N2} {escalationCase.Currency}",
            $"Value Date: {escalationCase.ValueDate:yyyy-MM-dd}",
            $"Current Tier: {escalationCase.Tier} ({escalationCase.State})"
        }, yPos);

        yPos = DrawSection(gfx, "Escalation History", BuildTimeline(escalationCase), yPos);

        yPos = DrawSection(gfx, "Evidence Summary", new[]
        {
            $"Posting Timestamp: {escalationCase.PostedAt:yyyy-MM-dd HH:mm:ss} UTC",
            $"Ledger Hash (SHA256): {escalationCase.LedgerHash}",
            $"Evidence Pack Count: {escalationCase.EvidencePackUris.Count}",
            $"Last Response Classification: {escalationCase.LastResponseClassification?.ToString() ?? "None"}"
        }, yPos);

        yPos = DrawSection(gfx, "Authorization Status", new[]
        {
            "Status: AWAITING HUMAN GATE AUTHORIZATION",
            $"Required Actor: {_config.Core.Authority.HumanGate.RequiredActor}",
            "Mode: SINGLE_STEP",
            "Delegation: NOT ALLOWED"
        }, yPos);

        DrawFooter(gfx, page, escalationCase);

        document.Save(filePath);
        return filePath;
    }

    private void DrawLetterhead(XGraphics gfx, PdfPage page)
    {
        var headerFont = new XFont("Arial", 14, XFontStyle.Bold);
        var subHeaderFont = new XFont("Arial", 10, XFontStyle.Regular);

        gfx.DrawString(KoreCollectiveName, headerFont, XBrushes.DarkBlue, new XPoint(50, 40));
        gfx.DrawString($"Registration: {KoreCollectiveRegistration}", subHeaderFont, XBrushes.Gray, new XPoint(50, 55));
        gfx.DrawString("Sentinel Escalation System", subHeaderFont, XBrushes.Gray, new XPoint(50, 70));

        gfx.DrawLine(XPens.DarkBlue, 50, 85, page.Width - 50, 85);
    }

    private void DrawDocumentTitle(XGraphics gfx, string title, double yPos)
    {
        var titleFont = new XFont("Arial", 16, XFontStyle.Bold);
        gfx.DrawString(title, titleFont, XBrushes.Black, new XPoint(50, yPos));
    }

    private double DrawSection(XGraphics gfx, string heading, string[] lines, double yPos)
    {
        var headingFont = new XFont("Arial", 12, XFontStyle.Bold);
        var bodyFont = new XFont("Arial", 10, XFontStyle.Regular);

        gfx.DrawString(heading, headingFont, XBrushes.DarkBlue, new XPoint(50, yPos));
        yPos += 18;

        foreach (var line in lines)
        {
            gfx.DrawString(line, bodyFont, XBrushes.Black, new XPoint(60, yPos));
            yPos += 14;
        }

        return yPos + 10;
    }

    private void DrawFooter(XGraphics gfx, PdfPage page, EscalationCase escalationCase)
    {
        var footerFont = new XFont("Arial", 8, XFontStyle.Regular);
        var yPos = page.Height - 50;

        gfx.DrawLine(XPens.Gray, 50, yPos - 10, page.Width - 50, yPos - 10);

        gfx.DrawString($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC", footerFont, XBrushes.Gray, new XPoint(50, yPos));
        gfx.DrawString($"KoreID: {escalationCase.KoreId}", footerFont, XBrushes.Gray, new XPoint(50, yPos + 12));
        gfx.DrawString("CONFIDENTIAL - For authorized recipients only", footerFont, XBrushes.Gray, new XPoint(page.Width - 200, yPos));
    }

    private string[] BuildTimeline(EscalationCase escalationCase)
    {
        var timeline = new List<string>
        {
            $"Created: {escalationCase.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC"
        };

        foreach (var evt in escalationCase.Events.OrderBy(e => e.Timestamp))
        {
            timeline.Add($"{evt.Timestamp:yyyy-MM-dd HH:mm:ss} UTC - {evt.Action}: {evt.Outcome}");
        }

        return timeline.ToArray();
    }

    public string GenerateHashManifest(string pdfPath, EscalationCase escalationCase)
    {
        var pdfBytes = File.ReadAllBytes(pdfPath);
        var hash = SHA256.HashData(pdfBytes);
        var hashHex = Convert.ToHexString(hash).ToLowerInvariant();

        var manifest = new HashManifest
        {
            KoreId = escalationCase.KoreId,
            DocumentPath = pdfPath,
            DocumentName = Path.GetFileName(pdfPath),
            Algorithm = "SHA256",
            Hash = hashHex,
            GeneratedAt = DateTime.UtcNow,
            FileSizeBytes = pdfBytes.Length,
            Tier = escalationCase.Tier,
            State = escalationCase.State.ToString()
        };

        var manifestFileName = $"HashManifest_{escalationCase.KoreId}_{DateTime.UtcNow:yyyyMMddHHmmss}.json";
        var manifestPath = Path.Combine(_artifactsBasePath, "hashes", manifestFileName);

        var json = JsonSerializer.Serialize(manifest, new JsonSerializerOptions { WriteIndented = true });
        File.WriteAllText(manifestPath, json);

        _logger.LogInformation("Generated hash manifest at {Path} with hash {Hash}", manifestPath, hashHex);

        return manifestPath;
    }
}

public sealed class HashManifest
{
    public string KoreId { get; set; } = string.Empty;
    public string DocumentPath { get; set; } = string.Empty;
    public string DocumentName { get; set; } = string.Empty;
    public string Algorithm { get; set; } = "SHA256";
    public string Hash { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
    public long FileSizeBytes { get; set; }
    public int Tier { get; set; }
    public string State { get; set; } = string.Empty;
}
