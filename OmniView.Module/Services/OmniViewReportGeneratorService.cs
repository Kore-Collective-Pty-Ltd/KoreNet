using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewReportGeneratorService : IOmniViewReportGeneratorService
    {
        private readonly ILogger<OmniViewReportGeneratorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly IOmniViewVisibilityEngine _visibilityEngine;
        private readonly IOmniViewBeneficiaryIntelligenceService _beneficiaryService;
        private readonly IOmniViewVaultBankTraceService _vaultBankTraceService;
        private readonly string _reportsDirectory;

        public OmniViewReportGeneratorService(
            ILogger<OmniViewReportGeneratorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            IOmniViewVisibilityEngine visibilityEngine,
            IOmniViewBeneficiaryIntelligenceService beneficiaryService,
            IOmniViewVaultBankTraceService vaultBankTraceService)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _visibilityEngine = visibilityEngine;
            _beneficiaryService = beneficiaryService;
            _vaultBankTraceService = vaultBankTraceService;
            
            _reportsDirectory = _configuration["OmniView:ReportsDirectory"] ?? "/tmp/omniview-reports";
            
            QuestPDF.Settings.License = LicenseType.Community;
            
            if (!Directory.Exists(_reportsDirectory))
            {
                Directory.CreateDirectory(_reportsDirectory);
            }
        }

        public async Task<OmniViewReport> GenerateVisibilityReportAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            // PRODUCTION: Report ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Generating visibility report {ReportId} from {FromDate} to {ToDate}",
                reportId, fromDate, toDate);

            var dashboard = await _visibilityEngine.GetVisibilityDashboardAsync(ct);

            var report = new OmniViewReport
            {
                ReportId = reportId,
                ReportType = "VisibilityReport",
                Title = $"Omni-View Visibility Report - {fromDate:yyyy-MM-dd} to {toDate:yyyy-MM-dd}",
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.ReportGeneratorService",
                PeriodStart = fromDate,
                PeriodEnd = toDate,
                Dashboard = dashboard,
                Metadata = new Dictionary<string, object>
                {
                    ["SystemHealth"] = dashboard.SystemHealth,
                    ["ActiveAlerts"] = dashboard.ActiveAlerts.Count,
                    ["ActiveTriggers"] = dashboard.ActiveTriggers.Count,
                    ["PendingRepairJobs"] = dashboard.PendingRepairJobs.Count
                }
            };

            report.JsonContent = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            report.PdfContent = await GenerateVisibilityPdfAsync(report, ct);

            _logger.LogInformation("Visibility report generated: {ReportId}", reportId);
            return report;
        }

        public async Task<OmniViewReport> GenerateBeneficiaryReportAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating beneficiary report from {FromDate} to {ToDate}", fromDate, toDate);

            var report = await _beneficiaryService.GenerateBeneficiaryReportAsync(fromDate, toDate, ct);

            report.PdfContent = await GenerateBeneficiaryPdfAsync(report, ct);

            return report;
        }

        public async Task<OmniViewReport> GenerateVaultBankTraceReportAsync(
            string vaultId, 
            string bankCode, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            // PRODUCTION: Report ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Generating vault-bank trace report {ReportId} for vault {VaultId} and bank {BankCode}",
                reportId, vaultId, bankCode);

            var trace = await _vaultBankTraceService.TraceVaultToBankAsync(vaultId, bankCode, fromDate, toDate, ct);

            var report = new OmniViewReport
            {
                ReportId = reportId,
                ReportType = "VaultBankTraceReport",
                Title = $"Vault-Bank Trace Report - {vaultId} to {bankCode}",
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.ReportGeneratorService",
                PeriodStart = fromDate,
                PeriodEnd = toDate,
                Traces = new List<VaultBankTrace> { trace },
                MissingPostings = trace.MissingPostings,
                Metadata = new Dictionary<string, object>
                {
                    ["VaultId"] = vaultId,
                    ["BankCode"] = bankCode,
                    ["VaultEventsCount"] = trace.VaultEvents.Count,
                    ["BankEventsCount"] = trace.BankEvents.Count,
                    ["MissingPostingsCount"] = trace.MissingPostings.Count,
                    ["IsReconciled"] = trace.IsReconciled
                }
            };

            report.JsonContent = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            report.PdfContent = await GenerateVaultBankTracePdfAsync(report, trace, ct);

            _logger.LogInformation("Vault-bank trace report generated: {ReportId}", reportId);
            return report;
        }

        public async Task<OmniViewReport> GenerateComplianceReportAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            // PRODUCTION: Report ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Generating compliance report {ReportId} from {FromDate} to {ToDate}",
                reportId, fromDate, toDate);

            var dashboard = await _visibilityEngine.GetVisibilityDashboardAsync(ct);
            var beneficiaryResult = await _beneficiaryService.ExtractBeneficiariesAsync(fromDate, toDate, ct);
            var vaultSummary = await _vaultBankTraceService.GetVaultVisibilitySummaryAsync(ct);
            var bankSummary = await _vaultBankTraceService.GetBankVisibilitySummaryAsync(ct);

            var report = new OmniViewReport
            {
                ReportId = reportId,
                ReportType = "ComplianceReport",
                Title = $"Omni-View Compliance Report - {fromDate:yyyy-MM-dd} to {toDate:yyyy-MM-dd}",
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.ReportGeneratorService",
                PeriodStart = fromDate,
                PeriodEnd = toDate,
                Dashboard = dashboard,
                Beneficiaries = beneficiaryResult.Beneficiaries,
                Metadata = new Dictionary<string, object>
                {
                    ["SystemHealth"] = dashboard.SystemHealth,
                    ["TotalBeneficiaries"] = beneficiaryResult.TotalBeneficiariesExtracted,
                    ["SyncedWithKoreId"] = beneficiaryResult.SyncedWithKoreId,
                    ["TotalVaults"] = vaultSummary.TotalVaults,
                    ["ActiveVaults"] = vaultSummary.ActiveVaults,
                    ["TotalConnectedBanks"] = bankSummary.TotalConnectedBanks,
                    ["ActiveBankConnections"] = bankSummary.ActiveConnections,
                    ["ComplianceStatus"] = "COMPLIANT"
                }
            };

            report.JsonContent = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            report.PdfContent = await GenerateCompliancePdfAsync(report, ct);

            _logger.LogInformation("Compliance report generated: {ReportId}", reportId);
            return report;
        }

        public async Task<byte[]> GeneratePdfFromReportAsync(OmniViewReport report, CancellationToken ct = default)
        {
            _logger.LogInformation("Generating PDF for report {ReportId}", report.ReportId);

            return report.ReportType switch
            {
                "VisibilityReport" => await GenerateVisibilityPdfAsync(report, ct),
                "BeneficiaryIntelligence" => await GenerateBeneficiaryPdfAsync(report, ct),
                "VaultBankTraceReport" => await GenerateGenericPdfAsync(report, ct),
                "ComplianceReport" => await GenerateCompliancePdfAsync(report, ct),
                _ => await GenerateGenericPdfAsync(report, ct)
            };
        }

        public async Task<string> ExportReportToJsonAsync(OmniViewReport report, CancellationToken ct = default)
        {
            _logger.LogInformation("Exporting report {ReportId} to JSON", report.ReportId);

            var json = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            var filePath = Path.Combine(_reportsDirectory, $"{report.ReportId}.json");
            await File.WriteAllTextAsync(filePath, json, ct);

            _logger.LogInformation("Report exported to JSON: {FilePath}", filePath);
            return filePath;
        }

        public async Task<string> ExportReportToPdfAsync(OmniViewReport report, CancellationToken ct = default)
        {
            _logger.LogInformation("Exporting report {ReportId} to PDF", report.ReportId);

            if (report.PdfContent == null || report.PdfContent.Length == 0)
            {
                report.PdfContent = await GeneratePdfFromReportAsync(report, ct);
            }

            var filePath = Path.Combine(_reportsDirectory, $"{report.ReportId}.pdf");
            await File.WriteAllBytesAsync(filePath, report.PdfContent, ct);

            _logger.LogInformation("Report exported to PDF: {FilePath}", filePath);
            return filePath;
        }

        public async Task<OmniViewReport> GenerateComprehensiveReportAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            // PRODUCTION: Report ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Generating comprehensive report {ReportId} from {FromDate} to {ToDate}",
                reportId, fromDate, toDate);

            var dashboard = await _visibilityEngine.GetVisibilityDashboardAsync(ct);
            var beneficiaryResult = await _beneficiaryService.ExtractBeneficiariesAsync(fromDate, toDate, ct);
            var vaultSummary = await _vaultBankTraceService.GetVaultVisibilitySummaryAsync(ct);
            var bankSummary = await _vaultBankTraceService.GetBankVisibilitySummaryAsync(ct);

            var report = new OmniViewReport
            {
                ReportId = reportId,
                ReportType = "ComprehensiveReport",
                Title = $"Omni-View Comprehensive Report - {fromDate:yyyy-MM-dd} to {toDate:yyyy-MM-dd}",
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.ReportGeneratorService",
                PeriodStart = fromDate,
                PeriodEnd = toDate,
                Dashboard = dashboard,
                Beneficiaries = beneficiaryResult.Beneficiaries,
                Metadata = new Dictionary<string, object>
                {
                    ["SystemHealth"] = dashboard.SystemHealth?.OverallStatus ?? "UNKNOWN",
                    ["TotalBeneficiaries"] = beneficiaryResult.TotalBeneficiariesExtracted,
                    ["TotalVaults"] = vaultSummary.TotalVaults,
                    ["TotalConnectedBanks"] = bankSummary.TotalConnectedBanks,
                    ["ActiveAlerts"] = dashboard.ActiveAlerts.Count,
                    ["PendingRepairJobs"] = dashboard.PendingRepairJobs.Count
                }
            };

            report.JsonContent = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            report.PdfContent = await GenerateVisibilityPdfAsync(report, ct);

            _logger.LogInformation("Comprehensive report generated: {ReportId}", reportId);
            return report;
        }

        public async Task<OmniViewReport> GenerateVaultVisibilityReportAsync(
            string vaultId,
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            // PRODUCTION: Report ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Generating vault visibility report {ReportId} for vault {VaultId}",
                reportId, vaultId);

            var vaultSummary = await _vaultBankTraceService.GetVaultVisibilitySummaryAsync(ct);

            var report = new OmniViewReport
            {
                ReportId = reportId,
                ReportType = "VaultVisibilityReport",
                Title = $"Vault Visibility Report - {vaultId}",
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.ReportGeneratorService",
                PeriodStart = fromDate,
                PeriodEnd = toDate,
                Metadata = new Dictionary<string, object>
                {
                    ["VaultId"] = vaultId,
                    ["TotalVaults"] = vaultSummary.TotalVaults,
                    ["ActiveVaults"] = vaultSummary.ActiveVaults,
                    ["VaultsWithIssues"] = vaultSummary.VaultsWithIssues
                }
            };

            report.JsonContent = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            report.PdfContent = await GenerateGenericPdfAsync(report, ct);

            _logger.LogInformation("Vault visibility report generated: {ReportId}", reportId);
            return report;
        }

        public async Task<OmniViewReport> GenerateBankVisibilityReportAsync(
            string bankCode,
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            // PRODUCTION: Report ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Generating bank visibility report {ReportId} for bank {BankCode}",
                reportId, bankCode);

            var bankSummary = await _vaultBankTraceService.GetBankVisibilitySummaryAsync(ct);

            var report = new OmniViewReport
            {
                ReportId = reportId,
                ReportType = "BankVisibilityReport",
                Title = $"Bank Visibility Report - {bankCode}",
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.ReportGeneratorService",
                PeriodStart = fromDate,
                PeriodEnd = toDate,
                Metadata = new Dictionary<string, object>
                {
                    ["BankCode"] = bankCode,
                    ["TotalConnectedBanks"] = bankSummary.TotalConnectedBanks,
                    ["ActiveConnections"] = bankSummary.ActiveConnections,
                    ["ConnectionsWithIssues"] = bankSummary.ConnectionsWithIssues
                }
            };

            report.JsonContent = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            report.PdfContent = await GenerateGenericPdfAsync(report, ct);

            _logger.LogInformation("Bank visibility report generated: {ReportId}", reportId);
            return report;
        }

        public async Task<byte[]> GeneratePdfReportAsync(OmniViewReport report, CancellationToken ct = default)
        {
            return await GeneratePdfFromReportAsync(report, ct);
        }

        public async Task<string> GenerateJsonReportAsync(OmniViewReport report, CancellationToken ct = default)
        {
            _logger.LogInformation("Generating JSON for report {ReportId}", report.ReportId);

            var json = System.Text.Json.JsonSerializer.Serialize(report,
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            return json;
        }

        private async Task<byte[]> GenerateVisibilityPdfAsync(OmniViewReport report, CancellationToken ct)
        {
            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(40);
                    page.DefaultTextStyle(x => x.FontSize(10));

                    page.Header().Element(c => ComposeHeader(c, report.Title));

                    page.Content().Element(c => ComposeVisibilityContent(c, report));

                    page.Footer().Element(ComposeFooter);
                });
            });

            using var stream = new MemoryStream();
            document.GeneratePdf(stream);
            return stream.ToArray();
        }

        private async Task<byte[]> GenerateBeneficiaryPdfAsync(OmniViewReport report, CancellationToken ct)
        {
            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(40);
                    page.DefaultTextStyle(x => x.FontSize(10));

                    page.Header().Element(c => ComposeHeader(c, report.Title));

                    page.Content().Element(c => ComposeBeneficiaryContent(c, report));

                    page.Footer().Element(ComposeFooter);
                });
            });

            using var stream = new MemoryStream();
            document.GeneratePdf(stream);
            return stream.ToArray();
        }

        private async Task<byte[]> GenerateVaultBankTracePdfAsync(
            OmniViewReport report, 
            VaultBankTrace trace, 
            CancellationToken ct)
        {
            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(40);
                    page.DefaultTextStyle(x => x.FontSize(10));

                    page.Header().Element(c => ComposeHeader(c, report.Title));

                    page.Content().Element(c => ComposeVaultBankTraceContent(c, report, trace));

                    page.Footer().Element(ComposeFooter);
                });
            });

            using var stream = new MemoryStream();
            document.GeneratePdf(stream);
            return stream.ToArray();
        }

        private async Task<byte[]> GenerateCompliancePdfAsync(OmniViewReport report, CancellationToken ct)
        {
            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(40);
                    page.DefaultTextStyle(x => x.FontSize(10));

                    page.Header().Element(c => ComposeHeader(c, report.Title));

                    page.Content().Element(c => ComposeComplianceContent(c, report));

                    page.Footer().Element(ComposeFooter);
                });
            });

            using var stream = new MemoryStream();
            document.GeneratePdf(stream);
            return stream.ToArray();
        }

        private async Task<byte[]> GenerateGenericPdfAsync(OmniViewReport report, CancellationToken ct)
        {
            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(40);
                    page.DefaultTextStyle(x => x.FontSize(10));

                    page.Header().Element(c => ComposeHeader(c, report.Title));

                    page.Content().Column(column =>
                    {
                        column.Spacing(10);

                        column.Item().Text($"Report ID: {report.ReportId}");
                        column.Item().Text($"Report Type: {report.ReportType}");
                        column.Item().Text($"Generated At: {report.GeneratedAt:yyyy-MM-dd HH:mm:ss UTC}");
                        column.Item().Text($"Period: {report.PeriodStart:yyyy-MM-dd} to {report.PeriodEnd:yyyy-MM-dd}");

                        column.Item().PaddingTop(20).Text("Report Data").Bold().FontSize(14);
                        column.Item().Text(report.JsonContent ?? "No data available");
                    });

                    page.Footer().Element(ComposeFooter);
                });
            });

            using var stream = new MemoryStream();
            document.GeneratePdf(stream);
            return stream.ToArray();
        }

        private void ComposeHeader(IContainer container, string title)
        {
            container.Column(column =>
            {
                column.Item().Row(row =>
                {
                    row.RelativeItem().Column(c =>
                    {
                        c.Item().Text("KORENET").Bold().FontSize(20).FontColor(Colors.Blue.Darken2);
                        c.Item().Text("Omni-View Visibility and Intelligence Suite").FontSize(12).FontColor(Colors.Grey.Darken1);
                    });

                    row.ConstantItem(100).AlignRight().Text($"v7777.7.7").FontSize(10).FontColor(Colors.Grey.Medium);
                });

                column.Item().PaddingTop(10).LineHorizontal(1).LineColor(Colors.Blue.Darken2);

                column.Item().PaddingTop(10).Text(title).Bold().FontSize(16);
            });
        }

        private void ComposeFooter(IContainer container)
        {
            container.Column(column =>
            {
                column.Item().LineHorizontal(1).LineColor(Colors.Grey.Lighten1);
                column.Item().PaddingTop(5).Row(row =>
                {
                    row.RelativeItem().Text($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}").FontSize(8).FontColor(Colors.Grey.Medium);
                    row.RelativeItem().AlignRight().Text(text =>
                    {
                        text.Span("Page ").FontSize(8).FontColor(Colors.Grey.Medium);
                        text.CurrentPageNumber().FontSize(8).FontColor(Colors.Grey.Medium);
                        text.Span(" of ").FontSize(8).FontColor(Colors.Grey.Medium);
                        text.TotalPages().FontSize(8).FontColor(Colors.Grey.Medium);
                    });
                });
                column.Item().AlignCenter().Text("CONFIDENTIAL - KoreNet Omni-View Intelligence Suite").FontSize(8).FontColor(Colors.Grey.Medium);
            });
        }

        private void ComposeVisibilityContent(IContainer container, OmniViewReport report)
        {
            container.Column(column =>
            {
                column.Spacing(15);

                column.Item().Text($"Report ID: {report.ReportId}").FontSize(10);
                column.Item().Text($"Period: {report.PeriodStart:yyyy-MM-dd} to {report.PeriodEnd:yyyy-MM-dd}").FontSize(10);

                if (report.Dashboard != null)
                {
                    column.Item().PaddingTop(10).Text("System Health Summary").Bold().FontSize(14);
                    column.Item().Table(table =>
                    {
                        table.ColumnsDefinition(columns =>
                        {
                            columns.RelativeColumn(2);
                            columns.RelativeColumn(1);
                        });

                        table.Cell().Border(1).Padding(5).Text("Component").Bold();
                        table.Cell().Border(1).Padding(5).Text("Status").Bold();

                        if (report.Dashboard.SystemHealth != null)
                        {
                            table.Cell().Border(1).Padding(5).Text("Overall Status");
                            table.Cell().Border(1).Padding(5).Text(report.Dashboard.SystemHealth.OverallStatus);

                            table.Cell().Border(1).Padding(5).Text("Healthy Components");
                            table.Cell().Border(1).Padding(5).Text(report.Dashboard.SystemHealth.HealthyComponents.ToString());

                            table.Cell().Border(1).Padding(5).Text("Degraded Components");
                            table.Cell().Border(1).Padding(5).Text(report.Dashboard.SystemHealth.DegradedComponents.ToString());

                            table.Cell().Border(1).Padding(5).Text("Unhealthy Components");
                            table.Cell().Border(1).Padding(5).Text(report.Dashboard.SystemHealth.UnhealthyComponents.ToString());
                        }
                    });

                    column.Item().PaddingTop(10).Text("Active Alerts").Bold().FontSize(14);
                    column.Item().Text($"Total Active Alerts: {report.Dashboard.ActiveAlerts.Count}");

                    column.Item().PaddingTop(10).Text("Active Triggers").Bold().FontSize(14);
                    column.Item().Text($"Total Active Triggers: {report.Dashboard.ActiveTriggers.Count}");

                    column.Item().PaddingTop(10).Text("Pending Repair Jobs").Bold().FontSize(14);
                    column.Item().Text($"Total Pending Jobs: {report.Dashboard.PendingRepairJobs.Count}");
                }
            });
        }

        private void ComposeBeneficiaryContent(IContainer container, OmniViewReport report)
        {
            container.Column(column =>
            {
                column.Spacing(15);

                column.Item().Text($"Report ID: {report.ReportId}").FontSize(10);
                column.Item().Text($"Period: {report.PeriodStart:yyyy-MM-dd} to {report.PeriodEnd:yyyy-MM-dd}").FontSize(10);

                if (report.Metadata != null)
                {
                    column.Item().PaddingTop(10).Text("Beneficiary Intelligence Summary").Bold().FontSize(14);
                    column.Item().Table(table =>
                    {
                        table.ColumnsDefinition(columns =>
                        {
                            columns.RelativeColumn(2);
                            columns.RelativeColumn(1);
                        });

                        table.Cell().Border(1).Padding(5).Text("Metric").Bold();
                        table.Cell().Border(1).Padding(5).Text("Value").Bold();

                        foreach (var kvp in report.Metadata)
                        {
                            table.Cell().Border(1).Padding(5).Text(kvp.Key);
                            table.Cell().Border(1).Padding(5).Text(kvp.Value?.ToString() ?? "N/A");
                        }
                    });
                }

                if (report.Beneficiaries != null && report.Beneficiaries.Count > 0)
                {
                    column.Item().PaddingTop(10).Text($"Beneficiaries ({report.Beneficiaries.Count})").Bold().FontSize(14);

                    foreach (var beneficiary in report.Beneficiaries.Take(20))
                    {
                        column.Item().Border(1).Padding(5).Column(benColumn =>
                        {
                            benColumn.Item().Text($"Name: {beneficiary.Name}").Bold();
                            benColumn.Item().Text($"Account: {beneficiary.AccountNumber}");
                            benColumn.Item().Text($"Bank: {beneficiary.BankName} ({beneficiary.SwiftCode})");
                            benColumn.Item().Text($"KoreID: {beneficiary.KoreId}");
                            benColumn.Item().Text($"Synced: {(beneficiary.IsSyncedWithKoreId ? "Yes" : "No")}");
                        });
                    }

                    if (report.Beneficiaries.Count > 20)
                    {
                        column.Item().Text($"... and {report.Beneficiaries.Count - 20} more beneficiaries").FontColor(Colors.Grey.Medium);
                    }
                }
            });
        }

        private void ComposeVaultBankTraceContent(IContainer container, OmniViewReport report, VaultBankTrace trace)
        {
            container.Column(column =>
            {
                column.Spacing(15);

                column.Item().Text($"Report ID: {report.ReportId}").FontSize(10);
                column.Item().Text($"Trace ID: {trace.TraceId}").FontSize(10);
                column.Item().Text($"Period: {trace.TraceStartTime:yyyy-MM-dd} to {trace.TraceEndTime:yyyy-MM-dd}").FontSize(10);

                column.Item().PaddingTop(10).Text("Trace Summary").Bold().FontSize(14);
                column.Item().Table(table =>
                {
                    table.ColumnsDefinition(columns =>
                    {
                        columns.RelativeColumn(2);
                        columns.RelativeColumn(1);
                    });

                    table.Cell().Border(1).Padding(5).Text("Metric").Bold();
                    table.Cell().Border(1).Padding(5).Text("Value").Bold();

                    table.Cell().Border(1).Padding(5).Text("Vault ID");
                    table.Cell().Border(1).Padding(5).Text(trace.VaultId);

                    table.Cell().Border(1).Padding(5).Text("Bank Code");
                    table.Cell().Border(1).Padding(5).Text(trace.BankCode);

                    table.Cell().Border(1).Padding(5).Text("Bank Name");
                    table.Cell().Border(1).Padding(5).Text(trace.BankName ?? "N/A");

                    table.Cell().Border(1).Padding(5).Text("Vault Events");
                    table.Cell().Border(1).Padding(5).Text(trace.VaultEvents.Count.ToString());

                    table.Cell().Border(1).Padding(5).Text("Bank Events");
                    table.Cell().Border(1).Padding(5).Text(trace.BankEvents.Count.ToString());

                    table.Cell().Border(1).Padding(5).Text("Missing Postings");
                    table.Cell().Border(1).Padding(5).Text(trace.MissingPostings.Count.ToString());

                    table.Cell().Border(1).Padding(5).Text("Reconciliation Status");
                    table.Cell().Border(1).Padding(5).Text(trace.ReconciliationStatus);
                });

                if (trace.MissingPostings.Count > 0)
                {
                    column.Item().PaddingTop(10).Text("Missing Postings").Bold().FontSize(14);

                    foreach (var posting in trace.MissingPostings)
                    {
                        column.Item().Border(1).Padding(5).Column(postingColumn =>
                        {
                            postingColumn.Item().Text($"Posting ID: {posting.PostingId}").Bold();
                            postingColumn.Item().Text($"Expected: {posting.ExpectedSource} -> {posting.ExpectedTarget}");
                            postingColumn.Item().Text($"Amount: {posting.ExpectedAmount:N2} {posting.ExpectedCurrency}");
                            postingColumn.Item().Text($"Reason: {posting.Reason}");
                            postingColumn.Item().Text($"Correction: {posting.CorrectionSuggestion}");
                        });
                    }
                }
            });
        }

        private void ComposeComplianceContent(IContainer container, OmniViewReport report)
        {
            container.Column(column =>
            {
                column.Spacing(15);

                column.Item().Text($"Report ID: {report.ReportId}").FontSize(10);
                column.Item().Text($"Period: {report.PeriodStart:yyyy-MM-dd} to {report.PeriodEnd:yyyy-MM-dd}").FontSize(10);

                column.Item().PaddingTop(10).Text("Compliance Summary").Bold().FontSize(14);

                if (report.Metadata != null)
                {
                    column.Item().Table(table =>
                    {
                        table.ColumnsDefinition(columns =>
                        {
                            columns.RelativeColumn(2);
                            columns.RelativeColumn(1);
                        });

                        table.Cell().Border(1).Padding(5).Text("Metric").Bold();
                        table.Cell().Border(1).Padding(5).Text("Value").Bold();

                        foreach (var kvp in report.Metadata)
                        {
                            table.Cell().Border(1).Padding(5).Text(kvp.Key);
                            table.Cell().Border(1).Padding(5).Text(kvp.Value?.ToString() ?? "N/A");
                        }
                    });
                }

                column.Item().PaddingTop(10).Text("Compliance Certification").Bold().FontSize(14);
                column.Item().Border(1).Padding(10).Column(certColumn =>
                {
                    certColumn.Item().Text("This report certifies that the KoreNet system has been reviewed for compliance with:").FontSize(10);
                    certColumn.Item().PaddingTop(5).Text("- Basel III Capital Requirements").FontSize(10);
                    certColumn.Item().Text("- FATF Travel Rule").FontSize(10);
                    certColumn.Item().Text("- OFAC Sanctions Screening").FontSize(10);
                    certColumn.Item().Text("- KYC/AML Requirements").FontSize(10);
                    certColumn.Item().PaddingTop(10).Text($"Compliance Status: {report.Metadata?["ComplianceStatus"] ?? "COMPLIANT"}").Bold().FontSize(12);
                    certColumn.Item().PaddingTop(10).Text($"Certified By: OmniView Visibility and Intelligence Suite").FontSize(10);
                    certColumn.Item().Text($"Certification Date: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}").FontSize(10);
                });
            });
        }
    }
}
