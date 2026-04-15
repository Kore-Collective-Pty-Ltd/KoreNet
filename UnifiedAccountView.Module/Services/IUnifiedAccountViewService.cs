namespace UnifiedAccountView.Module.Services;

public interface IUnifiedAccountViewService
{
    Task<UnifiedAccountResult> GetUnifiedViewAsync(string entityId, CancellationToken ct = default);
    Task<UnifiedAccountResult> GetUnifiedBalancesAsync(string entityId, CancellationToken ct = default);
    Task<UnifiedStatementResult> GetConsolidatedStatementAsync(string entityId, StatementQuery query, CancellationToken ct = default);
    Task<List<AccountSummary>> GetAccountSummariesAsync(string entityId, CancellationToken ct = default);
    Task<AccountLinkResult> LinkAccountAsync(LinkAccountRequest request, CancellationToken ct = default);
    Task<AccountLinkResult> UnlinkAccountAsync(string linkId, string lickSignature, CancellationToken ct = default);
    Task<List<AccountLink>> GetLinkedAccountsAsync(string entityId, CancellationToken ct = default);
    Task<PositionResult> GetAggregatePositionAsync(string entityId, string currency, CancellationToken ct = default);
    Task<ExposureResult> GetExposureAsync(string entityId, CancellationToken ct = default);
    Task<ReconciliationResult> ReconcileUnifiedViewAsync(string entityId, string lickSignature, CancellationToken ct = default);
    Task<DashboardResult> GetInfinityVortexDashboardAsync(string entityId, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record UnifiedAccountResult(bool Success, string EntityId, List<AccountSummary> Accounts, decimal TotalBalance, Dictionary<string, decimal> BalanceByCurrency, DateTime Timestamp, string? Error);
public record UnifiedStatementResult(bool Success, string EntityId, List<Dictionary<string, object>> Entries, decimal OpeningBalance, decimal ClosingBalance, DateTime FromDate, DateTime ToDate, string? Error);
public record StatementQuery(DateTime? FromDate, DateTime? ToDate, int Limit = 100);
public record AccountSummary(string AccountId, string AccountType, string Module, string Currency, decimal Balance, string Status);
public record LinkAccountRequest(string EntityId, string ExternalAccountId, string Provider, string AccountType, string Currency, Dictionary<string, object>? Metadata, string LickSignature);
public record AccountLinkResult(bool Success, string LinkId, string EntityId, string ExternalAccountId, string Status, DateTime Timestamp, string? Error);
public record AccountLink(string LinkId, string EntityId, string ExternalAccountId, string Provider, string Status, DateTime LinkedAt);
public record PositionResult(bool Success, string EntityId, string Currency, decimal Balance, decimal AvailableBalance, decimal PendingBalance, DateTime Timestamp, string? Error);
public record ExposureResult(bool Success, string EntityId, Dictionary<string, decimal> ExposureByCurrency, Dictionary<string, decimal> ExposureByModule, decimal TotalExposure, string? Error);
public record ReconciliationResult(bool Success, string EntityId, string Status, int Matched, int Unmatched, int Exceptions, DateTime Timestamp, string? Error);
public record DashboardResult(bool Success, string EntityId, Dictionary<string, object> GlobalMeshData, Dictionary<string, object> InfinityMeshData, Dictionary<string, object> TopologyData, Dictionary<string, object> HydrationData, DateTime Timestamp, string? Error);
