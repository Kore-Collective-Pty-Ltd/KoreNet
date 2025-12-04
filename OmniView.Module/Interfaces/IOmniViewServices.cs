using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using OmniView.Module.Models;

namespace OmniView.Module.Interfaces
{
    public interface IOmniViewVisibilityEngine
    {
        Task<VisibilityDashboard> GetVisibilityDashboardAsync(CancellationToken ct = default);
        Task<VisibilityReconstructionResult> ReconstructVisibilityAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<LedgerEvent>> ConsolidateLedgerEventsAsync(string vaultId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<MissingPosting>> FlagMissingPostingsAsync(string vaultId, CancellationToken ct = default);
        Task<List<string>> GetCorrectionSuggestionsAsync(string vaultId, CancellationToken ct = default);
        Task<ChainAnchorResult> AnchorConfirmedStateAsync(string entityId, string entityType, CancellationToken ct = default);
        Task<SystemHealthSummary> GetSystemHealthAsync(CancellationToken ct = default);
    }

    public interface IOmniViewLedgerEventService
    {
        Task<List<LedgerEvent>> GetLedgerEventsAsync(string vaultId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<LedgerEvent>> GetLedgerEventsByKoreIdAsync(string koreId, CancellationToken ct = default);
        Task<List<LedgerEvent>> GetLedgerEventsByUETRAsync(string uetr, CancellationToken ct = default);
        Task<LedgerEvent> TrackLedgerEventAsync(LedgerEvent ledgerEvent, CancellationToken ct = default);
        Task<bool> ReconcileLedgerEventAsync(string eventId, CancellationToken ct = default);
        Task<List<LedgerEvent>> GetUnreconciledEventsAsync(CancellationToken ct = default);
        Task<LedgerVisibilitySummary> GetLedgerVisibilitySummaryAsync(CancellationToken ct = default);
    }

    public interface IOmniViewBeneficiaryIntelligenceService
    {
        Task<BeneficiaryIntelligenceResult> ExtractBeneficiariesAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<Beneficiary>> GetAllBeneficiariesAsync(CancellationToken ct = default);
        Task<Beneficiary> GetBeneficiaryByIdAsync(string beneficiaryId, CancellationToken ct = default);
        Task<List<Beneficiary>> DeduplicateBeneficiariesAsync(CancellationToken ct = default);
        Task<int> SyncBeneficiariesWithKoreIdAsync(CancellationToken ct = default);
        Task<OmniViewReport> GenerateBeneficiaryReportAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<Beneficiary> CreateOrUpdateBeneficiaryAsync(Beneficiary beneficiary, CancellationToken ct = default);
    }

    public interface IOmniViewVaultBankTraceService
    {
        Task<VaultBankTrace> TraceVaultToBankAsync(string vaultId, string bankCode, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<VaultBankTrace>> GetAllTracesAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<MissingPosting>> IdentifyMissingPostingsAsync(string vaultId, string bankCode, CancellationToken ct = default);
        Task<RepairJob> CreateRepairJobAsync(MissingPosting missingPosting, CancellationToken ct = default);
        Task<BankOfficerLetter> GenerateBankOfficerLetterAsync(string bankCode, List<MissingPosting> missingPostings, CancellationToken ct = default);
        Task<VaultVisibilitySummary> GetVaultVisibilitySummaryAsync(CancellationToken ct = default);
        Task<BankVisibilitySummary> GetBankVisibilitySummaryAsync(CancellationToken ct = default);
    }

