namespace PaymentReconciliation.Module.Services;

public interface IPaymentReconciliationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Reconciliation Operations
    Task<ReconciliationResult> ReconcilePaymentAsync(ReconcilePaymentRequest request);
    Task<ReconciliationResult> ReconcileBatchAsync(ReconcileBatchRequest request);
    Task<ReconciliationStatus> GetReconciliationStatusAsync(string reconciliationId);
    Task<IEnumerable<ReconciliationSummary>> GetReconciliationHistoryAsync(ReconciliationQueryRequest query);
    
    // Discrepancy Management
    Task<IEnumerable<Discrepancy>> GetDiscrepanciesAsync(DiscrepancyQueryRequest query);
    Task<DiscrepancyResolution> ResolveDiscrepancyAsync(ResolveDiscrepancyRequest request);
    Task<bool> EscalateDiscrepancyAsync(string discrepancyId, EscalationRequest request);
    Task<IEnumerable<DiscrepancyRule>> GetDiscrepancyRulesAsync();
    Task<bool> UpdateDiscrepancyRuleAsync(string ruleId, DiscrepancyRuleUpdate update);
    
    // Statement Matching
    Task<MatchingResult> MatchBankStatementAsync(BankStatementRequest request);
    Task<MatchingResult> MatchLedgerEntriesAsync(LedgerMatchRequest request);
    Task<IEnumerable<UnmatchedItem>> GetUnmatchedItemsAsync(string accountId, DateTime? from = null, DateTime? to = null);
    Task<bool> ManualMatchAsync(ManualMatchRequest request);
    
    // Account Reconciliation
    Task<AccountReconciliation> ReconcileAccountAsync(AccountReconcileRequest request);
    Task<IEnumerable<AccountBalance>> GetAccountBalancesAsync(string accountId);
    Task<BalanceComparison> CompareBalancesAsync(BalanceCompareRequest request);
    
    // Settlement Reconciliation
    Task<SettlementReconciliation> ReconcileSettlementAsync(SettlementReconcileRequest request);
    Task<IEnumerable<SettlementDiscrepancy>> GetSettlementDiscrepanciesAsync(string settlementId);
    Task<bool> ConfirmSettlementAsync(string settlementId, SettlementConfirmation confirmation);
    
    // Reporting
    Task<ReconciliationReport> GenerateReportAsync(ReportRequest request);
    Task<byte[]> ExportReconciliationAsync(ExportRequest request);
    Task<IEnumerable<ReconciliationMetrics>> GetMetricsAsync(MetricsRequest request);
    
    // Automation
    Task<AutoReconcileResult> RunAutoReconciliationAsync(AutoReconcileRequest request);
    Task<IEnumerable<ReconciliationSchedule>> GetSchedulesAsync();
    Task<bool> UpdateScheduleAsync(string scheduleId, ScheduleUpdate update);
    Task<bool> TriggerScheduledReconciliationAsync(string scheduleId);
}

// Reconciliation Types
public record ReconcilePaymentRequest(string PaymentId, string SourceSystem, string TargetSystem, Dictionary<string, object>? AdditionalData = null);
public record ReconcileBatchRequest(IEnumerable<string> PaymentIds, string SourceSystem, string TargetSystem, bool ContinueOnError = true);
public record ReconciliationResult(bool Success, string ReconciliationId, string Status, int Matched, int Unmatched, int Discrepancies, DateTime CompletedAt, string? ErrorMessage);
public record ReconciliationStatus(string ReconciliationId, string Status, int TotalItems, int ProcessedItems, int MatchedItems, int DiscrepancyItems, DateTime StartedAt, DateTime? CompletedAt);
public record ReconciliationSummary(string ReconciliationId, string Type, string SourceSystem, string TargetSystem, int TotalItems, int Matched, int Discrepancies, DateTime CompletedAt);
public record ReconciliationQueryRequest(string? SourceSystem = null, string? TargetSystem = null, DateTime? From = null, DateTime? To = null, string? Status = null, int Limit = 50, int Offset = 0);

