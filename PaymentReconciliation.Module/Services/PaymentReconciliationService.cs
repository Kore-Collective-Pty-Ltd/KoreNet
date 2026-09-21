using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace PaymentReconciliation.Module.Services;

public class PaymentReconciliationService : IPaymentReconciliationService
{
    private const string UnavailableMessage = "Payment reconciliation backend is unavailable.";

    private readonly ILogger<PaymentReconciliationService> _logger;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IPaymentReconciliationBackendReadiness _backendReadiness;

    public PaymentReconciliationService(
        ILogger<PaymentReconciliationService> logger,
        IStructuredLogger structuredLogger,
        IPaymentReconciliationBackendReadiness backendReadiness)
    {
        _logger = logger;
        _structuredLogger = structuredLogger;
        _backendReadiness = backendReadiness;
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        var readiness = await _backendReadiness.CheckAsync();
        return new HealthCheckResult(readiness.IsReady, "7.7.7", DateTime.UtcNow, 0, 0);
    }

    public async Task<ReconciliationResult> ReconcilePaymentAsync(ReconcilePaymentRequest request)
    {
        await LogUnavailableAsync("ReconcilePayment", new { request.PaymentId });
        return UnavailableReconciliationResult();
    }

    public async Task<ReconciliationResult> ReconcileBatchAsync(ReconcileBatchRequest request)
    {
        await LogUnavailableAsync("ReconcileBatch", new { Count = request.PaymentIds.Count() });
        return UnavailableReconciliationResult();
    }

    public async Task<ReconciliationStatus> GetReconciliationStatusAsync(string reconciliationId)
    {
        await LogUnavailableAsync("GetStatus", new { reconciliationId });
        return new ReconciliationStatus(reconciliationId, "Unavailable", 0, 0, 0, 0, DateTime.MinValue, null);
    }

    public async Task<IEnumerable<ReconciliationSummary>> GetReconciliationHistoryAsync(ReconciliationQueryRequest query)
    {
        return await ThrowUnavailableAsync<IEnumerable<ReconciliationSummary>>(
            "GetHistory",
            new { query.SourceSystem, query.TargetSystem });
    }

    public async Task<IEnumerable<Discrepancy>> GetDiscrepanciesAsync(DiscrepancyQueryRequest query)
    {
        return await ThrowUnavailableAsync<IEnumerable<Discrepancy>>(
            "GetDiscrepancies",
            new { query.ReconciliationId });
    }

    public async Task<DiscrepancyResolution> ResolveDiscrepancyAsync(ResolveDiscrepancyRequest request)
    {
        await LogUnavailableAsync("ResolveDiscrepancy", new { request.DiscrepancyId });
        return new DiscrepancyResolution(false, request.DiscrepancyId, "Unavailable", UnavailableMessage);
    }

    public async Task<bool> EscalateDiscrepancyAsync(string discrepancyId, EscalationRequest request)
    {
        await LogUnavailableAsync("EscalateDiscrepancy", new { discrepancyId, request.EscalateTo });
        return false;
    }

    public async Task<IEnumerable<DiscrepancyRule>> GetDiscrepancyRulesAsync()
    {
        return await ThrowUnavailableAsync<IEnumerable<DiscrepancyRule>>("GetDiscrepancyRules", new { });
    }

    public async Task<bool> UpdateDiscrepancyRuleAsync(string ruleId, DiscrepancyRuleUpdate update)
    {
        await LogUnavailableAsync("UpdateDiscrepancyRule", new { ruleId });
        return false;
    }

    public async Task<MatchingResult> MatchBankStatementAsync(BankStatementRequest request)
    {
        await LogUnavailableAsync("MatchBankStatement", new { request.AccountId, request.StatementDate });
        return UnavailableMatchingResult();
    }

    public async Task<MatchingResult> MatchLedgerEntriesAsync(LedgerMatchRequest request)
    {
        await LogUnavailableAsync("MatchLedgerEntries", new { request.AccountId });
        return UnavailableMatchingResult();
    }

    public async Task<IEnumerable<UnmatchedItem>> GetUnmatchedItemsAsync(string accountId, DateTime? from = null, DateTime? to = null)
    {
        return await ThrowUnavailableAsync<IEnumerable<UnmatchedItem>>("GetUnmatchedItems", new { accountId });
    }

    public async Task<bool> ManualMatchAsync(ManualMatchRequest request)
    {
        await LogUnavailableAsync("ManualMatch", new { request.SourceItemId, request.TargetItemId });
        return false;
    }

