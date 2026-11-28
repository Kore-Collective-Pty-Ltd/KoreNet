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

    /// <summary>
    /// Universal Visibility Repair Service Interface - Production-ready implementation for KoreNet.
    /// Detects and repairs "credited but invisible" transactions across all banks, vaults, rails and ledgers.
    /// </summary>
    public interface IUniversalVisibilityRepairService
    {
        /// <summary>
        /// Execute full Universal Visibility Repair across all banks, vaults, rails and ledgers.
        /// </summary>
        Task<UniversalVisibilityRepairResult> ExecuteFullRepairAsync(UniversalVisibilityRepairRequest request, CancellationToken ct = default);
        
        /// <summary>
        /// Detect all "credited but invisible" transactions across the system.
        /// </summary>
        Task<InvisibleCreditDetectionResult> DetectInvisibleCreditsAsync(UniversalVisibilityRepairRequest request, CancellationToken ct = default);
        
        /// <summary>
        /// Correlate detected credits with KoreID, UETR, vault and beneficiary information.
        /// </summary>
        Task<List<CorrelatedInvisibleCredit>> CorrelateCreditsAsync(List<InvisibleCreditRecord> credits, CancellationToken ct = default);
        
        /// <summary>
        /// Execute idempotent repair operations for each invisible credit.
        /// </summary>
        Task<List<AuditVisibilityRepairRecord>> ExecuteRepairsAsync(string repairJobId, List<CorrelatedInvisibleCredit> correlatedCredits, UniversalVisibilityRepairRequest request, CancellationToken ct = default);
        
        /// <summary>
        /// Anchor repaired states to KoreChain/CoreLedger for immutable audit trail.
        /// </summary>
        Task<List<ChainAnchorResult>> AnchorRepairedStatesAsync(List<AuditVisibilityRepairRecord> repairRecords, CancellationToken ct = default);
        
        /// <summary>
        /// Reflect repaired states in OmniView/UV/reporting layers.
        /// </summary>
        Task ReflectInReportingLayersAsync(List<AuditVisibilityRepairRecord> repairRecords, CancellationToken ct = default);
        
        /// <summary>
        /// Generate bank-officer style PDF exports per institution.
        /// </summary>
        Task<List<BankOfficerReport>> GenerateBankOfficerReportsAsync(List<AuditVisibilityRepairRecord> repairRecords, CancellationToken ct = default);
        
        /// <summary>
        /// Register KRPT trigger for scheduled visibility repair execution.
        /// </summary>
        Task<KRPTTrigger?> RegisterKRPTTriggerAsync(UniversalVisibilityRepairRequest request, CancellationToken ct = default);
        
        /// <summary>
        /// Execute visibility repair triggered by Sentinel KRPT.
        /// </summary>
        Task<UniversalVisibilityRepairResult> ExecuteFromKRPTTriggerAsync(string triggerId, Dictionary<string, object> parameters, CancellationToken ct = default);
    }

    #region Universal Visibility Repair Models

    public class UniversalVisibilityRepairRequest
    {
        public string? BankCode { get; set; }
        public string? VaultId { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public string? OperatorId { get; set; }
        public string? OperatorName { get; set; }
        public string? OperatorRole { get; set; }
        public bool GenerateBankOfficerReports { get; set; } = true;
        public bool RegisterKRPTTrigger { get; set; } = false;
        public string? ScheduleCron { get; set; }

        // W24 remediation: repairs that assert SPENDABLE visibility are refused
        // unless an operator explicitly overrides AND supplies an evidence /
        // authority reference. Both are recorded on the audit record.
        public bool AllowSpendableAssertion { get; set; }
        public string? SpendableAssertionEvidenceRef { get; set; }
    }

    public class UniversalVisibilityRepairResult
    {
        public string RepairJobId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int TotalTransactionsScanned { get; set; }
        public int InvisibleCreditsDetected { get; set; }
        public int CreditsRepaired { get; set; }
        public int CreditsAlreadyVisible { get; set; }
        public int RepairsFailed { get; set; }
        public List<InvisibleCreditRecord> DetectedCredits { get; set; } = new();
        public List<CorrelatedInvisibleCredit> CorrelatedCredits { get; set; } = new();
        public List<AuditVisibilityRepairRecord> AuditRecords { get; set; } = new();
        public List<ChainAnchorResult> ChainAnchors { get; set; } = new();
        public List<BankOfficerReport> BankOfficerReports { get; set; } = new();
        public string? KRPTTriggerId { get; set; }
        public string? ErrorMessage { get; set; }
        public string OperatorId { get; set; } = string.Empty;
        public string OperatorName { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }

    public class InvisibleCreditDetectionResult
    {
        public string DetectionId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int TotalScanned { get; set; }
        public List<InvisibleCreditRecord> DetectedCredits { get; set; } = new();
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class InvisibleCreditRecord
    {
        public Guid TransactionId { get; set; }
        public string? PaymentId { get; set; }
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? BeneficiaryId { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BankCode { get; set; }
        public string? BankName { get; set; }
        public string? AccountNumber { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string CurrentStatus { get; set; } = string.Empty;
        public string? VisibilityStatus { get; set; }
        public bool GlPosted { get; set; }
        public bool IsSpendable { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? PostedAt { get; set; }
        public string? LastError { get; set; }
        public string DetectionReason { get; set; } = string.Empty;
        public string SuggestedRepairAction { get; set; } = string.Empty;
    }

    public class CorrelatedInvisibleCredit
    {
        public InvisibleCreditRecord Credit { get; set; } = new();
        public string CorrelationId { get; set; } = string.Empty;
        public bool KoreIdCorrelated { get; set; }
        public bool UetrCorrelated { get; set; }
        public bool VaultCorrelated { get; set; }
        public bool BankCorrelated { get; set; }
        public bool FullyCorrelated { get; set; }
        public List<LedgerEvent>? RelatedLedgerEvents { get; set; }
        public VaultVisibilityDetail? VaultDetail { get; set; }
        public BankConnectionDetail? BankConnection { get; set; }
        public string? CorrelationError { get; set; }
    }

    public class AuditVisibilityRepairRecord
    {
        public Guid Id { get; set; }
        public string RepairJobId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string TargetEntityType { get; set; } = string.Empty;
        public string TargetEntityId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? VaultId { get; set; }
        public string? BeneficiaryId { get; set; }
        public string? BankCode { get; set; }
        public string? BankName { get; set; }
        public string PreviousState { get; set; } = string.Empty;
        public string? NewState { get; set; }
        public string? PreviousVisibilityStatus { get; set; }
        public string? NewVisibilityStatus { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string RepairAction { get; set; } = string.Empty;
        public string? RepairDetails { get; set; }
        public string? SqlExecuted { get; set; }
        public int AffectedRows { get; set; }
        public string OperatorId { get; set; } = string.Empty;
        public string? OperatorName { get; set; }
        public string? OperatorRole { get; set; }
        public bool IsIdempotent { get; set; }
        public string? IdempotencyKey { get; set; }
        public bool WasAlreadyRepaired { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? KoreChainAnchorHash { get; set; }
        public string? KoreChainBlockNumber { get; set; }
        public string? UllBroadcastId { get; set; }
        public string? SentinelTriggerId { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class BankOfficerReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public int TotalRepairs { get; set; }
        public decimal TotalAmount { get; set; }
        public List<string> Currencies { get; set; } = new();
        public List<AuditVisibilityRepairRecord> RepairRecords { get; set; } = new();
        public byte[]? PdfContent { get; set; }
    }

    #endregion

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
