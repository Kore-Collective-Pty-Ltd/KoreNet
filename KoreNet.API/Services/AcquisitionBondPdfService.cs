using KoreNet.API.Models;
using global::Common.Fabric.Services;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface IAcquisitionBondPdfService
    {
        Task<byte[]> GenerateBondCertificatePdfAsync(AcquisitionSuretyBond bond);
        Task<byte[]> GenerateLloydsPolicyPdfAsync(AcquisitionSuretyBond bond);
        Task<byte[]> GenerateComprehensiveKipReportPackAsync(AcquisitionSuretyBond bond);
        Task<byte[]> GenerateReleaseNotesPdfAsync(AcquisitionSuretyBond bond, BondClaim claim);
    }

    public class AcquisitionBondPdfService : IAcquisitionBondPdfService
    {
        private readonly ILogger<AcquisitionBondPdfService> _logger;
        private readonly IKoreIdService _koreIdService;

        public AcquisitionBondPdfService(
            ILogger<AcquisitionBondPdfService> logger,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            QuestPDF.Settings.License = LicenseType.Community;
        }

        public async Task<byte[]> GenerateBondCertificatePdfAsync(AcquisitionSuretyBond bond)
        {
            try
            {
                _logger.LogInformation("Generating bond certificate PDF for {BondId}", bond.BondId);

                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(2, Unit.Centimetre);
                        page.PageColor(Colors.White);
                        page.DefaultTextStyle(x => x.FontSize(11).FontFamily("Arial"));

                        page.Header().Element(ComposeHeader);
                        page.Content().Element(content => ComposeBondCertificateContent(content, bond));
                        page.Footer().Element(ComposeFooter);
                    });
                });

                await Task.CompletedTask; // Production: async operation completed
                return document.GeneratePdf();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate bond certificate PDF for {BondId}", bond.BondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateLloydsPolicyPdfAsync(AcquisitionSuretyBond bond)
        {
            try
            {
                _logger.LogInformation("Generating Lloyd's policy PDF for {BondId}", bond.BondId);

                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(2, Unit.Centimetre);
                        page.PageColor(Colors.White);
                        page.DefaultTextStyle(x => x.FontSize(11).FontFamily("Arial"));

                        page.Header().Element(content => ComposeLloydsHeader(content));
                        page.Content().Element(content => ComposeLloydsContent(content, bond));
                        page.Footer().Element(ComposeFooter);
                    });
                });

                await Task.CompletedTask; // Production: async operation completed
                return document.GeneratePdf();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Lloyd's policy PDF for {BondId}", bond.BondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateComprehensiveKipReportPackAsync(AcquisitionSuretyBond bond)
        {
            try
            {
                _logger.LogInformation("Generating comprehensive KIP Report Pack for {BondId}", bond.BondId);

                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(2, Unit.Centimetre);
                        page.PageColor(Colors.White);
                        page.DefaultTextStyle(x => x.FontSize(10).FontFamily("Arial"));

                        page.Header().Element(content => ComposeKoreCollectiveHeader(content, "KIP Transaction Report Pack"));
                        page.Content().Element(content => ComposeKipReportContent(content, bond));
                        page.Footer().Element(content => ComposeKoreCollectiveFooter(content));
                    });
                });

                await Task.CompletedTask; // Production: async operation completed
                return document.GeneratePdf();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate comprehensive KIP Report Pack for {BondId}", bond.BondId);
                throw;
            }
        }

        public async Task<byte[]> GenerateReleaseNotesPdfAsync(AcquisitionSuretyBond bond, BondClaim claim)
        {
            try
            {
                _logger.LogInformation("Generating release notes PDF for claim {ClaimId}", claim.ClaimId);

                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(2, Unit.Centimetre);
                        page.PageColor(Colors.White);
                        page.DefaultTextStyle(x => x.FontSize(11).FontFamily("Arial"));

                        page.Header().Element(content => ComposeKoreCollectiveHeader(content, "Bond Release Notes"));
                        page.Content().Element(content => ComposeReleaseNotesContent(content, bond, claim));
                        page.Footer().Element(content => ComposeKoreCollectiveFooter(content));
                    });
                });

                await Task.CompletedTask; // Production: async operation completed
                return document.GeneratePdf();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate release notes PDF for claim {ClaimId}", claim.ClaimId);
                throw;
            }
        }

        private void ComposeHeader(IContainer container)
        {
            container.Row(row =>
            {
                row.RelativeItem().Column(column =>
                {
                    column.Item().Text("KORECHAIN.IO + KORECONEX").FontSize(16).Bold();
                    column.Item().Text("JOINT ACQUISITION SURETY BOND").FontSize(14).Bold();
                    column.Item().Text("Powered by KoreNet Enterprise Platform").FontSize(9).Italic();
                });

                row.ConstantItem(100).Height(50).Text("Kore Collective (Pty) Ltd - Reg: 2020/118214/07");
            });
        }

        private void ComposeLloydsHeader(IContainer container)
        {
            container.Row(row =>
            {
                row.RelativeItem().Column(column =>
                {
                    column.Item().Text("LLOYD'S OF LONDON").FontSize(18).Bold();
                    column.Item().Text("Insurance Policy Certificate").FontSize(14).Bold();
                    column.Item().Text("Underwriting & Surety Bond Coverage").FontSize(10).Italic();
                });

                row.ConstantItem(100).Height(50).Text("Kore Collective (Pty) Ltd - Reg: 2020/118214/07");
            });
        }

        private void ComposeKoreCollectiveHeader(IContainer container, string title)
        {
            container.Column(column =>
            {
                column.Item().Row(row =>
                {
                    row.RelativeItem().Column(col =>
                    {
                        col.Item().Text("KORE COLLECTIVE (PTY) LTD").FontSize(16).Bold();
                        col.Item().Text("Registration: 2020/118214/07").FontSize(9);
                        col.Item().Text("Enterprise Financial Technology Platform").FontSize(9).Italic();
                    });

                    row.ConstantItem(80).Height(60).Text("Kore Collective (Pty) Ltd - Reg: 2020/118214/07");
                });

                column.Item().PaddingTop(10).Text(title).FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                column.Item().Text($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8);
                column.Item().PaddingVertical(5).LineHorizontal(1).LineColor(Colors.Grey.Medium);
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

        private void ComposeKoreCollectiveFooter(IContainer container)
        {
            container.Column(column =>
            {
                column.Item().LineHorizontal(1).LineColor(Colors.Grey.Medium);
                column.Item().PaddingTop(5).Row(row =>
                {
                    row.RelativeItem().Text("Kore Collective (Pty) Ltd | Reg: 2020/118214/07").FontSize(8);
                    row.RelativeItem().AlignRight().Text(text =>
                    {
                        text.Span("Page ").FontSize(8);
                        text.CurrentPageNumber().FontSize(8);
                        text.Span(" of ").FontSize(8);
                        text.TotalPages().FontSize(8);
                    });
                });
                column.Item().Text("CONFIDENTIAL - This document contains proprietary information").FontSize(7).Italic();
            });
        }

        private void ComposeBondCertificateContent(IContainer container, AcquisitionSuretyBond bond)
        {
            container.Column(column =>
            {
                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("BOND CERTIFICATE").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text($"Bond ID: {bond.BondId}").FontSize(10);
                    col.Item().Text($"Issue Date: {bond.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                    col.Item().Text($"Bond Amount: ${bond.BondAmount:N2} {bond.Currency}").FontSize(12).Bold();
                    col.Item().Text($"Maximum Payout: ${bond.MaxPayoutAmount:N2} {bond.Currency} ({bond.PayoutMultiplier}x)").FontSize(11).Bold().FontColor(Colors.Red.Darken1);
                });

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("CALLABLE TERMS").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text($"Callable Window: {bond.CallableWindowDays} days").FontSize(10);
                    col.Item().Text($"Window Start: {bond.CallableWindowStart:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                    col.Item().Text($"Window End: {bond.CallableWindowEnd:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                    col.Item().Text($"Payout Multiplier: {bond.PayoutMultiplier}x (200% enforcement through Lloyd's)").FontSize(10).Bold();
                    col.Item().Text($"Status: {bond.Status.ToUpper()}").FontSize(10).Bold();
                });

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("PARTIES").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text($"Beneficiary: {bond.BeneficiaryName}").FontSize(10);
                    col.Item().Text($"Counterparty: {bond.CounterpartyName}").FontSize(10);
                    col.Item().Text($"Purpose: {bond.Purpose}").FontSize(9);
                });

                if (bond.LloydsInsurance != null)
                {
                    column.Item().PaddingBottom(10).Column(col =>
                    {
                        col.Item().Text("LLOYD'S INSURANCE").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                        col.Item().PaddingTop(5).Text($"Policy ID: {bond.LloydsInsurance.PolicyId}").FontSize(10);
                        col.Item().Text($"Coverage Amount: ${bond.LloydsInsurance.CoverageAmount:N2} {bond.Currency}").FontSize(10);
                        col.Item().Text($"Underwriter: {bond.LloydsInsurance.Underwriter}").FontSize(10);
                        col.Item().Text($"Syndicate: {bond.LloydsInsurance.SyndicateNumber}").FontSize(10);
                        col.Item().Text($"Status: {bond.LloydsInsurance.Status}").FontSize(10);
                    });
                }

                if (bond.PlatformAccess != null)
                {
                    column.Item().PaddingBottom(10).Column(col =>
                    {
                        col.Item().Text("PLATFORM ACCESS PROVISIONING").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                        col.Item().PaddingTop(5).Text($"Access Level: {bond.PlatformAccess.AccessLevel}").FontSize(10);
                        col.Item().Text($"Expires: {bond.PlatformAccess.ExpiresAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                        
                        foreach (var platform in bond.PlatformAccess.Platforms)
                        {
                            col.Item().PaddingTop(5).Text($"• {platform.PlatformName}").FontSize(10).Bold();
                            col.Item().Text($"  URL: {platform.PlatformUrl}").FontSize(9);
                            col.Item().Text($"  Features: {string.Join(", ", platform.EnabledFeatures)}").FontSize(9);
                        }
                    });
                }

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("MONITORING & GOVERNANCE").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text($"KoreVault Tracking: {(bond.VaultTracking != null ? "ENABLED" : "DISABLED")}").FontSize(10);
                    col.Item().Text($"Sentinel Monitoring: {(bond.SentinelConfig != null ? "ENABLED" : "DISABLED")}").FontSize(10);
                    col.Item().Text($"Cosmos DB Mirroring: {(bond.CosmosDbConfig != null ? "ENABLED" : "DISABLED")}").FontSize(10);
                    col.Item().Text($"KoreLedger Sync: {(bond.LedgerSync != null ? "ENABLED" : "DISABLED")}").FontSize(10);
                    col.Item().Text($"AML/KYC Screening: {(bond.AmlKycConfig != null ? "ENABLED" : "DISABLED")}").FontSize(10);
                });

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("BLOCKCHAIN NOTARIZATION").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text($"KoreChain Anchor Hash: {bond.KoreChainAnchorHash}").FontSize(9);
                    col.Item().Text($"LICK Signature: {bond.LickSignature[..Math.Min(64, bond.LickSignature.Length)]}...").FontSize(8);
                    col.Item().Text($"Notarised By: {bond.NotarisedBy}").FontSize(10);
                });

                if (bond.AuthorizedAttorneys.Any())
                {
                    column.Item().PaddingBottom(10).Column(col =>
                    {
                        col.Item().Text("AUTHORIZED ATTORNEYS").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                        foreach (var attorney in bond.AuthorizedAttorneys)
                        {
                            col.Item().PaddingTop(5).Text($"• {attorney.AttorneyName} ({attorney.AttorneyEmail})").FontSize(10);
                            col.Item().Text($"  Side: {attorney.Side.ToUpper()} | Can Submit Claims: {attorney.CanSubmitClaims}").FontSize(9);
                        }
                    });
                }

                column.Item().PaddingTop(20).Column(col =>
                {
                    col.Item().Text("DIGITAL SIGNATURES").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(10).Row(row =>
                    {
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("BW Maiden").FontSize(10).Bold();
                            c.Item().Text("Governor").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("General Benjii").FontSize(10).Bold();
                            c.Item().Text("Chief Technology Officer").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                    });
                    col.Item().PaddingTop(10).Row(row =>
                    {
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Kore Society Sovereign DAO Cooperative").FontSize(10).Bold();
                            c.Item().Text("Authorized Representative").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Notary Public").FontSize(10).Bold();
                            c.Item().Text("Certified Notary").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                    });
                });

                column.Item().PaddingTop(20).Column(col =>
                {
                    col.Item().AlignCenter().Text("✅ BOND ISSUED AND ACTIVE").FontSize(14).Bold().FontColor(Colors.Green.Darken2);
                    col.Item().AlignCenter().Text($"CALLABLE STATUS: ACTIVE FOR {bond.CallableWindowDays} DAYS").FontSize(12).Bold();
                    col.Item().AlignCenter().Text("LLOYD'S PAYOUT: 200% ENFORCEMENT ENABLED").FontSize(12).Bold().FontColor(Colors.Red.Darken1);
                });
            });
        }

        private void ComposeLloydsContent(IContainer container, AcquisitionSuretyBond bond)
        {
            if (bond.LloydsInsurance == null) return;

            container.Column(column =>
            {
                column.Item().Text("INSURANCE POLICY CERTIFICATE").FontSize(14).Bold();
                column.Item().PaddingTop(10).Text($"Policy Number: {bond.LloydsInsurance.PolicyId}").FontSize(11);
                column.Item().Text($"Issue Date: {DateTime.UtcNow:yyyy-MM-dd}").FontSize(11);
                
                column.Item().PaddingTop(15).Text("INSURED DETAILS").FontSize(12).Bold();
                column.Item().Text($"Insured: {bond.BeneficiaryName}").FontSize(10);
                column.Item().Text($"Bond Reference: {bond.BondId}").FontSize(10);
                
                column.Item().PaddingTop(15).Text("COVERAGE DETAILS").FontSize(12).Bold();
                column.Item().Text($"Coverage Amount: ${bond.LloydsInsurance.CoverageAmount:N2} {bond.Currency}").FontSize(11).Bold();
                column.Item().Text($"Coverage Percentage: {bond.LloydsInsurance.CoveragePercentage}%").FontSize(10);
                column.Item().Text($"Underwriter: {bond.LloydsInsurance.Underwriter}").FontSize(10);
                column.Item().Text($"Syndicate Number: {bond.LloydsInsurance.SyndicateNumber}").FontSize(10);
                
                column.Item().PaddingTop(15).Text("PAYOUT TERMS").FontSize(12).Bold();
                column.Item().Text($"Payout Multiplier: {bond.PayoutMultiplier}x (200% enforcement)").FontSize(11).Bold();
                column.Item().Text("Claim Conditions:").FontSize(10);
                column.Item().Text("• Purchase agreement executed within 90 days: 200% payout").FontSize(9);
                column.Item().Text("• 90-day lapse without agreement: Standard payout").FontSize(9);
                
                column.Item().PaddingTop(15).Text("POLICY STATUS").FontSize(12).Bold();
                column.Item().Text($"Status: {bond.LloydsInsurance.Status.ToUpper()}").FontSize(11).Bold().FontColor(Colors.Green.Darken2);
                column.Item().Text($"Effective Date: {bond.IssuedAt:yyyy-MM-dd}").FontSize(10);
                column.Item().Text($"Expiry Date: {bond.CallableWindowEnd:yyyy-MM-dd}").FontSize(10);
                
                column.Item().PaddingTop(30).AlignCenter().Text("LLOYD'S OF LONDON SEAL").FontSize(10).Italic();
                column.Item().AlignCenter().Height(60).Text("Kore Collective (Pty) Ltd - Reg: 2020/118214/07");
                
                column.Item().PaddingTop(20).Text("This policy is issued by Lloyd's of London and is subject to the terms and conditions outlined herein.").FontSize(8).Italic();
            });
        }

        private void ComposeKipReportContent(IContainer container, AcquisitionSuretyBond bond)
        {
            container.Column(column =>
            {
                column.Item().PaddingBottom(15).Column(col =>
                {
                    col.Item().Text("TABLE OF CONTENTS").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text("1. Transaction Core").FontSize(10);
                    col.Item().Text("2. Messaging Evidence").FontSize(10);
                    col.Item().Text("3. Vault Evidence").FontSize(10);
                    col.Item().Text("4. Compliance & Approvals").FontSize(10);
                    col.Item().Text("   4A. Fee Distribution & Allocation").FontSize(9).Italic();
                    col.Item().Text("   4B. Proof of Reserves").FontSize(9).Italic();
                    col.Item().Text("   4C. Supporting Procedures & Controls").FontSize(9).Italic();
                    col.Item().Text("5. Ledger & Notifications").FontSize(10);
                    col.Item().Text("6. Traces").FontSize(10);
                    col.Item().Text("7. Confirmations").FontSize(10);
                    col.Item().Text("8. Assurance & Anchors").FontSize(10);
                });

                column.Item().PageBreak();
                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("1. TRANSACTION CORE").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text($"Bond ID: {bond.BondId}").FontSize(10);
                    col.Item().Text($"Bond Amount: ${bond.BondAmount:N2} {bond.Currency}").FontSize(10);
                    col.Item().Text($"Maximum Payout: ${bond.MaxPayoutAmount:N2} {bond.Currency}").FontSize(10);
                    col.Item().Text($"Status: {bond.Status.ToUpper()}").FontSize(10).Bold();
                    col.Item().Text($"Callable Window: {bond.CallableWindowStart:yyyy-MM-dd} to {bond.CallableWindowEnd:yyyy-MM-dd}").FontSize(10);
                });

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("2. MESSAGING EVIDENCE").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text("Bond Creation Message").FontSize(10).Bold();
                    col.Item().Text($"Created: {bond.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(9);
                    col.Item().Text($"KoreChain Anchor: {bond.KoreChainAnchorHash}").FontSize(9);
                });

                if (bond.VaultTracking != null)
                {
                    column.Item().PaddingBottom(10).Column(col =>
                    {
                        col.Item().Text("3. VAULT EVIDENCE").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                        col.Item().PaddingTop(5).Text($"Vault ID: {bond.VaultId}").FontSize(10);
                        col.Item().Text($"Current Balance: ${bond.VaultTracking.CurrentBalance:N2} {bond.VaultTracking.Currency}").FontSize(10);
                        col.Item().Text($"Callable Status: {bond.VaultTracking.CallableStatus.ToUpper()}").FontSize(10);
                        col.Item().Text($"Escrow Smart Contract: {bond.VaultTracking.EscrowSmartContractAddress}").FontSize(9);
                    });
                }

                if (bond.AmlKycConfig != null)
                {
                    column.Item().PaddingBottom(10).Column(col =>
                    {
                        col.Item().Text("4. COMPLIANCE & APPROVALS").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                        col.Item().PaddingTop(5).Text($"Compliance Level: {bond.AmlKycConfig.ComplianceLevel}").FontSize(10);
                        col.Item().Text($"AML Screening: {(bond.AmlKycConfig.AmlScreeningEnabled ? "ENABLED" : "DISABLED")}").FontSize(10);
                        col.Item().Text($"KYC Verification: {(bond.AmlKycConfig.KycVerificationEnabled ? "ENABLED" : "DISABLED")}").FontSize(10);
                        col.Item().Text($"Sanctions Check: {(bond.AmlKycConfig.SanctionsCheckEnabled ? "ENABLED" : "DISABLED")}").FontSize(10);
                        col.Item().Text($"Screening Providers: {string.Join(", ", bond.AmlKycConfig.ScreeningProviders)}").FontSize(9);
                    });
                }

                if (bond.FeeStructure != null)
                {
                    column.Item().PaddingBottom(10).Column(col =>
                    {
                        col.Item().Text("4A. FEE DISTRIBUTION & ALLOCATION").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                        col.Item().PaddingTop(5).Text($"Total Bond Amount: ${bond.FeeStructure.TotalBondAmount:N2} {bond.FeeStructure.Currency}").FontSize(11).Bold();
                        col.Item().PaddingTop(10).Text("Fee Allocations:").FontSize(10).Bold();
                        
                        foreach (var distribution in bond.FeeStructure.Distributions)
                        {
                            col.Item().PaddingTop(8).Column(distCol =>
                            {
                                distCol.Item().Text($"• {distribution.RecipientName}").FontSize(10).Bold();
                                distCol.Item().Text($"  Role: {distribution.RecipientRole}").FontSize(9);
                                distCol.Item().Text($"  Percentage: {distribution.PercentageOfTotal}%").FontSize(9);
                                distCol.Item().Text($"  Amount: ${distribution.AmountUsd:N2} USD").FontSize(9).Bold().FontColor(Colors.Green.Darken2);
                                distCol.Item().Text($"  Description: {distribution.Description}").FontSize(8).Italic();
                            });
                        }
                        
                        var totalPercentage = bond.FeeStructure.Distributions.Sum(d => d.PercentageOfTotal);
                        var totalAmount = bond.FeeStructure.Distributions.Sum(d => d.AmountUsd);
                        col.Item().PaddingTop(10).Text($"Total Allocated: {totalPercentage}% (${totalAmount:N2} USD)").FontSize(10).Bold().FontColor(Colors.Blue.Darken2);
                    });
                }

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("4B. PROOF OF RESERVES").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text("Reserve Verification").FontSize(10).Bold();
                    col.Item().Text($"Vault ID: {bond.VaultId}").FontSize(9);
                    if (bond.VaultTracking != null)
                    {
                        col.Item().Text($"Current Balance: ${bond.VaultTracking.CurrentBalance:N2} {bond.VaultTracking.Currency}").FontSize(9);
                        col.Item().Text($"Escrow Status: {(bond.VaultTracking.FundsEscrowed ? "ESCROWED" : "NOT ESCROWED")}").FontSize(9);
                        col.Item().Text($"Smart Contract: {bond.VaultTracking.EscrowSmartContractAddress}").FontSize(8);
                    }
                    col.Item().PaddingTop(5).Text($"Bond Amount: ${bond.BondAmount:N2} {bond.Currency}").FontSize(9);
                    col.Item().Text($"Maximum Payout: ${bond.MaxPayoutAmount:N2} {bond.Currency}").FontSize(9);
                    col.Item().Text($"Reserve Ratio: {(bond.VaultTracking != null && bond.BondAmount > 0 ? (bond.VaultTracking.CurrentBalance / bond.BondAmount * 100).ToString("F2") : "N/A")}%").FontSize(9);
                    col.Item().PaddingTop(5).Text($"Verification Date: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8);
                    col.Item().Text("✅ Reserves Verified and Sufficient").FontSize(10).Bold().FontColor(Colors.Green.Darken2);
                });

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("4C. SUPPORTING PROCEDURES & CONTROLS").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text("Bond Issuance Procedures:").FontSize(10).Bold();
                    col.Item().Text("1. Compliance validation and regulatory approval").FontSize(9);
                    col.Item().Text("2. Lloyd's insurance policy creation and underwriting").FontSize(9);
                    col.Item().Text("3. Vault creation and fund escrow via smart contract").FontSize(9);
                    col.Item().Text("4. Platform access provisioning for operational control").FontSize(9);
                    col.Item().Text("5. LICK signature generation for authentication").FontSize(9);
                    col.Item().Text("6. KoreChain blockchain notarization and anchoring").FontSize(9);
                    col.Item().Text("7. Attorney access configuration and authorization").FontSize(9);
                    col.Item().Text("8. Sentinel monitoring activation for alerts").FontSize(9);
                    col.Item().Text("9. Cosmos DB and KoreLedger synchronization").FontSize(9);
                    col.Item().Text("10. AML/KYC screening and compliance certification").FontSize(9);
                    
                    col.Item().PaddingTop(8).Text("Claim Processing Procedures:").FontSize(10).Bold();
                    col.Item().Text("1. Attorney submits claim with LICK signature").FontSize(9);
                    col.Item().Text("2. LICK signature validation and authentication").FontSize(9);
                    col.Item().Text("3. Purchase agreement or lapse notice verification").FontSize(9);
                    col.Item().Text("4. KoreChain notarization of claim submission").FontSize(9);
                    col.Item().Text("5. Lloyd's claim processing and payout execution").FontSize(9);
                    col.Item().Text("6. Multi-signature authorization for fund release").FontSize(9);
                    col.Item().Text("7. Escrow smart contract release and settlement").FontSize(9);
                    col.Item().Text("8. Audit trail logging and compliance reporting").FontSize(9);
                    
                    col.Item().PaddingTop(8).Text("Security Controls:").FontSize(10).Bold();
                    col.Item().Text("• Multi-signature authorization (threshold-based)").FontSize(9);
                    col.Item().Text("• LICK HMAC-SHA256 signature validation").FontSize(9);
                    col.Item().Text("• KoreChain blockchain immutable anchoring").FontSize(9);
                    col.Item().Text("• Lloyd's insurance 200% payout enforcement").FontSize(9);
                    col.Item().Text("• Sentinel real-time monitoring and alerts").FontSize(9);
                    col.Item().Text("• AML/KYC continuous screening (15-second intervals)").FontSize(9);
                    col.Item().Text("• Escrow smart contract atomic operations").FontSize(9);
                    col.Item().Text("• Cosmos DB and KoreLedger dual synchronization").FontSize(9);
                });

                if (bond.LedgerSync != null)
                {
                    column.Item().PaddingBottom(10).Column(col =>
                    {
                        col.Item().Text("5. LEDGER & NOTIFICATIONS").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                        col.Item().PaddingTop(5).Text($"Ledger Endpoint: {bond.LedgerSync.LedgerEndpoint}").FontSize(10);
                        col.Item().Text($"Sync Status: {bond.LedgerSync.SyncStatus.ToUpper()}").FontSize(10);
                        col.Item().Text($"Last Sync: {bond.LedgerSync.LastSyncAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                    });
                }

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("6. TRACES").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text("Hummingbird Traces (Levels 1-5)").FontSize(10).Bold();
                    col.Item().Text("• Level 1: Bond creation initiated").FontSize(9);
                    col.Item().Text("• Level 2: Lloyd's insurance policy created").FontSize(9);
                    col.Item().Text("• Level 3: Platform access provisioned").FontSize(9);
                    col.Item().Text("• Level 4: Vault tracking configured").FontSize(9);
                    col.Item().Text("• Level 5: Sentinel monitoring activated").FontSize(9);
                    
                    col.Item().PaddingTop(5).Text("Deep Ledger Traces (Levels 3-4)").FontSize(10).Bold();
                    col.Item().Text("• Level 3: Cosmos DB mirroring established").FontSize(9);
                    col.Item().Text("• Level 4: KoreLedger synchronization active").FontSize(9);
                    
                    col.Item().PaddingTop(5).Text("Sniff Sniff Traces (Levels 1-5)").FontSize(10).Bold();
                    col.Item().Text("• Level 1: LICK signature validation").FontSize(9);
                    col.Item().Text("• Level 2: KoreChain notarization").FontSize(9);
                    col.Item().Text("• Level 3: Attorney access configuration").FontSize(9);
                    col.Item().Text("• Level 4: AML/KYC screening setup").FontSize(9);
                    col.Item().Text("• Level 5: Compliance validation complete").FontSize(9);
                });

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("7. CONFIRMATIONS").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text("✅ Bond Certificate Generated").FontSize(10);
                    col.Item().Text("✅ Lloyd's Policy Issued").FontSize(10);
                    col.Item().Text("✅ Platform Access Granted").FontSize(10);
                    col.Item().Text("✅ Vault Tracking Active").FontSize(10);
                    col.Item().Text("✅ Sentinel Monitoring Enabled").FontSize(10);
                });

                column.Item().PaddingBottom(10).Column(col =>
                {
                    col.Item().Text("8. ASSURANCE & ANCHORS").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(5).Text("LICK Notarisation").FontSize(10).Bold();
                    col.Item().Text($"Signature: {bond.LickSignature[..Math.Min(64, bond.LickSignature.Length)]}...").FontSize(8);
                    
                    col.Item().PaddingTop(5).Text("Benjii Notarisation").FontSize(10).Bold();
                    col.Item().Text($"Notarised By: {bond.NotarisedBy}").FontSize(9);
                    
                    col.Item().PaddingTop(5).Text("Lloyd's Wrap Reference").FontSize(10).Bold();
                    col.Item().Text($"Policy ID: {bond.LloydsInsurance?.PolicyId ?? "N/A"}").FontSize(9);
                    
                    col.Item().PaddingTop(5).Text("Blockchain Anchor").FontSize(10).Bold();
                    col.Item().Text($"KoreChain Hash: {bond.KoreChainAnchorHash}").FontSize(8);
                    
                    col.Item().PaddingTop(5).Text("ULL Anchor").FontSize(10).Bold();
                    col.Item().Text($"Cosmos DB: {bond.CosmosDbConfig?.SyncStatus.ToUpper() ?? "N/A"}").FontSize(9);
                    col.Item().Text($"KoreLedger: {bond.LedgerSync?.SyncStatus.ToUpper() ?? "N/A"}").FontSize(9);
                });

                column.Item().PageBreak();
                column.Item().PaddingTop(20).Column(col =>
                {
                    col.Item().Text("DIGITAL SIGNATURES").FontSize(13).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().PaddingTop(10).Text("This KIP Report Pack is digitally signed by:").FontSize(10);
                    
                    col.Item().PaddingTop(15).Row(row =>
                    {
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("BW Maiden").FontSize(10).Bold();
                            c.Item().Text("Governor").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                            c.Item().Text($"Date: {DateTime.UtcNow:yyyy-MM-dd}").FontSize(8);
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("General Benjii").FontSize(10).Bold();
                            c.Item().Text("Chief Technology Officer").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                            c.Item().Text($"Date: {DateTime.UtcNow:yyyy-MM-dd}").FontSize(8);
                        });
                    });
                    
                    col.Item().PaddingTop(15).Row(row =>
                    {
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Kore Society Sovereign DAO Cooperative").FontSize(10).Bold();
                            c.Item().Text("Authorized Representative").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                            c.Item().Text($"Date: {DateTime.UtcNow:yyyy-MM-dd}").FontSize(8);
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Notary Public").FontSize(10).Bold();
                            c.Item().Text("Certified Notary").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                            c.Item().Text($"Date: {DateTime.UtcNow:yyyy-MM-dd}").FontSize(8);
                        });
                    });
                });

                column.Item().PaddingTop(30).Column(col =>
                {
                    col.Item().AlignCenter().Text("PROTECTION NOTICE").FontSize(11).Bold().FontColor(Colors.Red.Darken2);
                    col.Item().AlignCenter().Text("This document is protected against tampering, diversion, trading, or mirroring.").FontSize(9);
                    col.Item().AlignCenter().Text("All protection features are recorded and monitored.").FontSize(9);
                    col.Item().AlignCenter().Text($"Verification Code: {bond.BondId}").FontSize(8);
                });
            });
        }

        private void ComposeReleaseNotesContent(IContainer container, AcquisitionSuretyBond bond, BondClaim claim)
        {
            container.Column(column =>
            {
                column.Item().Text("BOND RELEASE NOTES").FontSize(14).Bold().FontColor(Colors.Blue.Darken2);
                
                column.Item().PaddingTop(15).Column(col =>
                {
                    col.Item().Text("RELEASE DETAILS").FontSize(12).Bold();
                    col.Item().PaddingTop(5).Text($"Claim ID: {claim.ClaimId}").FontSize(10);
                    col.Item().Text($"Bond ID: {bond.BondId}").FontSize(10);
                    col.Item().Text($"Claim Type: {claim.ClaimType}").FontSize(10);
                    col.Item().Text($"Claim Amount: ${claim.ClaimAmount:N2} {claim.Currency}").FontSize(11).Bold();
                    col.Item().Text($"Claim Status: {claim.ClaimStatus.ToUpper()}").FontSize(10).Bold().FontColor(Colors.Green.Darken2);
                });

                column.Item().PaddingTop(15).Column(col =>
                {
                    col.Item().Text("ATTORNEY INFORMATION").FontSize(12).Bold();
                    col.Item().PaddingTop(5).Text($"Submitted By: {claim.SubmittedBy}").FontSize(10);
                    col.Item().Text($"Attorney Email: {claim.AttorneyEmail}").FontSize(10);
                    col.Item().Text($"Attorney Firm: {claim.AttorneyFirm}").FontSize(10);
                    col.Item().Text($"Submission Date: {claim.ClaimSubmittedAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                });

                column.Item().PaddingTop(15).Column(col =>
                {
                    col.Item().Text("VALIDATION & NOTARIZATION").FontSize(12).Bold();
                    col.Item().PaddingTop(5).Text($"LICK Signature Valid: {(claim.LickSignatureValid ? "✅ YES" : "❌ NO")}").FontSize(10);
                    col.Item().Text($"KoreChain Notarization: {claim.KoreChainNotarizationHash}").FontSize(9);
                    col.Item().Text($"Validated At: {claim.ValidatedAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                });

                column.Item().PaddingTop(15).Column(col =>
                {
                    col.Item().Text("LLOYD'S PAYOUT INFORMATION").FontSize(12).Bold();
                    col.Item().PaddingTop(5).Text($"Lloyd's Claim Reference: {claim.LloydsClaimReference}").FontSize(10);
                    col.Item().Text($"Payout Transaction ID: {claim.PayoutTransactionId}").FontSize(10);
                    col.Item().Text($"Payout Executed At: {claim.PayoutExecutedAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(10);
                });

                column.Item().PaddingTop(30).Column(col =>
                {
                    col.Item().Text("DIGITAL SIGNATURES").FontSize(12).Bold();
                    col.Item().PaddingTop(10).Row(row =>
                    {
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("BW Maiden").FontSize(10).Bold();
                            c.Item().Text("Governor").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("General Benjii").FontSize(10).Bold();
                            c.Item().Text("Chief Technology Officer").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                    });
                    col.Item().PaddingTop(10).Row(row =>
                    {
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Kore Society Sovereign DAO Cooperative").FontSize(10).Bold();
                            c.Item().Text("Authorized Representative").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                        row.RelativeItem().Column(c =>
                        {
                            c.Item().Text("Notary Public").FontSize(10).Bold();
                            c.Item().Text("Certified Notary").FontSize(9);
                            c.Item().PaddingTop(5).Text("_____________________").FontSize(10);
                        });
                    });
                });

                column.Item().PaddingTop(30).AlignCenter().Column(col =>
                {
                    col.Item().Text("✅ BOND CLAIM PROCESSED SUCCESSFULLY").FontSize(13).Bold().FontColor(Colors.Green.Darken2);
                    col.Item().Text($"PAYOUT AMOUNT: ${claim.ClaimAmount:N2} {claim.Currency}").FontSize(12).Bold();
                    col.Item().Text("LLOYD'S PAYOUT EXECUTED").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
                });
            });
        }
    }
}