    public async Task<AccountReconciliation> ReconcileAccountAsync(AccountReconcileRequest request)
    {
        await LogUnavailableAsync("ReconcileAccount", new { request.AccountId, request.AsOfDate });
        return new AccountReconciliation(request.AccountId, request.AsOfDate, 0m, 0m, 0m, Enumerable.Empty<ReconciliationItem>(), "Unavailable");
    }

    public async Task<IEnumerable<AccountBalance>> GetAccountBalancesAsync(string accountId)
    {
        return await ThrowUnavailableAsync<IEnumerable<AccountBalance>>("GetAccountBalances", new { accountId });
    }

    public async Task<BalanceComparison> CompareBalancesAsync(BalanceCompareRequest request)
    {
        await LogUnavailableAsync("CompareBalances", new { request.AccountId, request.Date });
        return new BalanceComparison(request.AccountId, request.Date, Enumerable.Empty<SourceBalance>(), 0m, false);
    }

    public async Task<SettlementReconciliation> ReconcileSettlementAsync(SettlementReconcileRequest request)
    {
        await LogUnavailableAsync("ReconcileSettlement", new { request.SettlementId });
        return new SettlementReconciliation(request.SettlementId, 0m, 0m, 0m, "Unavailable", Enumerable.Empty<SettlementItem>());
    }

    public async Task<IEnumerable<SettlementDiscrepancy>> GetSettlementDiscrepanciesAsync(string settlementId)
    {
        return await ThrowUnavailableAsync<IEnumerable<SettlementDiscrepancy>>(
            "GetSettlementDiscrepancies",
            new { settlementId });
    }

    public async Task<bool> ConfirmSettlementAsync(string settlementId, SettlementConfirmation confirmation)
    {
        await LogUnavailableAsync("ConfirmSettlement", new { settlementId });
        return false;
    }

    public async Task<ReconciliationReport> GenerateReportAsync(ReportRequest request)
    {
        return await ThrowUnavailableAsync<ReconciliationReport>("GenerateReport", new { request.ReportType });
    }

    public async Task<byte[]> ExportReconciliationAsync(ExportRequest request)
    {
        return await ThrowUnavailableAsync<byte[]>(
            "ExportReconciliation",
            new { request.ReconciliationId, request.Format });
    }

    public async Task<IEnumerable<ReconciliationMetrics>> GetMetricsAsync(MetricsRequest request)
    {
        return await ThrowUnavailableAsync<IEnumerable<ReconciliationMetrics>>(
            "GetMetrics",
            new { request.From, request.To });
    }

    public async Task<AutoReconcileResult> RunAutoReconciliationAsync(AutoReconcileRequest request)
    {
        await LogUnavailableAsync("RunAutoReconciliation", new { request.AccountId });
        return new AutoReconcileResult(false, 0, 0, 0, UnavailableMessage);
    }

    public async Task<IEnumerable<ReconciliationSchedule>> GetSchedulesAsync()
    {
        return await ThrowUnavailableAsync<IEnumerable<ReconciliationSchedule>>("GetSchedules", new { });
    }

    public async Task<bool> UpdateScheduleAsync(string scheduleId, ScheduleUpdate update)
    {
        await LogUnavailableAsync("UpdateSchedule", new { scheduleId });
        return false;
    }

    public async Task<bool> TriggerScheduledReconciliationAsync(string scheduleId)
    {
        await LogUnavailableAsync("TriggerScheduledReconciliation", new { scheduleId });
        return false;
    }

    private static ReconciliationResult UnavailableReconciliationResult()
        => new(false, string.Empty, "Unavailable", 0, 0, 0, DateTime.MinValue, UnavailableMessage);

    private static MatchingResult UnavailableMatchingResult()
        => new(false, 0, 0, 0, Enumerable.Empty<MatchedPair>(), Enumerable.Empty<UnmatchedItem>(), UnavailableMessage);

    private async Task LogUnavailableAsync(string operation, object context)
    {
        await _structuredLogger.LogAsync($"PaymentReconciliation.{operation}", context, LogLevel.Warning);
        _logger.LogWarning(
            "Payment reconciliation operation {Operation} is unavailable because no reconciliation backend is implemented",
            operation);
    }

    private async Task<T> ThrowUnavailableAsync<T>(string operation, object context)
    {
        await LogUnavailableAsync(operation, context);
        throw new PaymentReconciliationUnavailableException();
    }
}
