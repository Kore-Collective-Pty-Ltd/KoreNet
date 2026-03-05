namespace CoreBankingAdapters.Core;

public interface ICoreAdapter
{
    string AdapterName { get; }
    bool IsConfigured { get; }
    Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default);
    Task<PostingResult> PostTransactionAsync(PostingRequest request, CancellationToken ct = default);
    Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default);
    Task<GLEntryResult> GetGLEntryAsync(string transactionId, CancellationToken ct = default);
}

public sealed record PostingRequest(string AccountId, decimal Amount, string Currency, string Reference, string Narrative);
public sealed record PostingResult(bool Success, string? TransactionId, string? ErrorMessage);
public sealed record BalanceResult(decimal Available, decimal Ledger, string Currency);
public sealed record GLEntryResult(string TransactionId, decimal Amount, string Status, DateTimeOffset PostedAt);
public sealed record AdapterHealthResult(bool IsHealthy, string AdapterName, string? ErrorMessage);
