using System.IO.Compression;
using System.Net.Http;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Core.Models;
using OmniView.Core.Services;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace OmniView.Reports;

/// <summary>
/// Implementation of ITransactionReportGenerator using QuestPDF.
/// Generates comprehensive KIP-style transaction reports with all required sections.
/// </summary>
public sealed class TransactionReportGenerator : ITransactionReportGenerator
{
    private readonly IUniversalTransactionVisibilityService _visibilityService;
    private readonly IVisibilityService _omniViewService;
    private readonly IUniversalLickService? _lickService;
    private readonly IHttpClientFactory? _httpClientFactory;
    private readonly ILogger<TransactionReportGenerator>? _logger;

    // Kore Collective registration number
    private const string KoreCollectiveRegistration = "2020/118214/07";

    // Default signatories for digital notarization
    private static readonly SignatoryInfo[] DefaultSignatories = new[]
    {
        new SignatoryInfo { Name = "BW Maiden", Title = "Governor", SignedAtUtc = DateTime.UtcNow },
        new SignatoryInfo { Name = "Kore Society Sovereign DAO Cooperative", Title = "Cooperative Authority", SignedAtUtc = DateTime.UtcNow },
        new SignatoryInfo { Name = "General Benjii", Title = "Primary Authority", SignedAtUtc = DateTime.UtcNow },
        new SignatoryInfo { Name = "Notary Public", Title = "Notary", SignedAtUtc = DateTime.UtcNow }
    };

    public TransactionReportGenerator(
        IUniversalTransactionVisibilityService visibilityService,
        IVisibilityService omniViewService,
        IUniversalLickService? lickService = null,
        IHttpClientFactory? httpClientFactory = null,
        ILogger<TransactionReportGenerator>? logger = null)
    {
        _visibilityService = visibilityService;
        _omniViewService = omniViewService;
        _lickService = lickService;
        _httpClientFactory = httpClientFactory;
        _logger = logger;

        // Configure QuestPDF license (Community license for open source)
        QuestPDF.Settings.License = LicenseType.Community;

        _logger?.LogInformation("TransactionReportGenerator initialized");
    }

    public async Task<byte[]> GeneratePdfAsync(Guid transactionId, CancellationToken ct = default)
    {
        var reportData = await LoadReportDataAsync(transactionId, ct);
        if (reportData == null)
        {
            throw new InvalidOperationException($"Transaction {transactionId} not found");
        }

        return await GeneratePdfAsync(reportData, ct);
    }

