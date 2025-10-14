using System;
using System.Globalization;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Concurrent;
using System.Linq;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using Common.Fabric.Compliance;

namespace KoreNet.API.Services
{
    public sealed class PdfConfirmationService : IPdfConfirmationService
    {
        private readonly IBlobStorageService _blob;
        private readonly IRegulatoryComplianceService _complianceService;
        private readonly ISignaturePolicy _signaturePolicy;
        private readonly ConcurrentDictionary<string, string> _paths = new ConcurrentDictionary<string, string>();
        private readonly ConcurrentDictionary<string, byte> _inProgress = new ConcurrentDictionary<string, byte>();

        public PdfConfirmationService(IBlobStorageService blob, IRegulatoryComplianceService complianceService, ISignaturePolicy signaturePolicy)
        {
            _blob = blob;
            _complianceService = complianceService;
            _signaturePolicy = signaturePolicy;
        }
        public async Task<string> GenerateMt103PdfAsync(Mt103Document doc, string refId, DateTime utcNow)
        {
            var baseDir = AppContext.BaseDirectory;
            var outDir = Path.Combine(baseDir, "payment_confirmations");
            Directory.CreateDirectory(outDir);
            var fileName = $"SWIFT_MT103_CONFIRMATION_{refId}_{utcNow:yyyyMMdd_HHmmss}.pdf";
            var filePath = Path.Combine(outDir, fileName);

            var amountStr = doc.Amount.ToString("N2", CultureInfo.InvariantCulture);
            var classification = doc.IsDomestic ? "DOMESTIC" : "INTERNATIONAL";
            var certificates = _complianceService.GetRegulatoryComplianceCertificates();
            var linkedCertificates = _complianceService.GetLinkedFundCertificates();
            var linkedSSIReports = _complianceService.GetLinkedSSIReports();

            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Margin(20);
                    page.Header().Text("SWIFT MT103 Confirmation").SemiBold().FontSize(20).FontColor(Colors.Blue.Medium);
                    page.Content().Column(col =>
                    {
                        col.Item().Text($"Reference (Field 20): {doc.Reference20}");
                        col.Item().Text($"23B: {doc.Field23B}");
                        col.Item().Text($"32A: {doc.ValueDate32A} {doc.Currency} {amountStr}");
                        col.Item().Text($"50K: {doc.Field50K_Line1} / {doc.Field50K_Line2}");
                        col.Item().Text($"52A: {doc.Field52A}");
                        col.Item().Text($"57A: {doc.Field57A}");
                        col.Item().Text($":59: /{doc.BeneficiaryAccount} {doc.BeneficiaryName}");
                        col.Item().Text($":70: {doc.ReferenceText}");
                        col.Item().Text($"KoreID: {doc.KoreId}");
                        col.Item().Text($"Classification: {classification}");
                        col.Item().Text("71A: OUR");
                        col.Item().Text($"77B: {doc.RegulatoryComplianceCertificates}");
                        
                        col.Item().PaddingTop(20).Text("REGULATORY COMPLIANCE CERTIFICATES").SemiBold().FontSize(14).FontColor(Colors.Red.Medium);
                        col.Item().Text($"SARB Approval: {certificates.SarbApproval}");
                        col.Item().Text($"FIC Compliance: {certificates.FicCompliance}");
                        col.Item().Text($"Cross Border Auth: {certificates.CrossBorderAuth}");
                        col.Item().Text($"Large Value Approval: {certificates.LargeValueApproval}");
                        col.Item().Text($"Regulatory Reference: {certificates.RegulatoryReference}");
                        col.Item().Text($"Approval Authority: {certificates.ApprovalAuthority}");
                        col.Item().Text($"Approval Officer: {certificates.ApprovalOfficer}");
                        col.Item().Text($"Approval Timestamp: {certificates.ApprovalTimestamp:yyyy-MM-dd HH:mm:ss UTC}");
                        col.Item().Text($"Validity Period: {certificates.ValidityDays} days from approval");
                        
                        col.Item().PaddingTop(10).Text("ADDITIONAL CERTIFICATIONS").SemiBold().FontSize(12).FontColor(Colors.Red.Medium);
                        col.Item().Text($"SARB LVP Certification: {certificates.SarbLvpCertification}");
                        col.Item().Text($"FIC Compliance Certification: {certificates.FicCompCertification}");
                        col.Item().Text($"Cross-Border Payment Authorization: {certificates.CbpAuthCertification}");
                        col.Item().Text($"Issued Date: {certificates.IssuedDate}");
                        col.Item().Text($"Expiry Date: {certificates.ExpiryDate}");
                        col.Item().Text($"FIC Officer: {certificates.FicOfficer}");
                        col.Item().Text($"Treasury Officer: {certificates.TreasuryOfficer}");
                        col.Item().Text($"Status: {certificates.Status}");
                        
                        col.Item().PaddingTop(20).Text("LINKED FUND CERTIFICATIONS").SemiBold().FontSize(14).FontColor(Colors.Green.Darken2);
                        col.Item().Text("Kore Collective Pty Ltd (Registration: 2020/118214/07)").FontSize(10).Italic();
                        col.Item().PaddingTop(5);
                        foreach (var cert in linkedCertificates.AllCertifications)
                        {
                            col.Item().PaddingTop(8).Border(1).BorderColor(Colors.Grey.Lighten2).Padding(8).Column(certCol =>
                            {
                                certCol.Item().Text(cert.CertificateType).Bold().FontSize(11);
                                certCol.Item().Text($"Reference: {cert.ReferenceNumber}").FontSize(9);
                                certCol.Item().Text($"Authority: {cert.IssuingAuthority}").FontSize(9);
                                certCol.Item().Text($"Officer: {cert.CertificationOfficer}").FontSize(9);
                                certCol.Item().Text($"Valid: {cert.IssuedDate} to {cert.ExpiryDate}").FontSize(9);
                                certCol.Item().Text($"Status: {cert.Status}").FontSize(9).FontColor(Colors.Green.Darken1);
                            });
                        }
                        
                        col.Item().PaddingTop(20).Text("LINKED SSI REPORTS").SemiBold().FontSize(14).FontColor(Colors.Blue.Darken2);
                        col.Item().Text($"Total Authorized Transfers: {linkedSSIReports.AllSSIReports.Count}").FontSize(10);
                        col.Item().Text($"Combined Value: {linkedSSIReports.AllSSIReports.Sum(s => s.TransferAmount):N0} ZAR").FontSize(10).Bold();
                        col.Item().PaddingTop(5);
                        foreach (var ssi in linkedSSIReports.AllSSIReports)
                        {
                            col.Item().PaddingTop(8).Border(1).BorderColor(Colors.Blue.Lighten3).Padding(8).Column(ssiCol =>
                            {
                                ssiCol.Item().Text($"SSI Reference: {ssi.SSIReferenceNumber}").Bold().FontSize(10);
                                ssiCol.Item().Text($"Beneficiary: {ssi.BeneficiaryName}").FontSize(9);
                                ssiCol.Item().Text($"Bank: {ssi.BankName} ({ssi.SwiftCode})").FontSize(9);
                                ssiCol.Item().Text($"Account: {ssi.AccountNumber} | Branch: {ssi.BranchCode}").FontSize(9);
                                ssiCol.Item().Text($"Amount: {ssi.TransferAmount:N0} {ssi.Currency}").FontSize(9).Bold();
                                ssiCol.Item().Text($"Authorization: {ssi.AuthorizationLevel}").FontSize(8).FontColor(Colors.Red.Medium);
                                ssiCol.Item().Text($"Certification ID: {ssi.CertificationId}").FontSize(8);
                            });
                        }

                        var signers = _signaturePolicy.GetSigners(out var overrideApplied);
                        col.Item().PaddingTop(12).Text("SIGNATORIES").SemiBold().FontSize(12).FontColor(Colors.Blue.Medium);
                        col.Item().Text(string.Join(", ", signers));
                        if (overrideApplied)
                            col.Item().Text("Internal Operation – Signature override applied").Italic();
                        
                        col.Item().PaddingTop(10).Text($"Generated at (UTC): {utcNow:O}");
                    });
                    page.Footer().AlignRight().Text("KoreNet • Automated PDF");
                });
            });

            using (var fs = new FileStream(filePath, FileMode.Create, FileAccess.Write, FileShare.None))
            {
                document.GeneratePdf(fs);
                await fs.FlushAsync();
            }

            if (_blob.IsConfigured)
            {
                await using var read = File.OpenRead(filePath);
                var url = await _blob.UploadAsync(_blob.GetContainer(), Path.GetFileName(filePath), read, "application/pdf", CancellationToken.None);
                return string.IsNullOrWhiteSpace(url) ? filePath : url;
            }

            return filePath;
        }

        public void RegisterGenerated(string transferId, string pdfPath)
        {
            _paths[transferId] = pdfPath;
            _inProgress.TryRemove(transferId, out _);
        }

        public Task<string?> GetPdfPathForTransferAsync(string transferId)
        {
            if (_paths.TryGetValue(transferId, out var path))
            {
                if (Uri.IsWellFormedUriString(path, UriKind.Absolute))
                    return Task.FromResult<string?>(path);
                if (File.Exists(path))
                    return Task.FromResult<string?>(path);
            }

            var baseDir = AppContext.BaseDirectory;
            var outDir = Path.Combine(baseDir, "payment_confirmations");
            if (Directory.Exists(outDir))
            {
                var files = Directory.GetFiles(outDir, $"SWIFT_MT103_CONFIRMATION_{transferId}_*.pdf")
                                     .OrderByDescending(f => f)
                                     .ToArray();
                if (files.Length > 0)
                {
                    _paths[transferId] = files[0];
                    return Task.FromResult<string?>(files[0]);
                }
            }

            return Task.FromResult<string?>(null);
        }

        public Task<bool> IsGenerationInProgressAsync(string transferId)
        {
            return Task.FromResult(_inProgress.ContainsKey(transferId));
        }

        public Task<(bool enqueued, string message)> EnqueueRegenerationAsync(string transferId)
        {
            _inProgress[transferId] = 1;
            return Task.FromResult((true, "Regeneration queued"));
        }

        public async Task GenerateOrRegenerateAsync(string transferId, CancellationToken ct)
        {
            try
            {
                var now = DateTime.UtcNow;
                var certificateSection = _complianceService.GetMt103CertificateSection();
                var doc = new Mt103Document
                {
                    Reference20 = transferId,
                    Field23B = "CRED",
                    ValueDate32A = now.ToString("yyMMdd"),
                    Currency = "USD",
                    Amount = 0.00m,
                    Field50K_Line1 = "KoreNet INF-01-SOV Vault Custody",
                    Field50K_Line2 = "KoreNet Primary Settlement Node",
                    Field52A = "KORENETVXXX",
                    Field57A = "CHASUS33",
                    BeneficiaryAccount = "UNKNOWN",
                    BeneficiaryName = "UNKNOWN",
                    ReferenceText = transferId,
                    KoreId = transferId,
                    IsDomestic = false,
                    RegulatoryComplianceCertificates = certificateSection
                };
                var path = await GenerateMt103PdfAsync(doc, transferId, now);
                RegisterGenerated(transferId, path);
            }
            finally
            {
                _inProgress.TryRemove(transferId, out _);
            }
        }
    }
}