// Discrepancy Types
public record Discrepancy(string DiscrepancyId, string ReconciliationId, string Type, string SourceReference, string TargetReference, decimal SourceAmount, decimal TargetAmount, decimal Variance, string Status, DateTime DetectedAt, string? Resolution);
public record DiscrepancyQueryRequest(string? ReconciliationId = null, string? Type = null, string? Status = null, decimal? MinVariance = null, DateTime? From = null, DateTime? To = null, int Limit = 50);
public record ResolveDiscrepancyRequest(string DiscrepancyId, string Resolution, string ResolvedBy, string? Notes = null, Dictionary<string, object>? AdjustmentData = null);
public record DiscrepancyResolution(bool Success, string DiscrepancyId, string Status, string? ErrorMessage);
public record EscalationRequest(string Reason, string EscalateTo, int Priority);
public record DiscrepancyRule(string RuleId, string Name, string Type, decimal Threshold, string Action, bool IsActive);
public record DiscrepancyRuleUpdate(string? Name = null, decimal? Threshold = null, string? Action = null, bool? IsActive = null);

// Statement Matching Types
public record BankStatementRequest(string AccountId, byte[] StatementData, string Format, DateTime StatementDate);
public record LedgerMatchRequest(string AccountId, DateTime From, DateTime To, string LedgerSource);
public record MatchingResult(bool Success, int TotalItems, int Matched, int Unmatched, IEnumerable<MatchedPair> Matches, IEnumerable<UnmatchedItem> Unmatched_Items, string? ErrorMessage);
public record MatchedPair(string SourceId, string TargetId, decimal Amount, DateTime Date, double ConfidenceScore);
public record UnmatchedItem(string ItemId, string Source, decimal Amount, DateTime Date, string Description, string? SuggestedMatch);
public record ManualMatchRequest(string SourceItemId, string TargetItemId, string MatchedBy, string? Notes = null);

// Account Reconciliation Types
public record AccountReconcileRequest(string AccountId, DateTime AsOfDate, string ReconciliationType);
public record AccountReconciliation(string AccountId, DateTime AsOfDate, decimal BookBalance, decimal BankBalance, decimal Variance, IEnumerable<ReconciliationItem> OutstandingItems, string Status);
public record ReconciliationItem(string ItemId, string Type, decimal Amount, DateTime Date, string Description, int DaysOutstanding);
public record AccountBalance(string AccountId, string BalanceType, decimal Amount, string Currency, DateTime AsOf);
public record BalanceCompareRequest(string AccountId, DateTime Date, IEnumerable<string> Sources);
public record BalanceComparison(string AccountId, DateTime Date, IEnumerable<SourceBalance> Balances, decimal MaxVariance, bool IsReconciled);
public record SourceBalance(string Source, decimal Balance, DateTime AsOf);

// Settlement Reconciliation Types
public record SettlementReconcileRequest(string SettlementId, string SettlementType, DateTime SettlementDate);
public record SettlementReconciliation(string SettlementId, decimal ExpectedAmount, decimal ActualAmount, decimal Variance, string Status, IEnumerable<SettlementItem> Items);
public record SettlementItem(string ItemId, string Type, decimal Amount, string Status);
public record SettlementDiscrepancy(string DiscrepancyId, string SettlementId, string Type, decimal ExpectedAmount, decimal ActualAmount, string Status);
public record SettlementConfirmation(string ConfirmedBy, string? Notes = null, Dictionary<string, object>? AdjustmentData = null);

// Reporting Types
public record ReportRequest(string ReportType, DateTime From, DateTime To, string? AccountId = null, string Format = "pdf");
public record ReconciliationReport(string ReportId, string ReportType, byte[] Content, string Format, DateTime GeneratedAt);
public record ExportRequest(string ReconciliationId, string Format, IEnumerable<string>? IncludeSections = null);
public record MetricsRequest(DateTime From, DateTime To, string? AccountId = null, string Granularity = "daily");
public record ReconciliationMetrics(DateTime Date, int TotalReconciliations, int Successful, int Failed, decimal TotalVariance, double AvgProcessingTimeMs);

// Automation Types
public record AutoReconcileRequest(string AccountId, DateTime From, DateTime To, bool ResolveMinorDiscrepancies = true, decimal AutoResolveThreshold = 0.01m);
public record AutoReconcileResult(bool Success, int Processed, int AutoResolved, int RequiresReview, string? ErrorMessage);
public record ReconciliationSchedule(string ScheduleId, string Name, string AccountId, string Frequency, DateTime NextRun, bool IsActive);
public record ScheduleUpdate(string? Frequency = null, DateTime? NextRun = null, bool? IsActive = null);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int PendingReconciliations, int OpenDiscrepancies);

public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