    public interface IOmniViewKRPTTriggerService
    {
        Task<List<KRPTTrigger>> GetAllTriggersAsync(CancellationToken ct = default);
        Task<KRPTTrigger> GetTriggerByIdAsync(string triggerId, CancellationToken ct = default);
        Task<KRPTTrigger> CreateTriggerAsync(KRPTTrigger trigger, CancellationToken ct = default);
        Task<KRPTTrigger> UpdateTriggerAsync(KRPTTrigger trigger, CancellationToken ct = default);
        Task<bool> DeleteTriggerAsync(string triggerId, CancellationToken ct = default);
        Task<bool> ExecuteTriggerAsync(string triggerId, CancellationToken ct = default);
        Task<bool> EnableTriggerAsync(string triggerId, CancellationToken ct = default);
        Task<bool> DisableTriggerAsync(string triggerId, CancellationToken ct = default);
        Task<OperatorAlert> CreateOperatorAlertAsync(OperatorAlert alert, CancellationToken ct = default);
        Task<List<OperatorAlert>> GetActiveAlertsAsync(AlertSeverity? severity = null, CancellationToken ct = default);
        Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy, CancellationToken ct = default);
        Task<bool> ResolveAlertAsync(string alertId, string resolvedBy, CancellationToken ct = default);
    }

    public interface IOmniViewKoreChainAnchorService
    {
        Task<ChainAnchorResult> AnchorDataAsync(string data, string dataType, CancellationToken ct = default);
        Task<ChainAnchorResult> AnchorLedgerEventAsync(LedgerEvent ledgerEvent, CancellationToken ct = default);
        Task<ChainAnchorResult> AnchorVaultStateAsync(string vaultId, CancellationToken ct = default);
        Task<ChainAnchorResult> AnchorBeneficiaryAsync(Beneficiary beneficiary, CancellationToken ct = default);
        Task<ChainAnchorResult> VerifyAnchorAsync(string anchorId, CancellationToken ct = default);
        Task<List<ChainAnchorResult>> GetAnchorsByEntityAsync(string entityId, string entityType, CancellationToken ct = default);
        Task<bool> IsDataAnchoredAsync(string dataHash, CancellationToken ct = default);
    }

    public interface IOmniViewWebhookMonitorService
    {
        Task<List<WebhookEvent>> GetWebhookEventsAsync(string source, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<WebhookEvent> TrackWebhookEventAsync(WebhookEvent webhookEvent, CancellationToken ct = default);
        Task<bool> ProcessWebhookEventAsync(string eventId, CancellationToken ct = default);
        Task<List<WebhookEvent>> GetUnprocessedWebhooksAsync(CancellationToken ct = default);
        Task<WebhookVisibilitySummary> GetWebhookVisibilitySummaryAsync(CancellationToken ct = default);
        Task<bool> RetryFailedWebhookAsync(string eventId, CancellationToken ct = default);
        Task StartWebhookMonitoringAsync(CancellationToken ct = default);
        Task StopWebhookMonitoringAsync(CancellationToken ct = default);
    }

    public interface IOmniViewBankConnectorService
    {
        Task<List<BankConnectionDetail>> GetAllBankConnectionsAsync(CancellationToken ct = default);
        Task<BankConnectionDetail> GetBankConnectionAsync(string bankCode, CancellationToken ct = default);
        Task<bool> TestBankConnectionAsync(string bankCode, CancellationToken ct = default);
        Task<List<BankEvent>> GetBankEventsAsync(string bankCode, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<BankVisibilitySummary> GetBankVisibilitySummaryAsync(CancellationToken ct = default);
        Task<bool> RefreshBankConnectionAsync(string bankCode, CancellationToken ct = default);
    }

    public interface IOmniViewRepairJobService
    {
        Task<RepairJob> CreateRepairJobAsync(RepairJob repairJob, CancellationToken ct = default);
        Task<RepairJob> GetRepairJobAsync(string jobId, CancellationToken ct = default);
        Task<List<RepairJob>> GetAllRepairJobsAsync(RepairJobStatus? status = null, CancellationToken ct = default);
        Task<RepairJob> ExecuteRepairJobAsync(string jobId, CancellationToken ct = default);
        Task<bool> CancelRepairJobAsync(string jobId, CancellationToken ct = default);
        Task<RepairJob> RetryRepairJobAsync(string jobId, CancellationToken ct = default);
        Task<List<RepairJob>> GetPendingRepairJobsAsync(CancellationToken ct = default);
    }

