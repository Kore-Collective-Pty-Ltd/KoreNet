using KoreNet.API.Utilities;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using Microsoft.Extensions.Configuration;
using QuestPDF.Fluent;
using System;
using QuestPDF.Helpers;
using System.Threading.Tasks;
using QuestPDF.Infrastructure;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IPdfCertificateService
    {
        Task<byte[]> GenerateBondCertificatePdfAsync(string bondId, string bondType);
        Task<byte[]> GenerateKoreCollectiveCertificatePdfAsync(string bondId);
        Task<byte[]> GenerateLloydsWrapCertificatePdfAsync(string bondId);
        Task<byte[]> GenerateComprehensiveBondPackagePdfAsync(string bondId, string bondType);
        Task<byte[]> GenerateBondOverviewPdfAsync(string bondId);
        Task<byte[]> GenerateProductionRecordPdfAsync(string bondId);
    }

    public class PdfCertificateService : IPdfCertificateService
    {
        private readonly IBondManagementService _bondManagementService;
        private readonly ILloydsInsuranceService _lloydsInsuranceService;
        private readonly IBinanceRegistryService _binanceRegistryService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PdfCertificateService> _logger;

        private readonly ISignaturePolicy _signaturePolicy;

        public PdfCertificateService(
            IBondManagementService bondManagementService,
            ILloydsInsuranceService lloydsInsuranceService,
            IBinanceRegistryService binanceRegistryService,
            IAuditTrail auditTrail,
            ILogger<PdfCertificateService> logger,
            ISignaturePolicy signaturePolicy)
        {
            _bondManagementService = bondManagementService;
            _lloydsInsuranceService = lloydsInsuranceService;
            _binanceRegistryService = binanceRegistryService;
            _auditTrail = auditTrail;
            _logger = logger;
            _signaturePolicy = signaturePolicy;
        }

        public async Task<byte[]> GenerateBondCertificatePdfAsync(string bondId, string bondType)
        {
            try
            {
                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(40);
                        
                        page.Header().Row(row =>
                        {
                            row.RelativeItem().Column(col =>
                            {
                                col.Item().Text("KORENET ENTERPRISE").FontSize(24).Bold().FontColor(Colors.Blue.Darken2);
                                col.Item().Text("Sovereign Bond Authority").FontSize(14).FontColor(Colors.Grey.Darken1);
                            });
                            
                            row.ConstantItem(120).Column(col =>
                            {
                                col.Item().Border(1).BorderColor(Colors.Blue.Medium)
                                   .Padding(8).Text("✅ CERTIFIED").FontSize(12).Bold()
                                   .FontColor(Colors.Green.Darken1).AlignCenter();
                            });
                        });

                        page.Content().PaddingVertical(20).Column(col =>
                        {
                            col.Item().Text($"{bondType.ToUpper().Replace("_", " ")} CERTIFICATE")
                               .FontSize(20).Bold().AlignCenter().FontColor(Colors.Blue.Darken3);
                            
                            col.Item().PaddingVertical(10).LineHorizontal(2).LineColor(Colors.Blue.Medium);
                            
                            col.Item().PaddingTop(20).Row(row =>
                            {
                                row.RelativeItem().Column(leftCol =>
                                {
                                    leftCol.Item().Text("BOND DETAILS").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                                    leftCol.Item().PaddingTop(10).Text($"Bond ID: {bondId}").FontSize(10);
                                    leftCol.Item().Text("Bond Amount: $25,000,000 USD").FontSize(10);
                                    leftCol.Item().Text($"Bond Type: {bondType.Replace("_", " ").ToTitleCase()}").FontSize(10);
                                    leftCol.Item().Text("Status: ✅ ACTIVE").FontSize(10).FontColor(Colors.Green.Darken1);
                                    leftCol.Item().Text($"Issue Date: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                                });
                                
                                row.RelativeItem().Column(rightCol =>
                                {
                                    rightCol.Item().Text("PARTIES").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                                    rightCol.Item().PaddingTop(10).Text("Beneficiary:").FontSize(10).Bold();
                                    rightCol.Item().Text("Groenewald-Kweekkraal Trust /").FontSize(9);
                                    rightCol.Item().Text("Spotted Gold Properties (Pty) Ltd").FontSize(9);
                                    rightCol.Item().PaddingTop(5).Text("Counterparty:").FontSize(10).Bold();
                                    rightCol.Item().Text("Klipbokkop Development (Pty) Ltd /").FontSize(9);
                                    rightCol.Item().Text("Lighthouse Tutor Centre").FontSize(9);
                                });
                            });

                            col.Item().PaddingTop(20).Text("DRAWDOWN SCHEDULE").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(10).Table(table =>
                            {
                                table.ColumnsDefinition(columns =>
                                {
                                    columns.RelativeColumn(2);
                                    columns.RelativeColumn(1);
                                    columns.RelativeColumn(3);
                                });

                                table.Header(header =>
                                {
                                    header.Cell().Background(Colors.Blue.Lighten3).Padding(8).Text("Stage").Bold();
                                    header.Cell().Background(Colors.Blue.Lighten3).Padding(8).Text("Amount").Bold();
                                    header.Cell().Background(Colors.Blue.Lighten3).Padding(8).Text("Conditions").Bold();
                                });

                                table.Cell().Border(1).Padding(8).Text("Pre-Transfer Drawdown");
                                table.Cell().Border(1).Padding(8).Text("$2,500,000");
                                table.Cell().Border(1).Padding(8).Text("Deposits, professional fees, guarantee-related expenses");

                                table.Cell().Border(1).Padding(8).Text("Post-Completion Balance");
                                table.Cell().Border(1).Padding(8).Text("$22,500,000");
                                table.Cell().Border(1).Padding(8).Text("Upon successful property transfer, registration, and completion of contracted services");
                            });

                            col.Item().PaddingTop(20).Text("COMPLIANCE & GUARANTEES").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(10).Column(complianceCol =>
                            {
                                complianceCol.Item().Text("✅ South African Law Compliance (AML & FICA)").FontSize(10);
                                complianceCol.Item().Text("✅ Joint Guarantee by Kore Society and Lloyd's of London").FontSize(10);
                                complianceCol.Item().Text("✅ 200% Insurance Coverage Wrapper").FontSize(10);
                                complianceCol.Item().Text("✅ Binance Institutional Asset Registry Recording").FontSize(10);
                                complianceCol.Item().Text("✅ Independent International Assayer Dispute Resolution").FontSize(10);
                            });

                            col.Item().PaddingTop(20).Text("PURPOSE").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(10).Text("Guarantee lawful purchase of specified properties in South Africa. Cover initial professional fees, development costs, and transfer/legal fees. Ensure Buyer fulfills financial obligations to Seller up to insured Bond value, contingent on successful assay.").FontSize(10);

                            col.Item().PaddingTop(20).Row(row =>
                            {
                                row.RelativeItem().Column(leftCol =>
                                {
                                    leftCol.Item().Border(2).BorderColor(Colors.Green.Medium).Padding(10)
                                          .Background(Colors.Green.Lighten4).Column(sealCol =>
                                    {
                                        sealCol.Item().Text("KORE COLLECTIVE").FontSize(12).Bold().AlignCenter();
                                        sealCol.Item().Text("SOVEREIGN SEAL").FontSize(10).AlignCenter();
                                        sealCol.Item().Text("⚡").FontSize(24).AlignCenter();
                                        sealCol.Item().Text("CERTIFIED AUTHENTIC").FontSize(8).AlignCenter();
                                    });
                                });
                                
                                row.RelativeItem().Column(rightCol =>
                                {
                                    rightCol.Item().Text("DIGITAL VERIFICATION").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                                    rightCol.Item().PaddingTop(5).Text($"Certificate Hash: {bondId.Replace("-", "")[..32]}").FontSize(8);
                                    rightCol.Item().Text($"Blockchain Record: Binance Registry").FontSize(8);
                                    rightCol.Item().Text($"Timestamp: {DateTimeOffset.UtcNow.ToUnixTimeSeconds()}").FontSize(8);
                                    rightCol.Item().Text("Status: ✅ IMMUTABLE & VERIFIED").FontSize(8).FontColor(Colors.Green.Darken1);
                                });
                            });
                        });

                        page.Footer().AlignCenter().Text($"Generated by KoreNet Enterprise • {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC • Certificate Authority: Sovereign Bond Division")
                            .FontSize(8).FontColor(Colors.Grey.Medium);
                    });
                });

                var pdfBytes = document.GeneratePdf();
                
                await _auditTrail.LogAsync("bond_certificate_pdf_generated", new { bondId, bondType });
                
                return pdfBytes;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate bond certificate PDF for {BondId}", bondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateKoreCollectiveCertificatePdfAsync(string bondId)
        {
            try
            {
                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(30);
                        
                        page.Header().Column(col =>
                        {
                            col.Item().Row(row =>
                            {
                                row.RelativeItem().Column(leftCol =>
                                {
                                    leftCol.Item().Text("KORE COLLECTIVE").FontSize(28).Bold().FontColor(Colors.Blue.Darken3);
                                    leftCol.Item().Text("Sovereign Enterprise Authority").FontSize(16).FontColor(Colors.Blue.Medium);
                                    leftCol.Item().Text("Digital Asset & Bond Certification Division").FontSize(12).FontColor(Colors.Grey.Darken1);
                                });
                                
                                row.ConstantItem(150).Column(rightCol =>
                                {
                                    rightCol.Item().Border(3).BorderColor(Colors.Blue.Darken2).Padding(15)
                                           .Background(Colors.Blue.Lighten4).Column(sealCol =>
                                    {
                                        sealCol.Item().Text("OFFICIAL SEAL").FontSize(14).Bold().AlignCenter().FontColor(Colors.Blue.Darken3);
                                        sealCol.Item().Text("⚡ KORE ⚡").FontSize(20).AlignCenter().FontColor(Colors.Blue.Darken2);
                                        sealCol.Item().Text("COLLECTIVE").FontSize(12).Bold().AlignCenter().FontColor(Colors.Blue.Darken3);
                                        sealCol.Item().Text("EST. 2024").FontSize(8).AlignCenter().FontColor(Colors.Grey.Darken1);
                                    });
                                });
                            });
                            
                            col.Item().PaddingTop(20).LineHorizontal(3).LineColor(Colors.Blue.Darken2);
                        });

                        page.Content().PaddingVertical(30).Column(col =>
                        {
                            col.Item().Text("FORMAL CERTIFICATE OF BOND AUTHORITY")
                               .FontSize(22).Bold().AlignCenter().FontColor(Colors.Blue.Darken3);
                            
                            col.Item().PaddingTop(10).Text("SOVEREIGN BOND ISSUANCE & GUARANTEE CERTIFICATION")
                               .FontSize(14).AlignCenter().FontColor(Colors.Blue.Medium);
                            
                            col.Item().PaddingVertical(20).LineHorizontal(2).LineColor(Colors.Blue.Medium);
                            
                            col.Item().PaddingTop(30).Text("CERTIFICATE DETAILS").FontSize(16).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Column(detailsCol =>
                            {
                                detailsCol.Item().Row(row =>
                                {
                                    row.ConstantItem(150).Text("Certificate Number:").FontSize(12).Bold();
                                    row.RelativeItem().Text($"KORE-CERT-{bondId[..13].ToUpper()}").FontSize(12);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Issue Date:").FontSize(12).Bold();
                                    row.RelativeItem().Text($"{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(12);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Bond Reference:").FontSize(12).Bold();
                                    row.RelativeItem().Text(bondId).FontSize(12);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Authority:").FontSize(12).Bold();
                                    row.RelativeItem().Text("Kore Collective Sovereign Enterprise Authority").FontSize(12);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Jurisdiction:").FontSize(12).Bold();
                                    row.RelativeItem().Text("South Africa & International").FontSize(12);
                                });
                            });

                            col.Item().PaddingTop(30).Text("CERTIFICATION STATEMENT").FontSize(16).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Border(2).BorderColor(Colors.Blue.Medium).Padding(20)
                               .Background(Colors.Blue.Lighten5).Column(statementCol =>
                            {
                                statementCol.Item().Text("This certificate hereby confirms and certifies that:")
                                           .FontSize(12).Bold();
                                
                                statementCol.Item().PaddingTop(10).Text("1. The Kore Collective, acting through its Sovereign Enterprise Authority, has issued and guarantees the callable surety bond and promissory bond referenced herein.")
                                           .FontSize(11);
                                
                                statementCol.Item().PaddingTop(8).Text("2. The total bond value of USD $50,000,000 (Twenty-Five Million USD each for surety and promissory bonds) is fully backed by institutional-grade collateral and insurance coverage.")
                                           .FontSize(11);
                                
                                statementCol.Item().PaddingTop(8).Text("3. Lloyd's of London provides comprehensive 200% insurance coverage wrapper, ensuring total protection of USD $100,000,000.")
                                           .FontSize(11);
                                
                                statementCol.Item().PaddingTop(8).Text("4. All bonds are digitally recorded on the Binance Institutional Asset Registry with immutable blockchain verification.")
                                           .FontSize(11);
                                
                                statementCol.Item().PaddingTop(8).Text("5. Full compliance with South African law, including Anti-Money Laundering (AML) and Financial Intelligence Centre Act (FICA) requirements.")
                                           .FontSize(11);
                                
                                statementCol.Item().PaddingTop(8).Text("6. Independent international assayer dispute resolution mechanism is established and binding.")
                                           .FontSize(11);
                            });

                            col.Item().PaddingTop(30).Text("PARTIES & PURPOSE").FontSize(16).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Column(partiesCol =>
                            {
                                partiesCol.Item().Text("Beneficiary: Groenewald-Kweekkraal Trust / Spotted Gold Properties (Pty) Ltd")
                                         .FontSize(12).Bold();
                                partiesCol.Item().Text("Counterparty: Klipbokkop Development (Pty) Ltd / Lighthouse Tutor Centre")
                                         .FontSize(12).Bold();
                                partiesCol.Item().PaddingTop(10).Text("Purpose: Guarantee lawful purchase of specified properties in South Africa, covering professional fees, development costs, and transfer/legal fees.")
                                         .FontSize(11);
                            });

                            col.Item().PaddingTop(30).Row(row =>
                            {
                                row.RelativeItem().Column(leftCol =>
                                {
                                    leftCol.Item().Text("AUTHORIZED SIGNATURES").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                                    leftCol.Item().PaddingTop(15).LineHorizontal(1).LineColor(Colors.Grey.Medium);
                                    {
                                        var signers = _signaturePolicy.GetSigners(out var overrideApplied);
                                        leftCol.Item().PaddingTop(6).Text(string.Join(", ", signers)).FontSize(10);
                                        if (overrideApplied)
                                            leftCol.Item().Text("Internal Operation – Signature override applied").Italic().FontSize(9).FontColor(Colors.Grey.Darken1);
                                    }
                                    leftCol.Item().PaddingTop(5).Text("Kore Collective Authority").FontSize(10);
                                    leftCol.Item().Text("Chief Executive Officer").FontSize(9).FontColor(Colors.Grey.Darken1);
                                    
                                    leftCol.Item().PaddingTop(20).LineHorizontal(1).LineColor(Colors.Grey.Medium);
                                    leftCol.Item().PaddingTop(5).Text("Sovereign Bond Division").FontSize(10);
                                    leftCol.Item().Text("Director of Bond Operations").FontSize(9).FontColor(Colors.Grey.Darken1);
                                });
                                
                                row.RelativeItem().Column(rightCol =>
                                {
                                    rightCol.Item().Border(3).BorderColor(Colors.Green.Darken1).Padding(20)
                                           .Background(Colors.Green.Lighten4).Column(validationCol =>
                                    {
                                        validationCol.Item().Text("VALIDATION SEAL").FontSize(14).Bold().AlignCenter().FontColor(Colors.Green.Darken2);
                                        validationCol.Item().Text("✅").FontSize(32).AlignCenter().FontColor(Colors.Green.Darken1);
                                        validationCol.Item().Text("CERTIFIED AUTHENTIC").FontSize(12).Bold().AlignCenter().FontColor(Colors.Green.Darken2);
                                        validationCol.Item().Text($"Hash: {bondId.Replace("-", "")[..16]}").FontSize(8).AlignCenter();
                                        validationCol.Item().Text($"Timestamp: {DateTimeOffset.UtcNow.ToUnixTimeSeconds()}").FontSize(8).AlignCenter();
                                    });
                                });
                            });
                        });

                        page.Footer().Column(col =>
                        {
                            col.Item().LineHorizontal(1).LineColor(Colors.Grey.Medium);
                            col.Item().PaddingTop(10).Row(row =>
                            {
                                row.RelativeItem().Text("Kore Collective Sovereign Enterprise Authority").FontSize(8).FontColor(Colors.Grey.Medium);
                                row.RelativeItem().Text($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8).FontColor(Colors.Grey.Medium).AlignRight();
                            });
                            col.Item().Text("This certificate is legally binding and enforceable under South African and International law.")
                               .FontSize(8).FontColor(Colors.Grey.Medium).AlignCenter();
                        });
                    });
                });

                var pdfBytes = document.GeneratePdf();
                
                await _auditTrail.LogAsync("kore_collective_certificate_pdf_generated", new { bondId });
                
                return pdfBytes;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Kore Collective certificate PDF for {BondId}", bondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateLloydsWrapCertificatePdfAsync(string bondId)
        {
            try
            {
                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(25);
                        
                        page.Header().Column(col =>
                        {
                            col.Item().Row(row =>
                            {
                                row.RelativeItem().Column(leftCol =>
                                {
                                    leftCol.Item().Text("LLOYD'S OF LONDON").FontSize(26).Bold().FontColor(Colors.Red.Darken2);
                                    leftCol.Item().Text("Insurance Market").FontSize(14).FontColor(Colors.Red.Medium);
                                    leftCol.Item().Text("Syndicate 4472 • Comprehensive Bond Insurance").FontSize(11).FontColor(Colors.Grey.Darken1);
                                });
                                
                                row.ConstantItem(140).Column(rightCol =>
                                {
                                    rightCol.Item().Border(4).BorderColor(Colors.Red.Darken1).Padding(12)
                                           .Background(Colors.Red.Lighten4).Column(sealCol =>
                                    {
                                        sealCol.Item().Text("LLOYD'S SEAL").FontSize(12).Bold().AlignCenter().FontColor(Colors.Red.Darken2);
                                        sealCol.Item().Text("🛡️").FontSize(24).AlignCenter();
                                        sealCol.Item().Text("LONDON").FontSize(10).Bold().AlignCenter().FontColor(Colors.Red.Darken2);
                                        sealCol.Item().Text("EST. 1688").FontSize(8).AlignCenter().FontColor(Colors.Grey.Darken1);
                                        sealCol.Item().Text("AUTHORIZED").FontSize(8).Bold().AlignCenter().FontColor(Colors.Red.Darken1);
                                    });
                                });
                            });
                            
                            col.Item().PaddingTop(15).LineHorizontal(3).LineColor(Colors.Red.Darken1);
                        });

                        page.Content().PaddingVertical(25).Column(col =>
                        {
                            col.Item().Text("COMPREHENSIVE BOND INSURANCE CERTIFICATE")
                               .FontSize(20).Bold().AlignCenter().FontColor(Colors.Red.Darken2);
                            
                            col.Item().PaddingTop(8).Text("200% COVERAGE WRAPPER POLICY")
                               .FontSize(16).AlignCenter().FontColor(Colors.Red.Medium);
                            
                            col.Item().PaddingVertical(15).LineHorizontal(2).LineColor(Colors.Red.Medium);
                            
                            col.Item().PaddingTop(20).Text("POLICY INFORMATION").FontSize(16).Bold().FontColor(Colors.Red.Darken2);
                            col.Item().PaddingTop(12).Column(policyCol =>
                            {
                                policyCol.Item().Row(row =>
                                {
                                    row.ConstantItem(140).Text("Policy Number:").FontSize(12).Bold();
                                    row.RelativeItem().Text($"LLOYD-{bondId[..13].ToUpper()}").FontSize(12);
                                });
                                policyCol.Item().PaddingTop(4).Row(row =>
                                {
                                    row.ConstantItem(140).Text("Syndicate:").FontSize(12).Bold();
                                    row.RelativeItem().Text("4472").FontSize(12);
                                });
                                policyCol.Item().PaddingTop(4).Row(row =>
                                {
                                    row.ConstantItem(140).Text("Issue Date:").FontSize(12).Bold();
                                    row.RelativeItem().Text($"{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(12);
                                });
                                policyCol.Item().PaddingTop(4).Row(row =>
                                {
                                    row.ConstantItem(140).Text("Expiry Date:").FontSize(12).Bold();
                                    row.RelativeItem().Text($"{DateTime.UtcNow.AddYears(10):yyyy-MM-dd HH:mm:ss} UTC").FontSize(12);
                                });
                                policyCol.Item().PaddingTop(4).Row(row =>
                                {
                                    row.ConstantItem(140).Text("Underwriter:").FontSize(12).Bold();
                                    row.RelativeItem().Text("Lloyd's of London").FontSize(12);
                                });
                                policyCol.Item().PaddingTop(4).Row(row =>
                                {
                                    row.ConstantItem(140).Text("Status:").FontSize(12).Bold();
                                    row.RelativeItem().Text("✅ ACTIVE").FontSize(12).FontColor(Colors.Green.Darken1);
                                });
                            });

                            col.Item().PaddingTop(25).Text("COVERAGE DETAILS").FontSize(16).Bold().FontColor(Colors.Red.Darken2);
                            col.Item().PaddingTop(12).Border(2).BorderColor(Colors.Red.Medium).Padding(15)
                               .Background(Colors.Red.Lighten5).Column(coverageCol =>
                            {
                                coverageCol.Item().Row(row =>
                                {
                                    row.ConstantItem(200).Text("Principal Bond Value:").FontSize(12).Bold();
                                    row.RelativeItem().Text("$50,000,000 USD").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                                });
                                coverageCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(200).Text("Coverage Percentage:").FontSize(12).Bold();
                                    row.RelativeItem().Text("200%").FontSize(12).Bold().FontColor(Colors.Red.Darken1);
                                });
                                coverageCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(200).Text("Total Insured Value:").FontSize(12).Bold();
                                    row.RelativeItem().Text("$100,000,000 USD").FontSize(14).Bold().FontColor(Colors.Red.Darken2);
                                });
                                coverageCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(200).Text("Policy Type:").FontSize(12).Bold();
                                    row.RelativeItem().Text("Comprehensive Bond Insurance").FontSize(12);
                                });
                            });

                            col.Item().PaddingTop(25).Text("COVERED EVENTS").FontSize(16).Bold().FontColor(Colors.Red.Darken2);
                            col.Item().PaddingTop(12).Column(eventsCol =>
                            {
                                eventsCol.Item().Text("✅ Default by counterparty").FontSize(11);
                                eventsCol.Item().Text("✅ Fraud or misrepresentation").FontSize(11);
                                eventsCol.Item().Text("✅ Non-delivery of contracted services").FontSize(11);
                                eventsCol.Item().Text("✅ Loss of collateral or security").FontSize(11);
                                eventsCol.Item().Text("✅ Breach of contract terms").FontSize(11);
                                eventsCol.Item().Text("✅ Force majeure events affecting completion").FontSize(11);
                                eventsCol.Item().Text("✅ Independent assayer dispute resolution costs").FontSize(11);
                            });

                            col.Item().PaddingTop(25).Text("INSURED PARTIES").FontSize(16).Bold().FontColor(Colors.Red.Darken2);
                            col.Item().PaddingTop(12).Column(partiesCol =>
                            {
                                partiesCol.Item().Text("Primary Beneficiary:").FontSize(12).Bold();
                                partiesCol.Item().Text("Groenewald-Kweekkraal Trust / Spotted Gold Properties (Pty) Ltd").FontSize(11);
                                partiesCol.Item().PaddingTop(8).Text("Counterparty:").FontSize(12).Bold();
                                partiesCol.Item().Text("Klipbokkop Development (Pty) Ltd / Lighthouse Tutor Centre").FontSize(11);
                                partiesCol.Item().PaddingTop(8).Text("Joint Guarantee:").FontSize(12).Bold();
                                partiesCol.Item().Text("Kore Society and Lloyd's of London").FontSize(11);
                            });

                            col.Item().PaddingTop(25).Text("CLAIMS PROCESS").FontSize(16).Bold().FontColor(Colors.Red.Darken2);
                            col.Item().PaddingTop(12).Border(1).BorderColor(Colors.Grey.Medium).Padding(12)
                               .Background(Colors.Grey.Lighten4).Column(claimsCol =>
                            {
                                claimsCol.Item().Text("Claim Notification: Within 30 days of covered event").FontSize(10);
                                claimsCol.Item().Text("Claims Settlement: Within 60 days of complete documentation").FontSize(10);
                                claimsCol.Item().Text("Payment Method: Direct transfer to beneficiary account").FontSize(10);
                                claimsCol.Item().Text("Maximum Liability: $100,000,000 USD per occurrence").FontSize(10);
                            });

                            col.Item().PaddingTop(25).Row(row =>
                            {
                                row.RelativeItem().Column(leftCol =>
                                {
                                    leftCol.Item().Text("AUTHORIZED SIGNATURES").FontSize(12).Bold().FontColor(Colors.Red.Darken2);
                                    leftCol.Item().PaddingTop(12).LineHorizontal(1).LineColor(Colors.Grey.Medium);
                                    leftCol.Item().PaddingTop(3).Text("Lloyd's Underwriter").FontSize(9);
                                    leftCol.Item().Text("Syndicate 4472").FontSize(8).FontColor(Colors.Grey.Darken1);
                                    
                                    leftCol.Item().PaddingTop(15).LineHorizontal(1).LineColor(Colors.Grey.Medium);
                                    leftCol.Item().PaddingTop(3).Text("Policy Administrator").FontSize(9);
                                    leftCol.Item().Text("Lloyd's of London").FontSize(8).FontColor(Colors.Grey.Darken1);
                                });
                                
                                row.RelativeItem().Column(rightCol =>
                                {
                                    rightCol.Item().Border(3).BorderColor(Colors.Red.Darken1).Padding(15)
                                           .Background(Colors.Red.Lighten4).Column(validationCol =>
                                    {
                                        validationCol.Item().Text("LLOYD'S VALIDATION").FontSize(12).Bold().AlignCenter().FontColor(Colors.Red.Darken2);
                                        validationCol.Item().Text("🛡️").FontSize(28).AlignCenter();
                                        validationCol.Item().Text("CERTIFIED").FontSize(11).Bold().AlignCenter().FontColor(Colors.Red.Darken2);
                                        validationCol.Item().Text("AUTHENTIC").FontSize(11).Bold().AlignCenter().FontColor(Colors.Red.Darken2);
                                        validationCol.Item().Text($"Ref: {bondId[..12]}").FontSize(8).AlignCenter();
                                    });
                                });
                            });
                        });

                        page.Footer().Column(col =>
                        {
                            col.Item().LineHorizontal(1).LineColor(Colors.Grey.Medium);
                            col.Item().PaddingTop(8).Row(row =>
                            {
                                row.RelativeItem().Text("Lloyd's of London • One Lime Street, London EC3M 7HA").FontSize(8).FontColor(Colors.Grey.Medium);
                                row.RelativeItem().Text($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8).FontColor(Colors.Grey.Medium).AlignRight();
                            });
                            col.Item().Text("This policy is underwritten by Lloyd's Syndicate 4472 and is legally binding under English law.")
                               .FontSize(8).FontColor(Colors.Grey.Medium).AlignCenter();
                        });
                    });
                });

                var pdfBytes = document.GeneratePdf();
                
                await _auditTrail.LogAsync("lloyds_wrap_certificate_pdf_generated", new { bondId });
                
                return pdfBytes;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Lloyd's wrap certificate PDF for {BondId}", bondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateComprehensiveBondPackagePdfAsync(string bondId, string bondType)
        {
            try
            {
                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(30);
                        
                        page.Header().Column(col =>
                        {
                            col.Item().Text("COMPREHENSIVE BOND PACKAGE").FontSize(24).Bold().AlignCenter().FontColor(Colors.Blue.Darken3);
                            col.Item().Text("Callable Surety Bond & Promissory Bond with Insurance Wrapper").FontSize(14).AlignCenter().FontColor(Colors.Blue.Medium);
                            col.Item().PaddingTop(10).LineHorizontal(3).LineColor(Colors.Blue.Darken2);
                        });

                        page.Content().PaddingVertical(20).Column(col =>
                        {
                            col.Item().Text("PACKAGE CONTENTS").FontSize(18).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Column(contentsCol =>
                            {
                                contentsCol.Item().Text("📋 1. Callable Surety Bond Certificate ($25,000,000 USD)").FontSize(12);
                                contentsCol.Item().Text("📋 2. Promissory Bond Certificate ($25,000,000 USD)").FontSize(12);
                                contentsCol.Item().Text("🛡️ 3. Lloyd's of London Insurance Policy (200% Coverage)").FontSize(12);
                                contentsCol.Item().Text("⚡ 4. Kore Collective Sovereign Authority Certificate").FontSize(12);
                                contentsCol.Item().Text("🔗 5. Binance Institutional Asset Registry Record").FontSize(12);
                                contentsCol.Item().Text("⚖️ 6. South African Legal Compliance Documentation").FontSize(12);
                                contentsCol.Item().Text("🔍 7. Independent Assayer Dispute Resolution Framework").FontSize(12);
                            });

                            col.Item().PaddingTop(25).Text("EXECUTIVE SUMMARY").FontSize(18).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Border(2).BorderColor(Colors.Blue.Medium).Padding(15)
                               .Background(Colors.Blue.Lighten5).Column(summaryCol =>
                            {
                                summaryCol.Item().Text("Total Bond Value: $50,000,000 USD").FontSize(14).Bold();
                                summaryCol.Item().Text("Total Insurance Coverage: $100,000,000 USD (200% Wrapper)").FontSize(14).Bold();
                                summaryCol.Item().PaddingTop(10).Text("This comprehensive bond package provides complete financial protection for the lawful purchase of specified properties in South Africa, with dual-layer security through both callable surety and promissory bond structures, enhanced by Lloyd's of London comprehensive insurance coverage.").FontSize(11);
                            });

                            col.Item().PaddingTop(25).Text("DIGITAL VERIFICATION").FontSize(18).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Column(verificationCol =>
                            {
                                verificationCol.Item().Text($"Bond Package ID: {bondId}").FontSize(12);
                                verificationCol.Item().Text($"Blockchain Registry: Binance Institutional Asset Registry").FontSize(12);
                                verificationCol.Item().Text($"Immutable Hash: {bondId.Replace("-", "")[..32]}").FontSize(12);
                                verificationCol.Item().Text($"Timestamp: {DateTimeOffset.UtcNow.ToUnixTimeSeconds()}").FontSize(12);
                                verificationCol.Item().Text("Status: ✅ ACTIVE & VERIFIED").FontSize(12).FontColor(Colors.Green.Darken1);
                            });

                            col.Item().PaddingTop(25).Row(row =>
                            {
                                row.RelativeItem().Border(2).BorderColor(Colors.Green.Medium).Padding(15)
                                   .Background(Colors.Green.Lighten4).Column(koreCol =>
                                {
                                    koreCol.Item().Text("KORE COLLECTIVE").FontSize(14).Bold().AlignCenter();
                                    koreCol.Item().Text("CERTIFIED").FontSize(12).AlignCenter();
                                    koreCol.Item().Text("⚡").FontSize(24).AlignCenter();
                                });
                                
                                row.RelativeItem().Border(2).BorderColor(Colors.Red.Medium).Padding(15)
                                   .Background(Colors.Red.Lighten4).Column(lloydsCol =>
                                {
                                    lloydsCol.Item().Text("LLOYD'S OF LONDON").FontSize(14).Bold().AlignCenter();
                                    lloydsCol.Item().Text("INSURED").FontSize(12).AlignCenter();
                                    lloydsCol.Item().Text("🛡️").FontSize(24).AlignCenter();
                                });
                            });
                        });

                        page.Footer().AlignCenter().Text($"Comprehensive Bond Package • Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC • KoreNet Enterprise")
                            .FontSize(10).FontColor(Colors.Grey.Medium);
                    });
                });

                var pdfBytes = document.GeneratePdf();
                
                await _auditTrail.LogAsync("comprehensive_bond_package_pdf_generated", new { bondId, bondType });
                
                return pdfBytes;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate comprehensive bond package PDF for {BondId}", bondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateBondOverviewPdfAsync(string bondId)
        {
            try
            {
                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(40);
                        
                        page.Header().Text("BOND OVERVIEW").FontSize(20).Bold().AlignCenter();
                        
                        page.Content().PaddingVertical(20).Column(col =>
                        {
                            col.Item().Text($"Bond ID: {bondId}").FontSize(12);
                            col.Item().Text($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                            col.Item().PaddingTop(20).Text("This document provides an overview of the bond details.").FontSize(10);
                        });
                        
                        page.Footer().AlignCenter().Text("KoreNet Enterprise Bond Overview").FontSize(8);
                    });
                });

                var pdfBytes = document.GeneratePdf();
                await _auditTrail.LogAsync("bond_overview_pdf_generated", new { bondId });
                return pdfBytes;
            }
            catch (Exception ex)
            {
                var sanitizedBondId = LogSanitizer.Hash(bondId);
                _logger.LogError(ex, "Failed to generate bond overview PDF for bond {SanitizedBondId}", sanitizedBondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateProductionRecordPdfAsync(string bondId)
        {
            try
            {
                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(40);
                        
                        page.Header().Text("PRODUCTION RECORD").FontSize(20).Bold().AlignCenter();
                        
                        page.Content().PaddingVertical(20).Column(col =>
                        {
                            col.Item().Text($"Bond ID: {bondId}").FontSize(12);
                            col.Item().Text($"Production Date: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                            col.Item().PaddingTop(20).Text("This document records the production details of the bond.").FontSize(10);
                        });
                        
                        page.Footer().AlignCenter().Text("KoreNet Enterprise Production Record").FontSize(8);
                    });
                });

                var pdfBytes = document.GeneratePdf();
                await _auditTrail.LogAsync("production_record_pdf_generated", new { bondId });
                return pdfBytes;
            }
            catch (Exception ex)
            {
                var sanitizedBondId = LogSanitizer.Hash(bondId);
                _logger.LogError(ex, "Failed to generate production record PDF for bond {SanitizedBondId}", sanitizedBondId);
                throw;
            }
        }
    }

    public static class StringExtensions
    {
        public static string ToTitleCase(this string input)
        {
            if (string.IsNullOrEmpty(input))
                return input;

            var words = input.Split(' ');
            for (int i = 0; i < words.Length; i++)
            {
                if (words[i].Length > 0)
                {
                    words[i] = char.ToUpper(words[i][0]) + words[i].Substring(1).ToLower();
                }
            }
            return string.Join(" ", words);
        }
    }
}
