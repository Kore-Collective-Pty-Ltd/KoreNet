using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewSentinelConsoleService : IOmniViewSentinelConsoleService
    {
        private readonly ILogger<OmniViewSentinelConsoleService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly IOmniViewVisibilityEngine _visibilityEngine;
        private readonly IOmniViewVaultBankTraceService _vaultBankTraceService;
        private readonly IOmniViewKRPTTriggerService _krptTriggerService;
        private readonly IOmniViewReportGeneratorService _reportGeneratorService;
        private readonly ConcurrentDictionary<string, object> _dashboardCache;
        private readonly string _sentinelEndpoint;

        public OmniViewSentinelConsoleService(
            ILogger<OmniViewSentinelConsoleService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            IOmniViewVisibilityEngine visibilityEngine,
            IOmniViewVaultBankTraceService vaultBankTraceService,
            IOmniViewKRPTTriggerService krptTriggerService,
            IOmniViewReportGeneratorService reportGeneratorService)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _visibilityEngine = visibilityEngine;
            _vaultBankTraceService = vaultBankTraceService;
            _krptTriggerService = krptTriggerService;
            _reportGeneratorService = reportGeneratorService;
            _dashboardCache = new ConcurrentDictionary<string, object>();
            
            _sentinelEndpoint = _configuration["OmniView:SentinelEndpoint"] ?? "https://sentinel.korenet.cloud";
        }

        public async Task<VisibilityDashboard> GetOmniViewDashboardAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching Omni-View dashboard");

            var dashboard = await _visibilityEngine.GetVisibilityDashboardAsync(ct);

            _dashboardCache.AddOrUpdate("omniview", dashboard, (key, existing) => dashboard);

            _logger.LogInformation("Omni-View dashboard retrieved successfully");
            return dashboard;
        }

        public async Task<VisibilityDashboard> GetOperatorDashboardAsync(CancellationToken ct = default)
        {
            return await GetOmniViewDashboardAsync(ct);
        }

        public async Task<VaultVisibilitySummary> GetVaultByVaultVisibilityAsync(CancellationToken ct = default)
        {
            return await GetVaultByVaultDashboardAsync(ct);
        }

        public async Task<BankVisibilitySummary> GetBankByBankVisibilityAsync(CancellationToken ct = default)
        {
            return await GetBankByBankDashboardAsync(ct);
        }

        public async Task<List<KRPTTrigger>> GetKRPTTriggerControlPanelAsync(CancellationToken ct = default)
        {
            return await GetKRPTControlPanelAsync(ct);
        }

        public async Task<OmniViewReport> GenerateCompliancePdfAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            return await GenerateComplianceReportFromConsoleAsync(fromDate, toDate, ct);
        }

        public async Task<List<OperatorAlert>> GetOperatorAlertsAsync(AlertSeverity? severity = null, CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching operator alerts with severity filter: {Severity}", severity);

            var alerts = await _krptTriggerService.GetActiveAlertsAsync(severity, ct);

            _logger.LogInformation("Retrieved {Count} operator alerts", alerts.Count);
            return alerts;
        }

        public async Task<BankVisibilitySummary> GetBankByBankDashboardAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching bank-by-bank dashboard");

            var summary = await _vaultBankTraceService.GetBankVisibilitySummaryAsync(ct);

            _dashboardCache.AddOrUpdate("bank-by-bank", summary, (key, existing) => summary);

            _logger.LogInformation("Bank-by-bank dashboard retrieved: {Count} banks", summary.TotalConnectedBanks);
            return summary;
        }

        public async Task<VaultVisibilitySummary> GetVaultByVaultDashboardAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching vault-by-vault dashboard");

            var summary = await _vaultBankTraceService.GetVaultVisibilitySummaryAsync(ct);

            _dashboardCache.AddOrUpdate("vault-by-vault", summary, (key, existing) => summary);

            _logger.LogInformation("Vault-by-vault dashboard retrieved: {Count} vaults", summary.TotalVaults);
            return summary;
        }

        public async Task<List<KRPTTrigger>> GetKRPTControlPanelAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching KRPT control panel");

            var triggers = await _krptTriggerService.GetAllTriggersAsync(ct);

            _dashboardCache.AddOrUpdate("krpt-control", triggers, (key, existing) => triggers);

            _logger.LogInformation("KRPT control panel retrieved: {Count} triggers", triggers.Count);
            return triggers;
        }

        public async Task<bool> ExecuteKRPTTriggerFromConsoleAsync(
            string triggerId, 
            Dictionary<string, object> parameters,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Executing KRPT trigger {TriggerId} from console with {ParamCount} parameters", 
                triggerId, parameters?.Count ?? 0);

            var result = await _krptTriggerService.ExecuteTriggerAsync(triggerId, ct);

            if (result)
            {
                await NotifySentinelOfTriggerExecutionAsync(triggerId, "SUCCESS", ct);
            }
            else
            {
                await NotifySentinelOfTriggerExecutionAsync(triggerId, "FAILED", ct);
            }

            return result;
        }

        public async Task<OmniViewReport> GenerateComplianceReportFromConsoleAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating compliance report from console for period {FromDate} to {ToDate}",
                fromDate, toDate);

            var report = await _reportGeneratorService.GenerateComplianceReportAsync(fromDate, toDate, ct);

            await _reportGeneratorService.ExportReportToPdfAsync(report, ct);
            await _reportGeneratorService.ExportReportToJsonAsync(report, ct);

            await NotifySentinelOfReportGenerationAsync(report.ReportId, "ComplianceReport", ct);

            _logger.LogInformation("Compliance report generated from console: {ReportId}", report.ReportId);
            return report;
        }

        public async Task<List<OperatorAlert>> GetActiveAlertsForConsoleAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching active alerts for console");

            var alerts = await _krptTriggerService.GetActiveAlertsAsync(null, ct);

            _dashboardCache.AddOrUpdate("active-alerts", alerts, (key, existing) => alerts);

            _logger.LogInformation("Retrieved {Count} active alerts for console", alerts.Count);
            return alerts;
        }

        public async Task<bool> AcknowledgeAlertFromConsoleAsync(
            string alertId, 
            string operatorId, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Acknowledging alert {AlertId} by operator {OperatorId}", alertId, operatorId);

            var result = await _krptTriggerService.AcknowledgeAlertAsync(alertId, operatorId, ct);

            if (result)
            {
                await NotifySentinelOfAlertActionAsync(alertId, "ACKNOWLEDGED", operatorId, ct);
            }

            return result;
        }

        public async Task<bool> ResolveAlertFromConsoleAsync(
            string alertId, 
            string operatorId, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Resolving alert {AlertId} by operator {OperatorId}", alertId, operatorId);

            var result = await _krptTriggerService.ResolveAlertAsync(alertId, operatorId, ct);

            if (result)
            {
                await NotifySentinelOfAlertActionAsync(alertId, "RESOLVED", operatorId, ct);
            }

            return result;
        }

        public async Task<ConsoleSummary> GetConsoleSummaryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating console summary");

            var dashboardTask = GetOmniViewDashboardAsync(ct);
            var bankSummaryTask = GetBankByBankDashboardAsync(ct);
            var vaultSummaryTask = GetVaultByVaultDashboardAsync(ct);
            var triggersTask = GetKRPTControlPanelAsync(ct);
            var alertsTask = GetActiveAlertsForConsoleAsync(ct);

            await Task.WhenAll(dashboardTask, bankSummaryTask, vaultSummaryTask, triggersTask, alertsTask);

            var dashboard = await dashboardTask;
            var bankSummary = await bankSummaryTask;
            var vaultSummary = await vaultSummaryTask;
            var triggers = await triggersTask;
            var alerts = await alertsTask;

            var summary = new ConsoleSummary
            {
                GeneratedAt = DateTime.UtcNow,
                SystemStatus = dashboard.SystemHealth?.OverallStatus ?? "UNKNOWN",
                TotalVaults = vaultSummary.TotalVaults,
                ActiveVaults = vaultSummary.ActiveVaults,
                VaultsWithIssues = vaultSummary.VaultsWithIssues,
                TotalConnectedBanks = bankSummary.TotalConnectedBanks,
                ActiveBankConnections = bankSummary.ActiveConnections,
                BankConnectionsWithIssues = bankSummary.ConnectionsWithIssues,
                TotalTriggers = triggers.Count,
                EnabledTriggers = triggers.Count(t => t.IsEnabled),
                TotalActiveAlerts = alerts.Count,
                CriticalAlerts = alerts.Count(a => a.Severity == AlertSeverity.Critical),
                WarningAlerts = alerts.Count(a => a.Severity == AlertSeverity.Warning),
                PendingRepairJobs = dashboard.PendingRepairJobs.Count,
                RecentTriggerExecutions = triggers
                    .Where(t => t.LastExecutedAt.HasValue)
                    .OrderByDescending(t => t.LastExecutedAt)
                    .Take(5)
                    .Select(t => new TriggerExecutionSummary
                    {
                        TriggerId = t.TriggerId,
                        TriggerName = t.Name,
                        LastExecutedAt = t.LastExecutedAt,
                        Status = t.ExecutionStatus
                    })
                    .ToList()
            };

            _dashboardCache.AddOrUpdate("console-summary", summary, (key, existing) => summary);

            _logger.LogInformation("Console summary generated: {Status}", summary.SystemStatus);
            return summary;
        }

        public async Task<bool> RefreshAllDashboardsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Refreshing all dashboards");

            try
            {
                _dashboardCache.Clear();

                await GetConsoleSummaryAsync(ct);

                _logger.LogInformation("All dashboards refreshed successfully");
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error refreshing dashboards");
                return false;
            }
        }

        private async Task NotifySentinelOfTriggerExecutionAsync(
            string triggerId, 
            string status, 
            CancellationToken ct)
        {
            try
            {
                var payload = new
                {
                    TriggerId = triggerId,
                    Status = status,
                    ExecutedAt = DateTime.UtcNow,
                    Source = "OmniView.SentinelConsole"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                await _httpClient.PostAsync(
                    $"{_sentinelEndpoint}/api/v1/console/trigger-execution", content, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error notifying Sentinel of trigger execution");
            }
        }

        private async Task NotifySentinelOfReportGenerationAsync(
            string reportId, 
            string reportType, 
            CancellationToken ct)
        {
            try
            {
                var payload = new
                {
                    ReportId = reportId,
                    ReportType = reportType,
                    GeneratedAt = DateTime.UtcNow,
                    Source = "OmniView.SentinelConsole"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                await _httpClient.PostAsync(
                    $"{_sentinelEndpoint}/api/v1/console/report-generation", content, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error notifying Sentinel of report generation");
            }
        }

        private async Task NotifySentinelOfAlertActionAsync(
            string alertId, 
            string action, 
            string operatorId, 
            CancellationToken ct)
        {
            try
            {
                var payload = new
                {
                    AlertId = alertId,
                    Action = action,
                    OperatorId = operatorId,
                    ActionAt = DateTime.UtcNow,
                    Source = "OmniView.SentinelConsole"
                };

                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                await _httpClient.PostAsync(
                    $"{_sentinelEndpoint}/api/v1/console/alert-action", content, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error notifying Sentinel of alert action");
            }
        }
    }
}