    public interface IOmniViewReportGeneratorService
    {
        Task<OmniViewReport> GenerateComprehensiveReportAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<OmniViewReport> GenerateVaultVisibilityReportAsync(string vaultId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<OmniViewReport> GenerateBankVisibilityReportAsync(string bankCode, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<OmniViewReport> GenerateBeneficiaryReportAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<OmniViewReport> GenerateComplianceReportAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<OmniViewReport> GenerateVisibilityReportAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<OmniViewReport> GenerateVaultBankTraceReportAsync(string vaultId, string bankCode, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<byte[]> GeneratePdfReportAsync(OmniViewReport report, CancellationToken ct = default);
        Task<byte[]> GeneratePdfFromReportAsync(OmniViewReport report, CancellationToken ct = default);
        Task<string> GenerateJsonReportAsync(OmniViewReport report, CancellationToken ct = default);
        Task<string> ExportReportToJsonAsync(OmniViewReport report, CancellationToken ct = default);
        Task<string> ExportReportToPdfAsync(OmniViewReport report, CancellationToken ct = default);
    }

    public interface IOmniViewSentinelConsoleService
    {
        Task<VisibilityDashboard> GetOperatorDashboardAsync(CancellationToken ct = default);
        Task<VisibilityDashboard> GetOmniViewDashboardAsync(CancellationToken ct = default);
        Task<VaultVisibilitySummary> GetVaultByVaultVisibilityAsync(CancellationToken ct = default);
        Task<VaultVisibilitySummary> GetVaultByVaultDashboardAsync(CancellationToken ct = default);
        Task<BankVisibilitySummary> GetBankByBankVisibilityAsync(CancellationToken ct = default);
        Task<BankVisibilitySummary> GetBankByBankDashboardAsync(CancellationToken ct = default);
        Task<List<KRPTTrigger>> GetKRPTTriggerControlPanelAsync(CancellationToken ct = default);
        Task<List<KRPTTrigger>> GetKRPTControlPanelAsync(CancellationToken ct = default);
        Task<bool> ExecuteKRPTTriggerFromConsoleAsync(string triggerId, Dictionary<string, object> parameters, CancellationToken ct = default);
        Task<OmniViewReport> GenerateCompliancePdfAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<OmniViewReport> GenerateComplianceReportFromConsoleAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<OperatorAlert>> GetOperatorAlertsAsync(AlertSeverity? severity = null, CancellationToken ct = default);
        Task<List<OperatorAlert>> GetActiveAlertsForConsoleAsync(CancellationToken ct = default);
        Task<bool> AcknowledgeAlertFromConsoleAsync(string alertId, string operatorId, CancellationToken ct = default);
        Task<bool> ResolveAlertFromConsoleAsync(string alertId, string operatorId, CancellationToken ct = default);
        Task<ConsoleSummary> GetConsoleSummaryAsync(CancellationToken ct = default);
        Task<bool> RefreshAllDashboardsAsync(CancellationToken ct = default);
    }

    public class ConsoleSummary
    {
        public DateTime GeneratedAt { get; set; }
        public string SystemStatus { get; set; } = string.Empty;
        public int TotalVaults { get; set; }
        public int ActiveVaults { get; set; }
        public int VaultsWithIssues { get; set; }
        public int TotalConnectedBanks { get; set; }
        public int ActiveBankConnections { get; set; }
        public int BankConnectionsWithIssues { get; set; }
        public int TotalTriggers { get; set; }
        public int EnabledTriggers { get; set; }
        public int TotalActiveAlerts { get; set; }
        public int CriticalAlerts { get; set; }
        public int WarningAlerts { get; set; }
        public int PendingRepairJobs { get; set; }
        public List<TriggerExecutionSummary> RecentTriggerExecutions { get; set; } = new();
    }

    public class TriggerExecutionSummary
    {
        public string TriggerId { get; set; } = string.Empty;
        public string TriggerName { get; set; } = string.Empty;
        public DateTime? LastExecutedAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }
}
