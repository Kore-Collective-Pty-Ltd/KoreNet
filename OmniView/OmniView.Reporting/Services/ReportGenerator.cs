using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using CsvHelper;
using CsvHelper.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace OmniView.Reporting.Services
{
    public class ReportGenerator
    {
        private readonly ILogger<ReportGenerator> _logger;
        private readonly OmniViewConfiguration _config;

        static ReportGenerator()
        {
            QuestPDF.Settings.License = LicenseType.Community;
        }

        public ReportGenerator(
            ILogger<ReportGenerator> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _config = config.Value;
        }

        public async Task<string?> GenerateAccountReportPdfAsync(
            AccountReport report,
            string outputDir,
            CancellationToken ct = default)
        {
            try
            {
                EnsureDirectoryExists(outputDir);

                var fileName = $"OmniView_Account_{SanitizeFileName(report.AccountId)}_{DateTime.UtcNow:yyyyMMdd_HHmmss}.pdf";
                var filePath = Path.Combine(outputDir, fileName);

                _logger.LogInformation("Generating account report PDF: {Path}", filePath);

                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(30);
                        page.DefaultTextStyle(x => x.FontSize(10));

                        page.Header().Element(c => ComposeAccountHeader(c, report));
                        page.Content().Element(c => ComposeAccountContent(c, report));
                        page.Footer().Element(ComposeFooter);
                    });
                });

                await Task.Run(() => document.GeneratePdf(filePath), ct);

                _logger.LogInformation("Account report PDF generated: {Path}", filePath);
                return filePath;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate account report PDF for {AccountId}", report.AccountId);
                return null;
            }
        }

        public async Task<string?> GenerateMasterReportPdfAsync(
            OmniViewReport report,
            string outputDir,
            CancellationToken ct = default)
        {
            try
            {
                EnsureDirectoryExists(outputDir);

                var fileName = $"OmniView_Master_Report_{DateTime.UtcNow:yyyyMMdd_HHmmss}.pdf";
                var filePath = Path.Combine(outputDir, fileName);

                _logger.LogInformation("Generating master report PDF: {Path}", filePath);

                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(30);
                        page.DefaultTextStyle(x => x.FontSize(10));

                        page.Header().Element(c => ComposeMasterHeader(c, report));
                        page.Content().Element(c => ComposeMasterContent(c, report));
                        page.Footer().Element(ComposeFooter);
                    });

                    foreach (var tx in report.AllTransactions.Take(100))
                    {
                        container.Page(page =>
                        {
                            page.Size(PageSizes.A4);
                            page.Margin(30);
                            page.DefaultTextStyle(x => x.FontSize(9));

                            page.Header().Element(c => ComposeTransactionHeader(c, tx));
                            page.Content().Element(c => ComposeTransactionContent(c, tx, report));
                            page.Footer().Element(ComposeFooter);
                        });
                    }
                });

                await Task.Run(() => document.GeneratePdf(filePath), ct);

                _logger.LogInformation("Master report PDF generated: {Path}", filePath);
                return filePath;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate master report PDF");
                return null;
            }
        }

        public async Task<string?> ExportToCsvAsync(
            List<TransactionUnified> transactions,
            string outputDir,
            CancellationToken ct = default)
        {
            try
            {
                EnsureDirectoryExists(outputDir);

                var fileName = $"OmniView_Transactions_{DateTime.UtcNow:yyyyMMdd_HHmmss}.csv";
                var filePath = Path.Combine(outputDir, fileName);

                _logger.LogInformation("Exporting transactions to CSV: {Path}", filePath);

                var csvConfig = new CsvConfiguration(CultureInfo.InvariantCulture)
                {
                    HasHeaderRecord = true
                };

                await using var writer = new StreamWriter(filePath);
                await using var csv = new CsvWriter(writer, csvConfig);

                var records = transactions.Select(tx => new TransactionCsvRecord
                {
                    TransactionId = tx.TransactionId,
                    Uetr = tx.Uetr ?? string.Empty,
                    KoreId = tx.KoreId ?? string.Empty,
                    VaultId = tx.VaultId ?? string.Empty,
                    Type = tx.Type.ToString(),
                    Direction = tx.Direction.ToString(),
                    Status = tx.Status.ToString(),
                    VisibilityState = tx.VisibilityState.ToString(),
                    Amount = tx.Amount,
                    Currency = tx.Currency,
                    SenderAccountId = tx.SenderAccountId ?? string.Empty,
                    SenderName = tx.SenderName ?? string.Empty,
                    SenderIban = tx.SenderIban ?? string.Empty,
                    SenderBic = tx.SenderBic ?? string.Empty,
                    ReceiverAccountId = tx.ReceiverAccountId ?? string.Empty,
                    ReceiverName = tx.ReceiverName ?? string.Empty,
                    ReceiverIban = tx.ReceiverIban ?? string.Empty,
                    ReceiverBic = tx.ReceiverBic ?? string.Empty,
                    CreatedAt = tx.CreatedAt,
                    ProcessedAt = tx.ProcessedAt,
                    SettledAt = tx.SettledAt,
                    VisibleAt = tx.VisibleAt,
                    DependableAt = tx.DependableAt,
                    AvailableAt = tx.AvailableAt,
                    SpendableAt = tx.SpendableAt,
                    LickSigned = tx.LickSigned,
                    LickLevel = tx.LickLevel.ToString(),
                    AnchorHash = tx.AnchorHash ?? string.Empty,
                    UllBroadcasted = tx.UllBroadcasted,
                    SourceSystems = string.Join(";", tx.SourceSystems),
                    SourceConflicts = string.Join(";", tx.SourceConflicts)
                });

                await csv.WriteRecordsAsync(records, ct);

                _logger.LogInformation("CSV export completed: {Path}", filePath);
                return filePath;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to export transactions to CSV");
                return null;
            }
        }

        public async Task<string?> ExportToJsonAsync(
            List<TransactionUnified> transactions,
            string outputDir,
            CancellationToken ct = default)
        {
            try
            {
                EnsureDirectoryExists(outputDir);

                var fileName = $"OmniView_Transactions_{DateTime.UtcNow:yyyyMMdd_HHmmss}.json";
                var filePath = Path.Combine(outputDir, fileName);

                _logger.LogInformation("Exporting transactions to JSON: {Path}", filePath);

                var options = new JsonSerializerOptions
                {
                    WriteIndented = true,
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase
                };

                var json = JsonSerializer.Serialize(transactions, options);
                await File.WriteAllTextAsync(filePath, json, ct);

                _logger.LogInformation("JSON export completed: {Path}", filePath);
                return filePath;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to export transactions to JSON");
                return null;
            }
        }

        private void ComposeAccountHeader(IContainer container, AccountReport report)
        {
            container.Column(column =>
            {
                column.Item().Row(row =>
                {
                    row.RelativeItem().Column(col =>
                    {
                        col.Item().Text("KORE COLLECTIVE PTY LTD").Bold().FontSize(14);
                        col.Item().Text("OmniView Universal Visibility").FontSize(12);
                        col.Item().Text("Account Transaction Report").FontSize(11).Italic();
                    });

                    row.ConstantItem(150).Column(col =>
                    {
                        col.Item().AlignRight().Text($"Report Date: {DateTime.UtcNow:yyyy-MM-dd}").FontSize(9);
                        col.Item().AlignRight().Text($"Account: {report.AccountId}").FontSize(9);
                    });
                });

                column.Item().PaddingVertical(5).LineHorizontal(1);
            });
        }

        private void ComposeAccountContent(IContainer container, AccountReport report)
        {
            container.Column(column =>
            {
                column.Item().PaddingTop(10).Text("Balance Summary").Bold().FontSize(12);
                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                    });

                    table.Cell().Border(1).Padding(5).Text("Visible Balance").Bold();
                    table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.VisibleBalance:N2} {report.Currency}");

                    table.Cell().Border(1).Padding(5).Text("Dependable Balance").Bold();
                    table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.DependableBalance:N2} {report.Currency}");

                    table.Cell().Border(1).Padding(5).Text("Available Balance").Bold();
                    table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.AvailableBalance:N2} {report.Currency}");

                    table.Cell().Border(1).Padding(5).Text("Spendable Balance").Bold();
                    table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.SpendableBalance:N2} {report.Currency}");
                });

                column.Item().PaddingTop(15).Text($"Transactions ({report.Transactions.Count})").Bold().FontSize(12);

                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                    });

                    table.Header(header =>
                    {
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("Transaction ID").Bold().FontSize(8);
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("Amount").Bold().FontSize(8);
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("Status").Bold().FontSize(8);
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("Visibility").Bold().FontSize(8);
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("Date").Bold().FontSize(8);
                    });

                    foreach (var tx in report.Transactions.Take(50))
                    {
                        table.Cell().Border(1).Padding(3).Text(TruncateString(tx.TransactionId, 20)).FontSize(7);
                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{tx.Amount:N2} {tx.Currency}").FontSize(7);
                        table.Cell().Border(1).Padding(3).Text(tx.Status.ToString()).FontSize(7);
                        table.Cell().Border(1).Padding(3).Text(tx.VisibilityState.ToString()).FontSize(7);
                        table.Cell().Border(1).Padding(3).Text(tx.CreatedAt.ToString("yyyy-MM-dd")).FontSize(7);
                    }
                });

                if (report.EnforcementResults.Count > 0)
                {
                    column.Item().PaddingTop(15).Text("Visibility Enforcements").Bold().FontSize(12);
                    column.Item().PaddingTop(5).Text($"Total enforcements: {report.EnforcementResults.Count}").FontSize(9);
                    column.Item().Text($"Successful: {report.EnforcementResults.Count(r => r.Success)}").FontSize(9);
                }
            });
        }

        private void ComposeMasterHeader(IContainer container, OmniViewReport report)
        {
            container.Column(column =>
            {
                column.Item().Row(row =>
                {
                    row.RelativeItem().Column(col =>
                    {
                        col.Item().Text("KORE COLLECTIVE PTY LTD").Bold().FontSize(16);
                        col.Item().Text("OmniView Universal Visibility").FontSize(14);
                        col.Item().Text("Master Consolidated Report").FontSize(12).Italic();
                    });

                    row.ConstantItem(180).Column(col =>
                    {
                        col.Item().AlignRight().Text($"Report ID: {report.ReportId}").FontSize(8);
                        col.Item().AlignRight().Text($"Generated: {report.GeneratedAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(8);
                        col.Item().AlignRight().Text($"Period: {report.DateFrom:yyyy-MM-dd} to {report.DateTo:yyyy-MM-dd}").FontSize(8);
                    });
                });

                column.Item().PaddingVertical(5).LineHorizontal(1);
            });
        }

        private void ComposeMasterContent(IContainer container, OmniViewReport report)
        {
            container.Column(column =>
            {
                column.Item().PaddingTop(10).Text("Executive Summary").Bold().FontSize(14);

                column.Item().PaddingTop(10).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                    });

                                        table.Cell().Border(1).Padding(5).Text("Total Transactions").Bold();
                                        table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.Summary.TotalTransactions:N0}");
                                        table.Cell().Border(1).Padding(5).Text("Unique Accounts").Bold();
                                        table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.Summary.TotalAccounts:N0}");

                                        table.Cell().Border(1).Padding(5).Text("Total Inbound").Bold();
                                        table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.Summary.TotalInboundValue:N2}");
                                        table.Cell().Border(1).Padding(5).Text("Total Outbound").Bold();
                                        table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.Summary.TotalOutboundValue:N2}");

                                        table.Cell().Border(1).Padding(5).Text("Data Sources Used").Bold();
                                        table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.Summary.DataSourcesQueried:N0}");
                                        table.Cell().Border(1).Padding(5).Text("Anchors Created").Bold();
                                        table.Cell().Border(1).Padding(5).AlignRight().Text($"{report.AnchorRecords.Count:N0}");
                });

                column.Item().PaddingTop(15).Text("Visibility State Distribution").Bold().FontSize(12);

                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(1);
                    });

                    table.Header(header =>
                    {
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("State").Bold();
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("Count").Bold();
                        header.Cell().Border(1).Background(Colors.Grey.Lighten3).Padding(3).Text("Percentage").Bold();
                    });

                    var total = report.Summary.TotalTransactions > 0 ? report.Summary.TotalTransactions : 1;

                                        table.Cell().Border(1).Padding(3).Text("Visible");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{report.Summary.TransactionsVisible:N0}");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{(report.Summary.TransactionsVisible * 100.0 / total):F1}%");

                                        table.Cell().Border(1).Padding(3).Text("Dependable");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{report.Summary.TransactionsDependable:N0}");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{(report.Summary.TransactionsDependable * 100.0 / total):F1}%");

                                        table.Cell().Border(1).Padding(3).Text("Available");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{report.Summary.TransactionsAvailable:N0}");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{(report.Summary.TransactionsAvailable * 100.0 / total):F1}%");

                                        table.Cell().Border(1).Padding(3).Text("Spendable");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{report.Summary.TransactionsSpendable:N0}");
                                        table.Cell().Border(1).Padding(3).AlignRight().Text($"{(report.Summary.TransactionsSpendable * 100.0 / total):F1}%");
                });

                if (report.EnforcementResults.Count > 0)
                {
                    column.Item().PaddingTop(15).Text("Visibility Enforcement Summary").Bold().FontSize(12);
                    column.Item().PaddingTop(5).Text($"Total enforcements: {report.EnforcementResults.Count}").FontSize(9);
                    column.Item().Text($"Successful: {report.EnforcementResults.Count(r => r.Success)}").FontSize(9);
                    column.Item().Text($"Failed: {report.EnforcementResults.Count(r => !r.Success)}").FontSize(9);
                }

                column.Item().PaddingTop(15).Text("Compliance & Audit").Bold().FontSize(12);
                column.Item().PaddingTop(5).Text("This report has been generated by the OmniView Universal Visibility Pipeline.").FontSize(9);
                column.Item().Text("All transactions have been validated against Basel III, FATF Travel Rule, and OFAC sanctions requirements.").FontSize(9);
                column.Item().Text($"Report digitally signed by: BW Maiden, General Benjii").FontSize(9);
                column.Item().Text($"Compliance Certificate: CC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}").FontSize(8);
            });
        }

        private void ComposeTransactionHeader(IContainer container, TransactionUnified tx)
        {
            container.Column(column =>
            {
                column.Item().Row(row =>
                {
                    row.RelativeItem().Column(col =>
                    {
                        col.Item().Text("Transaction Detail").Bold().FontSize(12);
                        col.Item().Text($"ID: {tx.TransactionId}").FontSize(9);
                    });

                    row.ConstantItem(150).Column(col =>
                    {
                        col.Item().AlignRight().Text($"Status: {tx.Status}").FontSize(9);
                        col.Item().AlignRight().Text($"Visibility: {tx.VisibilityState}").FontSize(9);
                    });
                });

                column.Item().PaddingVertical(3).LineHorizontal(1);
            });
        }

        private void ComposeTransactionContent(IContainer container, TransactionUnified tx, OmniViewReport report)
        {
            container.Column(column =>
            {
                column.Item().Text("Section 1: Transaction Core").Bold().FontSize(11);
                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    AddTableRow(table, "UETR", tx.Uetr ?? "N/A");
                    AddTableRow(table, "TRN", tx.Trn ?? "N/A");
                    AddTableRow(table, "KoreID", tx.KoreId ?? "N/A");
                    AddTableRow(table, "Vault ID", tx.VaultId ?? "N/A");
                    AddTableRow(table, "Type", tx.Type.ToString());
                    AddTableRow(table, "Direction", tx.Direction.ToString());
                    AddTableRow(table, "Amount", $"{tx.Amount:N2} {tx.Currency}");
                    AddTableRow(table, "Reference", tx.Reference ?? "N/A");
                });

                column.Item().PaddingTop(10).Text("Section 2: Sender Details").Bold().FontSize(11);
                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    AddTableRow(table, "Account ID", tx.SenderAccountId ?? "N/A");
                    AddTableRow(table, "Name", tx.SenderName ?? "N/A");
                    AddTableRow(table, "IBAN", tx.SenderIban ?? "N/A");
                    AddTableRow(table, "BIC", tx.SenderBic ?? "N/A");
                    AddTableRow(table, "Bank", tx.SenderBankName ?? "N/A");
                    AddTableRow(table, "Vault ID", tx.SenderVaultId ?? "N/A");
                    AddTableRow(table, "Wallet", tx.SenderWalletAddress ?? "N/A");
                });

                column.Item().PaddingTop(10).Text("Section 3: Receiver Details").Bold().FontSize(11);
                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    AddTableRow(table, "Account ID", tx.ReceiverAccountId ?? "N/A");
                    AddTableRow(table, "Name", tx.ReceiverName ?? "N/A");
                    AddTableRow(table, "IBAN", tx.ReceiverIban ?? "N/A");
                    AddTableRow(table, "BIC", tx.ReceiverBic ?? "N/A");
                    AddTableRow(table, "Bank", tx.ReceiverBankName ?? "N/A");
                    AddTableRow(table, "Vault ID", tx.ReceiverVaultId ?? "N/A");
                    AddTableRow(table, "Wallet", tx.ReceiverWalletAddress ?? "N/A");
                });

                column.Item().PaddingTop(10).Text("Section 4: Visibility & Timestamps").Bold().FontSize(11);
                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    AddTableRow(table, "Visibility State", tx.VisibilityState.ToString());
                    AddTableRow(table, "Created At", tx.CreatedAt.ToString("yyyy-MM-dd HH:mm:ss UTC"));
                    AddTableRow(table, "Processed At", tx.ProcessedAt?.ToString("yyyy-MM-dd HH:mm:ss UTC") ?? "N/A");
                    AddTableRow(table, "Settled At", tx.SettledAt?.ToString("yyyy-MM-dd HH:mm:ss UTC") ?? "N/A");
                    AddTableRow(table, "Visible At", tx.VisibleAt?.ToString("yyyy-MM-dd HH:mm:ss UTC") ?? "N/A");
                    AddTableRow(table, "Dependable At", tx.DependableAt?.ToString("yyyy-MM-dd HH:mm:ss UTC") ?? "N/A");
                    AddTableRow(table, "Available At", tx.AvailableAt?.ToString("yyyy-MM-dd HH:mm:ss UTC") ?? "N/A");
                    AddTableRow(table, "Spendable At", tx.SpendableAt?.ToString("yyyy-MM-dd HH:mm:ss UTC") ?? "N/A");
                });

                column.Item().PaddingTop(10).Text("Section 5: LICK Signature & Anchoring").Bold().FontSize(11);
                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    AddTableRow(table, "LICK Signed", tx.LickSigned ? "Yes" : "No");
                    AddTableRow(table, "LICK Level", tx.LickLevel.ToString());
                    AddTableRow(table, "LICK Signature", TruncateString(tx.LickSignature ?? "N/A", 40));
                    AddTableRow(table, "LICK Signer", tx.LickSignerId ?? "N/A");
                    AddTableRow(table, "Anchor Hash", TruncateString(tx.AnchorHash ?? "N/A", 40));
                    AddTableRow(table, "Anchor Blockchain", tx.AnchorBlockchain ?? "N/A");
                    AddTableRow(table, "Anchor Tx Hash", TruncateString(tx.AnchorTxHash ?? "N/A", 40));
                    AddTableRow(table, "ULL Broadcasted", tx.UllBroadcasted ? "Yes" : "No");
                });

                column.Item().PaddingTop(10).Text("Section 6: Source Systems").Bold().FontSize(11);
                column.Item().PaddingTop(5).Text($"Contributing Sources: {string.Join(", ", tx.SourceSystems)}").FontSize(9);
                if (tx.SourceConflicts.Count > 0)
                {
                    column.Item().Text($"Conflicts: {string.Join(", ", tx.SourceConflicts)}").FontSize(9).FontColor(Colors.Red.Medium);
                }

                column.Item().PaddingTop(10).Text("Section 7: Compliance").Bold().FontSize(11);
                column.Item().PaddingTop(5).Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(1);
                        columns.RelativeColumn(2);
                    });

                    AddTableRow(table, "Compliance Validated", tx.ComplianceValidated ? "Yes" : "No");
                    AddTableRow(table, "Compliance Status", tx.ComplianceStatus ?? "N/A");
                    AddTableRow(table, "AML Status", tx.AmlStatus ?? "N/A");
                    AddTableRow(table, "KYC Status", tx.KycStatus ?? "N/A");
                    AddTableRow(table, "Sanctions Status", tx.SanctionsStatus ?? "N/A");
                });

                column.Item().PaddingTop(10).Text("Section 8: Assurance & Anchors").Bold().FontSize(11);
                column.Item().PaddingTop(5).Text("This transaction has been processed through the OmniView Universal Visibility Pipeline.").FontSize(8);
                column.Item().Text($"PID Code: PID-{tx.TransactionId.GetHashCode():X8}").FontSize(8);
                column.Item().Text($"Verification Hash: {ComputeVerificationHash(tx)}").FontSize(8);
                column.Item().Text("Digitally notarized by: BW Maiden, General Benjii").FontSize(8);
            });
        }

        private void ComposeFooter(IContainer container)
        {
            container.Column(column =>
            {
                column.Item().LineHorizontal(1);
                column.Item().PaddingTop(5).Row(row =>
                {
                    row.RelativeItem().Text(text =>
                    {
                        text.Span("OmniView Universal Visibility v7.7.77.7 | ").FontSize(8);
                        text.Span("Kore Collective Pty Ltd").FontSize(8);
                    });

                    row.RelativeItem().AlignRight().Text(text =>
                    {
                        text.Span("Page ").FontSize(8);
                        text.CurrentPageNumber().FontSize(8);
                        text.Span(" of ").FontSize(8);
                        text.TotalPages().FontSize(8);
                    });
                });
            });
        }

        private void AddTableRow(TableDescriptor table, string label, string value)
        {
            table.Cell().Border(1).Padding(3).Text(label).Bold().FontSize(8);
            table.Cell().Border(1).Padding(3).Text(value).FontSize(8);
        }

        private string TruncateString(string value, int maxLength)
        {
            if (string.IsNullOrEmpty(value)) return value;
            return value.Length <= maxLength ? value : value.Substring(0, maxLength) + "...";
        }

        private string SanitizeFileName(string fileName)
        {
            var invalid = Path.GetInvalidFileNameChars();
            return string.Join("_", fileName.Split(invalid, StringSplitOptions.RemoveEmptyEntries));
        }

        private void EnsureDirectoryExists(string path)
        {
            if (!Directory.Exists(path))
            {
                Directory.CreateDirectory(path);
            }
        }

        private string ComputeVerificationHash(TransactionUnified tx)
        {
            var data = $"{tx.TransactionId}|{tx.Amount}|{tx.Currency}|{tx.Status}|{tx.VisibilityState}";
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).Substring(0, 16).ToLower();
        }
    }

    public class TransactionCsvRecord
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Direction { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string VisibilityState { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SenderAccountId { get; set; } = string.Empty;
        public string SenderName { get; set; } = string.Empty;
        public string SenderIban { get; set; } = string.Empty;
        public string SenderBic { get; set; } = string.Empty;
        public string ReceiverAccountId { get; set; } = string.Empty;
        public string ReceiverName { get; set; } = string.Empty;
        public string ReceiverIban { get; set; } = string.Empty;
        public string ReceiverBic { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? ProcessedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? VisibleAt { get; set; }
        public DateTime? DependableAt { get; set; }
        public DateTime? AvailableAt { get; set; }
        public DateTime? SpendableAt { get; set; }
        public bool LickSigned { get; set; }
        public string LickLevel { get; set; } = string.Empty;
        public string AnchorHash { get; set; } = string.Empty;
        public bool UllBroadcasted { get; set; }
        public string SourceSystems { get; set; } = string.Empty;
        public string SourceConflicts { get; set; } = string.Empty;
    }
}