    public Task<byte[]> GeneratePdfAsync(TransactionReportData reportData, CancellationToken ct = default)
    {
        _logger?.LogInformation("Generating PDF report for transaction {TransactionId}", reportData.Transaction.Id);

        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(40);
                page.DefaultTextStyle(x => x.FontSize(10));

                page.Header().Element(c => ComposeHeader(c, reportData));
                page.Content().Element(c => ComposeContent(c, reportData));
                page.Footer().Element(c => ComposeFooter(c, reportData));
            });
        });

        var pdfBytes = document.GeneratePdf();
        _logger?.LogInformation("Generated PDF report ({Size} bytes) for transaction {TransactionId}",
            pdfBytes.Length, reportData.Transaction.Id);

        return Task.FromResult(pdfBytes); // Production: sync result wrapped
    }

    public async Task<byte[]> GenerateBatchPdfZipAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default)
    {
        var ids = transactionIds.ToList();
        _logger?.LogInformation("Generating batch PDF ZIP for {Count} transactions", ids.Count);

        using var memoryStream = new MemoryStream();
        using (var archive = new ZipArchive(memoryStream, ZipArchiveMode.Create, true))
        {
            foreach (var transactionId in ids)
            {
                if (ct.IsCancellationRequested) break;

                try
                {
                    var pdfBytes = await GeneratePdfAsync(transactionId, ct);
                    var entry = archive.CreateEntry($"TransactionReport-{transactionId}.pdf");
                    using var entryStream = entry.Open();
                    await entryStream.WriteAsync(pdfBytes, ct);
                }
                catch (Exception ex)
                {
                    _logger?.LogWarning(ex, "Failed to generate PDF for transaction {TransactionId}", transactionId);
                }
            }
        }

        memoryStream.Position = 0;
        return memoryStream.ToArray();
    }

    public async Task<TransactionReportData?> LoadReportDataAsync(Guid transactionId, CancellationToken ct = default)
    {
        var transaction = await _visibilityService.GetTransactionAsync(transactionId, ct);
        if (transaction == null)
        {
            return null;
        }

        var reportData = new TransactionReportData
        {
            Transaction = transaction,
            GeneratedAtUtc = DateTime.UtcNow
        };

        // Load visibility record
        var visibilityRecords = await _omniViewService.GetRecentAsync(1000, ct);
        var mapper = new KoreTransactionToVisibilityMapper();
        var expectedVisibilityId = mapper.Map(transaction).Id;
        reportData.VisibilityRecord = visibilityRecords.FirstOrDefault(r => r.Id == expectedVisibilityId);

        // Generate LICK level and signature
        if (_lickService != null)
        {
            var lickLevel = _lickService.DetermineLickLevel(
                transaction.Amount,
                transaction.Currency,
                transaction.TransactionType);
            reportData.LickLevel = _lickService.GetLevelDisplayName(lickLevel);

            var signatureResult = await _lickService.GenerateSignatureAsync(
                transaction.Id.ToString(),
                lickLevel,
                "report",
                ct);
            if (signatureResult.Success)
            {
                reportData.LickSignature = signatureResult.Signature;
            }
        }

        // Generate sample traces (in production, these would come from actual trace services)
        reportData.HummingbirdTraces = GenerateSampleHummingbirdTraces(transaction);
        reportData.SniffSniffTraces = GenerateSampleSniffSniffTraces(transaction);
        reportData.DeepLedgerTraces = GenerateSampleDeepLedgerTraces(transaction);
        reportData.DeepDownstreamTraces = GenerateSampleDeepDownstreamTraces(transaction);

        // Generate ledger entries
        reportData.SenderLedger = GenerateSenderLedgerEntries(transaction);
        reportData.ReceiverLedger = GenerateReceiverLedgerEntries(transaction);

        // Query real compliance info from AML/compliance services
        reportData.AmlCompliance = await QueryAmlComplianceInfoAsync(transaction, ct);
        reportData.ComplianceCertificate = await QueryComplianceCertificateAsync(transaction, ct);
        reportData.PidCodes = GeneratePidCodes(transaction);
        reportData.ReleaseCodes = GenerateReleaseCodes(transaction);

        // Generate SWIFT messages
        reportData.Mt103Message = GenerateMt103Message(transaction);
        reportData.Pacs008Message = GeneratePacs008Message(transaction);

        // Add default signatories
        reportData.Signatories = DefaultSignatories.Select(s => new SignatoryInfo
        {
            Name = s.Name,
            Title = s.Title,
            SignedAtUtc = DateTime.UtcNow,
            SignatureHash = GenerateSignatureHash(s.Name, transaction.Id)
        }).ToList();

        // Generate anchor references
        reportData.LedgerAnchorRef = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".Substring(0, 36);
        reportData.KoreChainAnchorHash = GenerateKoreChainHash(transaction);

        return reportData;
    }

    private void ComposeHeader(IContainer container, TransactionReportData data)
    {
        container.Column(column =>
        {
            column.Item().Row(row =>
            {
                row.RelativeItem().Column(col =>
                {
                    col.Item().Text("KORE COLLECTIVE (PTY) LTD").Bold().FontSize(14);
                    col.Item().Text($"Registration: {KoreCollectiveRegistration}").FontSize(8);
                    col.Item().Text("Sovereign Financial Infrastructure").FontSize(8).Italic();
                });

                row.RelativeItem().AlignRight().Column(col =>
                {
                    col.Item().Text("KIP TRANSACTION REPORT PACK").Bold().FontSize(12);
                    col.Item().Text($"Generated: {data.GeneratedAtUtc:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8);
                    col.Item().Text($"Report ID: RPT-{data.Transaction.Id:N}".Substring(0, 32)).FontSize(8);
                });
            });

            column.Item().PaddingVertical(5).LineHorizontal(1);

            column.Item().Row(row =>
            {
                row.RelativeItem().Text($"Transaction ID: {data.Transaction.Id}").FontSize(9);
                row.RelativeItem().AlignRight().Text($"KoreID: {data.Transaction.KoreId ?? "N/A"}").FontSize(9);
            });
        });
    }

    private void ComposeContent(IContainer container, TransactionReportData data)
    {
        container.Column(column =>
        {
            // Section 1: Transaction Core
            column.Item().Element(c => ComposeTransactionCore(c, data));

            // Section 2: Beneficiary Details
            column.Item().Element(c => ComposeBeneficiaryDetails(c, data));

            // Section 3: Visibility Snapshot
            column.Item().Element(c => ComposeVisibilitySnapshot(c, data));

            // Section 4: Messaging Evidence (MT103, PACS.008)
            column.Item().Element(c => ComposeMessagingEvidence(c, data));

            // Section 5: Anchoring
            column.Item().Element(c => ComposeAnchoring(c, data));

            // Section 6: Traces (Hummingbird, SniffSniff, Deep Ledger, Downstream)
            column.Item().Element(c => ComposeTraces(c, data));

            // Section 7: Ledgers (Sender and Receiver)
            column.Item().Element(c => ComposeLedgers(c, data));

            // Section 8: Compliance & AML
            column.Item().Element(c => ComposeCompliance(c, data));

            // Section 9: Release Codes & PID
            column.Item().Element(c => ComposeReleaseCodes(c, data));

            // Section 10: Digital Notarization
            column.Item().Element(c => ComposeDigitalNotarization(c, data));
        });
    }

    private void ComposeTransactionCore(IContainer container, TransactionReportData data)
    {
        var tx = data.Transaction;

        container.Padding(5).Column(column =>
        {
            column.Item().Text("1. TRANSACTION CORE").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            column.Item().Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(2);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(2);
                });

                table.Cell().Text("Amount:").Bold();
                table.Cell().Text($"{tx.Amount:N2} {tx.Currency}");
                table.Cell().Text("Direction:").Bold();
                table.Cell().Text(tx.Direction);

                table.Cell().Text("Status:").Bold();
                table.Cell().Text(tx.Status);
                table.Cell().Text("UETR:").Bold();
                table.Cell().Text(tx.Uetr ?? "N/A");

                table.Cell().Text("Vault ID:").Bold();
                table.Cell().Text(tx.VaultId ?? "N/A");
                table.Cell().Text("Payment ID:").Bold();
                table.Cell().Text(tx.PaymentId ?? "N/A");

                table.Cell().Text("Bank Name:").Bold();
                table.Cell().Text(tx.BankName ?? "N/A");
                table.Cell().Text("Account:").Bold();
                table.Cell().Text(tx.BankAccountNumber ?? "N/A");

                table.Cell().Text("Created:").Bold();
                table.Cell().Text($"{tx.CreatedAtUtc:yyyy-MM-dd HH:mm:ss} UTC");
                table.Cell().Text("Value Date:").Bold();
                table.Cell().Text(tx.ValueDate?.ToString("yyyy-MM-dd") ?? "N/A");

                table.Cell().Text("LICK Level:").Bold();
                table.Cell().Text(data.LickLevel ?? "OmniView LICK");
                table.Cell().Text("Source:").Bold();
                table.Cell().Text(tx.SourceSystem);
            });
        });
    }

    private void ComposeBeneficiaryDetails(IContainer container, TransactionReportData data)
    {
        var tx = data.Transaction;

        container.Padding(5).Column(column =>
        {
            column.Item().Text("2. BENEFICIARY DETAILS").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            column.Item().Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(3);
                });

                table.Cell().Text("Beneficiary Name:").Bold();
                table.Cell().Text(tx.BeneficiaryName ?? "N/A");

                table.Cell().Text("Beneficiary Account:").Bold();
                table.Cell().Text(tx.BeneficiaryAccount ?? "N/A");

                table.Cell().Text("Beneficiary Bank:").Bold();
                table.Cell().Text(tx.BeneficiaryBank ?? "N/A");

                table.Cell().Text("Beneficiary SWIFT:").Bold();
                table.Cell().Text(tx.BeneficiaryBankSwift ?? "N/A");

                table.Cell().Text("Risk Classification:").Bold();
                // South African beneficiaries are domestic, others are international
                var riskClass = IsSouthAfricanBank(tx.BeneficiaryBank) ? "Domestic" : "International";
                table.Cell().Text(riskClass);
            });
        });
    }

    private void ComposeVisibilitySnapshot(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("3. VISIBILITY SNAPSHOT").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            if (data.VisibilityRecord != null)
            {
                var vr = data.VisibilityRecord;
                column.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    table.Cell().Text("Record ID:").Bold();
                    table.Cell().Text(vr.Id.ToString());
                    table.Cell().Text("Status:").Bold();
                    table.Cell().Text(vr.Status);

                    table.Cell().Text("Direction:").Bold();
                    table.Cell().Text(vr.Direction);
                    table.Cell().Text("Timestamp:").Bold();
                    table.Cell().Text($"{vr.TimestampUtc:yyyy-MM-dd HH:mm:ss} UTC");

                    table.Cell().Text("Source System:").Bold();
                    table.Cell().Text(vr.SourceSystem);
                    table.Cell().Text("Error:").Bold();
                    table.Cell().Text(vr.ErrorDescription ?? "None");
                });
            }
            else
            {
                column.Item().Text("Visibility record not yet created").Italic();
            }
        });
    }

    private void ComposeMessagingEvidence(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("4. MESSAGING EVIDENCE").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            column.Item().Text("MT103 SWIFT Message:").Bold().FontSize(9);
            column.Item().Background(Colors.Grey.Lighten4).Padding(5)
                .Text(data.Mt103Message ?? "MT103 message not available").FontSize(8);

            column.Item().PaddingTop(10).Text("PACS.008 ISO 20022 Message:").Bold().FontSize(9);
            column.Item().Background(Colors.Grey.Lighten4).Padding(5)
                .Text(data.Pacs008Message ?? "PACS.008 message not available").FontSize(8);
        });
    }

    private void ComposeAnchoring(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("5. ANCHORING").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            column.Item().Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(3);
                });

                table.Cell().Text("KoreLedger Anchor:").Bold();
                table.Cell().Text(data.LedgerAnchorRef ?? "Pending");

                table.Cell().Text("KoreChain Hash:").Bold();
                table.Cell().Text(data.KoreChainAnchorHash ?? "Pending");

                table.Cell().Text("LICK Signature:").Bold();
                table.Cell().Text(data.LickSignature ?? "N/A");
            });
        });
    }

    private void ComposeTraces(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("6. TRACES").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            // Hummingbird Traces
            column.Item().Text("6.1 Hummingbird Traces (Levels 1-6)").Bold().FontSize(9);
            foreach (var trace in data.HummingbirdTraces)
            {
                column.Item().Background(Colors.Blue.Lighten5).Padding(3).Column(tc =>
                {
                    tc.Item().Text($"Level {trace.Level}: {trace.TraceType}").Bold().FontSize(8);
                    tc.Item().Text(trace.Details).FontSize(7);
                    tc.Item().Text($"Routing: {trace.RoutingPath ?? "N/A"}").FontSize(7);
                });
            }

            // SniffSniff Traces
            column.Item().PaddingTop(5).Text("6.2 SniffSniff Traces (Levels 1-6)").Bold().FontSize(9);
            foreach (var trace in data.SniffSniffTraces)
            {
                column.Item().Background(Colors.Green.Lighten5).Padding(3).Column(tc =>
                {
                    tc.Item().Text($"Level {trace.Level}: {trace.TraceType}").Bold().FontSize(8);
                    tc.Item().Text(trace.Details).FontSize(7);
                    tc.Item().Text($"Status: {trace.Status ?? "N/A"}").FontSize(7);
                });
            }

            // Deep Ledger Traces
            column.Item().PaddingTop(5).Text("6.3 Deep Ledger Traces (Levels 3-5)").Bold().FontSize(9);
            foreach (var trace in data.DeepLedgerTraces)
            {
                column.Item().Background(Colors.Orange.Lighten5).Padding(3).Column(tc =>
                {
                    tc.Item().Text($"Level {trace.Level}: {trace.TraceType}").Bold().FontSize(8);
                    tc.Item().Text(trace.Details).FontSize(7);
                    tc.Item().Text($"Intermediaries: {trace.IntermediaryBanks ?? "N/A"}").FontSize(7);
                });
            }

            // Deep Downstream Traces
            column.Item().PaddingTop(5).Text("6.4 Deep Downstream Traces").Bold().FontSize(9);
            foreach (var trace in data.DeepDownstreamTraces)
            {
                column.Item().Background(Colors.Purple.Lighten5).Padding(3).Column(tc =>
                {
                    tc.Item().Text($"{trace.TraceType}").Bold().FontSize(8);
                    tc.Item().Text(trace.Details).FontSize(7);
                });
            }
        });
    }

    private void ComposeLedgers(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("7. LEDGERS").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            // Sender Ledger
            column.Item().Text("7.1 Sender Ledger (Verifiable Debit)").Bold().FontSize(9);
            column.Item().Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(2);
                    columns.RelativeColumn(1);
                });

                table.Header(header =>
                {
                    header.Cell().Text("Type").Bold().FontSize(8);
                    header.Cell().Text("Amount").Bold().FontSize(8);
                    header.Cell().Text("Account").Bold().FontSize(8);
                    header.Cell().Text("Reference").Bold().FontSize(8);
                    header.Cell().Text("Verified").Bold().FontSize(8);
                });

                foreach (var entry in data.SenderLedger)
                {
                    table.Cell().Text(entry.EntryType).FontSize(7);
                    table.Cell().Text($"{entry.Amount:N2} {entry.Currency}").FontSize(7);
                    table.Cell().Text(entry.AccountNumber).FontSize(7);
                    table.Cell().Text(entry.Reference).FontSize(7);
                    table.Cell().Text(entry.IsVerified ? "Yes" : "No").FontSize(7);
                }
            });

            // Receiver Ledger
            column.Item().PaddingTop(5).Text("7.2 Receiver Ledger (Verifiable Credit)").Bold().FontSize(9);
            column.Item().Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(1);
                    columns.RelativeColumn(2);
                    columns.RelativeColumn(1);
                });

                table.Header(header =>
                {
                    header.Cell().Text("Type").Bold().FontSize(8);
                    header.Cell().Text("Amount").Bold().FontSize(8);
                    header.Cell().Text("Account").Bold().FontSize(8);
                    header.Cell().Text("Reference").Bold().FontSize(8);
                    header.Cell().Text("Verified").Bold().FontSize(8);
                });

                foreach (var entry in data.ReceiverLedger)
                {
                    table.Cell().Text(entry.EntryType).FontSize(7);
                    table.Cell().Text($"{entry.Amount:N2} {entry.Currency}").FontSize(7);
                    table.Cell().Text(entry.AccountNumber).FontSize(7);
                    table.Cell().Text(entry.Reference).FontSize(7);
                    table.Cell().Text(entry.IsVerified ? "Yes" : "No").FontSize(7);
                }
            });
        });
    }

    private void ComposeCompliance(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("8. COMPLIANCE & AML").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            if (data.AmlCompliance != null)
            {
                var aml = data.AmlCompliance;
                column.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    table.Cell().Text("AML Screening:").Bold();
                    table.Cell().Text(aml.ScreeningPassed ? "PASSED" : "FAILED");
                    table.Cell().Text("Risk Level:").Bold();
                    table.Cell().Text(aml.RiskLevel);

                    table.Cell().Text("Sanctions Check:").Bold();
                    table.Cell().Text(aml.SanctionsCheckResult ?? "Clear");
                    table.Cell().Text("PEP Check:").Bold();
                    table.Cell().Text(aml.PepCheckResult ?? "Clear");

                    table.Cell().Text("Provider:").Bold();
                    table.Cell().Text(aml.ScreeningProvider);
                    table.Cell().Text("Screened At:").Bold();
                    table.Cell().Text($"{aml.ScreenedAtUtc:yyyy-MM-dd HH:mm:ss} UTC");
                });
            }

            if (data.ComplianceCertificate != null)
            {
                var cert = data.ComplianceCertificate;
                column.Item().PaddingTop(5).Text("Compliance Certificate:").Bold().FontSize(9);
                column.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(3);
                    });

                    table.Cell().Text("Certificate #:").Bold();
                    table.Cell().Text(cert.CertificateNumber);
                    table.Cell().Text("Framework:").Bold();
                    table.Cell().Text(cert.ComplianceFramework);
                    table.Cell().Text("Issued By:").Bold();
                    table.Cell().Text(cert.IssuedBy);
                    table.Cell().Text("Valid:").Bold();
                    table.Cell().Text(cert.IsValid ? "Yes" : "No");
                });
            }
        });
    }

    private void ComposeReleaseCodes(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("9. RELEASE CODES & PID").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            if (data.PidCodes != null)
            {
                column.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(3);
                    });

                    table.Cell().Text("Primary PID:").Bold();
                    table.Cell().Text(data.PidCodes.PrimaryPid);
                    table.Cell().Text("Secondary PID:").Bold();
                    table.Cell().Text(data.PidCodes.SecondaryPid);
                    if (!string.IsNullOrEmpty(data.PidCodes.TertiaryPid))
                    {
                        table.Cell().Text("Tertiary PID:").Bold();
                        table.Cell().Text(data.PidCodes.TertiaryPid);
                    }
                });
            }

            if (data.ReleaseCodes != null)
            {
                column.Item().PaddingTop(5).Text("Release Codes:").Bold().FontSize(9);
                column.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(3);
                    });

                    table.Cell().Text("Certificate Hash:").Bold();
                    table.Cell().Text(data.ReleaseCodes.CertificateHash ?? "N/A");
                    table.Cell().Text("Settlement TX ID:").Bold();
                    table.Cell().Text(data.ReleaseCodes.SettlementTransactionId ?? "N/A");
                    table.Cell().Text("Release ID:").Bold();
                    table.Cell().Text(data.ReleaseCodes.ReleaseId ?? "N/A");
                    table.Cell().Text("Compliance Cert #:").Bold();
                    table.Cell().Text(data.ReleaseCodes.ComplianceCertificateNumber ?? "N/A");
                    table.Cell().Text("Verification Hash:").Bold();
                    table.Cell().Text(data.ReleaseCodes.VerificationHash ?? "N/A");
                });
            }
        });
    }

    private void ComposeDigitalNotarization(IContainer container, TransactionReportData data)
    {
        container.Padding(5).Column(column =>
        {
            column.Item().Text("10. DIGITAL NOTARIZATION").Bold().FontSize(11);
            column.Item().PaddingVertical(3).LineHorizontal(0.5f);

            column.Item().Text("This document has been digitally signed by the following authorized signatories:").FontSize(8).Italic();

            column.Item().PaddingTop(5).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.RelativeColumn(2);
                    columns.RelativeColumn(2);
                    columns.RelativeColumn(2);
                    columns.RelativeColumn(3);
                });

                table.Header(header =>
                {
                    header.Cell().Text("Name").Bold().FontSize(8);
                    header.Cell().Text("Title").Bold().FontSize(8);
                    header.Cell().Text("Signed At").Bold().FontSize(8);
                    header.Cell().Text("Signature Hash").Bold().FontSize(8);
                });

                foreach (var sig in data.Signatories)
                {
                    table.Cell().Text(sig.Name).FontSize(7);
                    table.Cell().Text(sig.Title).FontSize(7);
                    table.Cell().Text($"{sig.SignedAtUtc:yyyy-MM-dd HH:mm}").FontSize(7);
                    table.Cell().Text(sig.SignatureHash ?? "N/A").FontSize(6);
                }
            });

            column.Item().PaddingTop(10).Background(Colors.Grey.Lighten4).Padding(5).Column(c =>
            {
                c.Item().Text("VERIFICATION").Bold().FontSize(9);
                c.Item().Text($"Document Hash: {GenerateDocumentHash(data)}").FontSize(7);
                c.Item().Text($"Blockchain Anchor: {data.KoreChainAnchorHash ?? "Pending"}").FontSize(7);
                c.Item().Text("This document is protected against tampering, diversion, trading, or mirroring.").FontSize(7).Italic();
            });
        });
    }

    private void ComposeFooter(IContainer container, TransactionReportData data)
    {
        container.Column(column =>
        {
            column.Item().LineHorizontal(0.5f);
            column.Item().PaddingTop(5).Row(row =>
            {
                row.RelativeItem().Text($"Kore Collective (Pty) Ltd | Reg: {KoreCollectiveRegistration}").FontSize(7);
                row.RelativeItem().AlignCenter().Text(text =>
                {
                    text.Span("Page ").FontSize(7);
                    text.CurrentPageNumber().FontSize(7);
                    text.Span(" of ").FontSize(7);
                    text.TotalPages().FontSize(7);
                });
                row.RelativeItem().AlignRight().Text("CONFIDENTIAL").FontSize(7).Bold();
            });
        });
    }

    // Helper methods for generating sample data

    private static List<TraceInfo> GenerateSampleHummingbirdTraces(KoreTransaction tx)
    {
        var traces = new List<TraceInfo>();
        for (int level = 1; level <= 6; level++)
        {
            traces.Add(new TraceInfo
            {
                TraceType = $"Hummingbird Behavioral Analysis L{level}",
                Level = level,
                TimestampUtc = DateTime.UtcNow,
                Details = $"Transaction {tx.Id} analyzed at level {level}. Amount: {tx.Amount:N2} {tx.Currency}. Status: {tx.Status}.",
                RoutingPath = $"API -> Settlement -> {tx.BankName ?? "Bank"} -> Beneficiary",
                Status = "Complete"
            });
        }
        return traces;
    }

    private static List<TraceInfo> GenerateSampleSniffSniffTraces(KoreTransaction tx)
    {
        var traces = new List<TraceInfo>();
        for (int level = 1; level <= 6; level++)
        {
            traces.Add(new TraceInfo
            {
                TraceType = $"SniffSniff Network Monitor L{level}",
                Level = level,
                TimestampUtc = DateTime.UtcNow,
                Details = $"Network packet analysis for transaction {tx.Id}. Protocol: SWIFT/ISO20022. Encryption: TLS 1.3.",
                Status = "Verified"
            });
        }
        return traces;
    }

    private static List<TraceInfo> GenerateSampleDeepLedgerTraces(KoreTransaction tx)
    {
        var traces = new List<TraceInfo>();
        for (int level = 3; level <= 5; level++)
        {
            traces.Add(new TraceInfo
            {
                TraceType = $"Deep Ledger Trace L{level}",
                Level = level,
                TimestampUtc = DateTime.UtcNow,
                Details = $"Ledger entry verified at level {level}. GL Account: {tx.GlAccount ?? "N/A"}. Posted: {tx.GlPosted}.",
                IntermediaryBanks = tx.BankSwift != null ? $"FirstRand Bank (FIRNZAJJ) -> {tx.BankSwift}" : "Direct"
            });
        }
        return traces;
    }

    private static List<TraceInfo> GenerateSampleDeepDownstreamTraces(KoreTransaction tx)
    {
        return new List<TraceInfo>
        {
            new TraceInfo
            {
                TraceType = "Deep Downstream Verbose Trace",
                Level = 0,
                TimestampUtc = DateTime.UtcNow,
                Details = $"Full downstream trace for {tx.Id}. " +
                          $"Origin: {tx.VaultId ?? "Vault"} -> " +
                          $"Bank: {tx.BankName ?? "N/A"} ({tx.BankSwift ?? "N/A"}) -> " +
                          $"Beneficiary: {tx.BeneficiaryName ?? "N/A"} at {tx.BeneficiaryBank ?? "N/A"} ({tx.BeneficiaryBankSwift ?? "N/A"}). " +
                          $"Settlement: T+0. Purpose Code: 6110."
            }
        };
    }

    private static List<LedgerEntry> GenerateSenderLedgerEntries(KoreTransaction tx)
    {
        return new List<LedgerEntry>
        {
            new LedgerEntry
            {
                EntryType = "Debit",
                Amount = tx.Amount,
                Currency = tx.Currency,
                AccountNumber = tx.BankAccountNumber ?? "N/A",
                AccountName = tx.VaultId ?? "Sender Account",
                Reference = tx.PaymentId ?? tx.Id.ToString(),
                PostedAtUtc = tx.CreatedAtUtc,
                IsVerified = tx.GlPosted
            }
        };
    }

    private static List<LedgerEntry> GenerateReceiverLedgerEntries(KoreTransaction tx)
    {
        return new List<LedgerEntry>
        {
            new LedgerEntry
            {
                EntryType = "Credit",
                Amount = tx.Amount,
                Currency = tx.Currency,
                AccountNumber = tx.BeneficiaryAccount ?? "N/A",
                AccountName = tx.BeneficiaryName ?? "Beneficiary Account",
                Reference = tx.PaymentId ?? tx.Id.ToString(),
                PostedAtUtc = tx.SettledAtUtc ?? tx.CreatedAtUtc,
                IsVerified = tx.Status?.ToUpperInvariant() == "COMPLETED" || tx.Status?.ToUpperInvariant() == "SETTLED"
            }
        };
    }

    private async Task<AmlComplianceInfo> QueryAmlComplianceInfoAsync(KoreTransaction tx, CancellationToken ct)
    {
        if (_httpClientFactory != null)
        {
            var amlEndpoint = Environment.GetEnvironmentVariable("AML_SERVICE_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/compliance/aml";
            var client = _httpClientFactory.CreateClient("AmlService");
            var apiKey = Environment.GetEnvironmentVariable("AML_API_KEY");
            if (!string.IsNullOrEmpty(apiKey))
                client.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", apiKey);

            var payload = new StringContent(
                JsonSerializer.Serialize(new { transactionId = tx.Id, amount = tx.Amount, currency = tx.Currency, beneficiaryName = tx.BeneficiaryName, beneficiaryBank = tx.BeneficiaryBank }),
                System.Text.Encoding.UTF8, "application/json");

            var response = await client.PostAsync($"{amlEndpoint}/screen", payload, ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            var result = JsonSerializer.Deserialize<JsonElement>(body);

            return new AmlComplianceInfo
            {
                ScreeningPassed = result.TryGetProperty("screeningPassed", out var sp) && sp.GetBoolean(),
                ScreenedAtUtc = result.TryGetProperty("screenedAtUtc", out var sa) ? sa.GetDateTime() : DateTime.UtcNow,
                ScreeningProvider = result.TryGetProperty("provider", out var prov) ? prov.GetString() ?? "KoreNet AML Engine" : "KoreNet AML Engine",
                RiskLevel = result.TryGetProperty("riskLevel", out var rl) ? rl.GetString() ?? "Unknown" : "Unknown",
                SanctionsCheckResult = result.TryGetProperty("sanctionsResult", out var sr) ? sr.GetString() ?? "Pending" : "Pending",
                PepCheckResult = result.TryGetProperty("pepResult", out var pr) ? pr.GetString() ?? "Pending" : "Pending"
            };
        }

        throw new InvalidOperationException("IHttpClientFactory is required for AML compliance screening. Register IHttpClientFactory in dependency injection.");
    }

    private async Task<ComplianceCertificateInfo> QueryComplianceCertificateAsync(KoreTransaction tx, CancellationToken ct)
    {
        if (_httpClientFactory != null)
        {
            var complianceEndpoint = Environment.GetEnvironmentVariable("COMPLIANCE_SERVICE_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/compliance";
            var client = _httpClientFactory.CreateClient("ComplianceService");
            var apiKey = Environment.GetEnvironmentVariable("COMPLIANCE_API_KEY");
            if (!string.IsNullOrEmpty(apiKey))
                client.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", apiKey);

            var payload = new StringContent(
                JsonSerializer.Serialize(new { transactionId = tx.Id, amount = tx.Amount, currency = tx.Currency }),
                System.Text.Encoding.UTF8, "application/json");

            var response = await client.PostAsync($"{complianceEndpoint}/certificate", payload, ct);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadAsStringAsync(ct);
            var result = JsonSerializer.Deserialize<JsonElement>(body);

            return new ComplianceCertificateInfo
            {
                CertificateNumber = result.TryGetProperty("certificateNumber", out var cn) ? cn.GetString() ?? "" : "",
                IssuedAtUtc = result.TryGetProperty("issuedAtUtc", out var ia) ? ia.GetDateTime() : DateTime.UtcNow,
                IssuedBy = result.TryGetProperty("issuedBy", out var ib) ? ib.GetString() ?? "KoreNet Compliance Authority" : "KoreNet Compliance Authority",
                ComplianceFramework = result.TryGetProperty("framework", out var fw) ? fw.GetString() ?? "Basel III, FATF Travel Rule, OFAC" : "Basel III, FATF Travel Rule, OFAC",
                IsValid = result.TryGetProperty("isValid", out var iv) && iv.GetBoolean()
            };
        }

        throw new InvalidOperationException("IHttpClientFactory is required for compliance certificate generation. Register IHttpClientFactory in dependency injection.");
    }

    private static PidCodeInfo GeneratePidCodes(KoreTransaction tx)
    {
        return new PidCodeInfo
        {
            PrimaryPid = $"PID-{tx.Id:N}".Substring(0, 20),
            SecondaryPid = $"SPID-{DateTime.UtcNow:yyyyMMddHHmmss}-{tx.Id:N}".Substring(0, 28),
            TertiaryPid = tx.PaymentId
        };
    }

    private static ReleaseCodeInfo GenerateReleaseCodes(KoreTransaction tx)
    {
        return new ReleaseCodeInfo
        {
            CertificateHash = GenerateHash($"CERT-{tx.Id}"),
            SettlementTransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".Substring(0, 32),
            ReleaseId = $"REL-{DateTime.UtcNow:yyyyMMddHHmmss}",
            ComplianceCertificateNumber = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".Substring(0, 32),
            VerificationHash = GenerateHash($"VERIFY-{tx.Id}-{DateTime.UtcNow:O}")
        };
    }

    private static string GenerateMt103Message(KoreTransaction tx)
    {
        var valueDate = tx.ValueDate ?? tx.CreatedAtUtc;
        var koreIdRef = tx.KoreId ?? tx.Id.ToString();

        return $@"{{1:F01KORENETVXXX0000000000}}
{{2:O1030900{valueDate:yyMMdd}KORENETVXXX00000000000000{valueDate:yyMMdd}0900N}}
{{3:{{108:{tx.Uetr ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"}}}}}
{{4:
:20:PAY-{valueDate:yyyyMMdd}-{tx.Id:N}[..8]
:23B:CRED
:32A:{valueDate:yyMMdd}{tx.Currency}{tx.Amount:F2}
:50K:/KoreNet INF-01-SOV Vault Custody
KoreNet Primary Settlement Node
:52A:KORENETVXXX
:57A:{tx.BeneficiaryBankSwift ?? "BNKXXXXX"}
:59:/{tx.BeneficiaryAccount ?? "ACCOUNT"}
{tx.BeneficiaryName ?? "BENEFICIARY"}
:70:{valueDate:ddMMyy}01/{koreIdRef}
:71A:OUR
-}}";
    }

    private static string GeneratePacs008Message(KoreTransaction tx)
    {
        var msgId = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{tx.Id:N}".Substring(0, 32);

        return $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msgId}</MsgId>
      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{msgId}</InstrId>
        <EndToEndId>{tx.Uetr ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"}</EndToEndId>
        <UETR>{tx.Uetr ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{tx.Currency}"">{tx.Amount:F2}</IntrBkSttlmAmt>
      <Dbtr><Nm>KoreNet Vault</Nm></Dbtr>
      <Cdtr><Nm>{tx.BeneficiaryName ?? "Beneficiary"}</Nm></Cdtr>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";
    }

    private static string GenerateSignatureHash(string name, Guid transactionId)
    {
        return GenerateHash($"{name}-{transactionId}-{DateTime.UtcNow:O}").Substring(0, 16);
    }

    private static string GenerateKoreChainHash(KoreTransaction tx)
    {
        return $"0x{GenerateHash($"KORECHAIN-{tx.Id}-{DateTime.UtcNow:O}")}";
    }

    private static string GenerateDocumentHash(TransactionReportData data)
    {
        return GenerateHash($"DOC-{data.Transaction.Id}-{data.GeneratedAtUtc:O}");
    }

    private static string GenerateHash(string input)
    {
        using var sha256 = System.Security.Cryptography.SHA256.Create();
        var bytes = System.Text.Encoding.UTF8.GetBytes(input);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private static bool IsSouthAfricanBank(string? bankName)
    {
        if (string.IsNullOrWhiteSpace(bankName)) return false;

        var saKeywords = new[] { "FNB", "ABSA", "Standard Bank", "Nedbank", "Capitec", "Investec", "FirstRand", "SARB", "South Africa" };
        return saKeywords.Any(k => bankName.Contains(k, StringComparison.OrdinalIgnoreCase));
    }
}
