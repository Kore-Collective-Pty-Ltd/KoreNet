using Common.Fabric.Audit;
using Common.Fabric.Logging;

namespace Banking.Module.Services;

public interface IBankingService
{
    Task<AccountResult> CreateAccountAsync(CreateAccountRequest request, CancellationToken ct = default);
    Task<AccountResult> UpdateAccountAsync(string accountId, UpdateAccountRequest request, CancellationToken ct = default);
    Task<AccountResult> FreezeAccountAsync(string accountId, string reason, string lickSignature, CancellationToken ct = default);
    Task<AccountResult> UnfreezeAccountAsync(string accountId, string lickSignature, CancellationToken ct = default);
    Task<AccountEntity?> GetAccountAsync(string accountId, CancellationToken ct = default);
    Task<List<AccountEntity>> QueryAccountsAsync(AccountQuery query, CancellationToken ct = default);
    Task<TransferResult> InitiateTransferAsync(TransferRequest request, CancellationToken ct = default);
    Task<TransferResult> GetTransferStatusAsync(string transferId, CancellationToken ct = default);
    Task<StatementResult> GetStatementAsync(string accountId, StatementQuery query, CancellationToken ct = default);
    Task<ReconciliationResult> ReconcileAccountAsync(string accountId, string lickSignature, CancellationToken ct = default);
    Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record CreateAccountRequest(string BankId, string AccountHolder, string AccountType, string Currency, string Country, Dictionary<string, string>? Metadata, string LickSignature);
public record UpdateAccountRequest(string? AccountHolder, string? Status, Dictionary<string, string>? Metadata, string LickSignature);
public record AccountQuery(string? BankId, string? AccountType, string? Currency, string? Status, int Limit = 100);
public record TransferRequest(string Uetr, string SourceAccountId, string DestinationAccountId, decimal Amount, string Currency, string Reference, string TransferType, string? SwiftMessageType, string LickSignature);
public record StatementQuery(DateTime? FromDate, DateTime? ToDate, int Limit = 100);
public record AccountResult(bool Success, string AccountId, string Status, string? LickSignature, DateTime Timestamp, string? Error);
public record AccountEntity(string AccountId, string BankId, string AccountHolder, string AccountType, string Currency, string Country, decimal Balance, string Status, DateTime CreatedAt, DateTime? UpdatedAt);
public record TransferResult(bool Success, string TransferId, string Status, string? TransactionHash, string? Uetr, decimal Amount, string Currency, DateTime Timestamp, string? Error);
public record StatementResult(bool Success, string AccountId, List<StatementEntry> Entries, decimal OpeningBalance, decimal ClosingBalance, DateTime FromDate, DateTime ToDate, string? Error);
public record StatementEntry(string TransactionId, string Type, decimal Amount, string Currency, string Description, decimal BalanceAfter, DateTime Timestamp);
public record ReconciliationResult(bool Success, string AccountId, string ReconciliationStatus, int MatchedCount, int UnmatchedCount, decimal Variance, DateTime Timestamp, string? Error);
public record BalanceResult(bool Success, string AccountId, decimal Available, decimal Pending, decimal Total, string Currency, DateTime Timestamp, string? Error);
