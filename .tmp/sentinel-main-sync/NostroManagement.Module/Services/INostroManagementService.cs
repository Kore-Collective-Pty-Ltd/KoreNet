namespace NostroManagement.Module.Services;

public interface INostroManagementService
{
    Task<NostroResult> RegisterNostroAccountAsync(RegisterNostroRequest request, CancellationToken ct = default);
    Task<NostroResult> UpdateNostroAccountAsync(string nostroId, UpdateNostroRequest request, CancellationToken ct = default);
    Task<NostroEntity?> GetNostroAccountAsync(string nostroId, CancellationToken ct = default);
    Task<List<NostroEntity>> QueryNostroAccountsAsync(NostroQuery query, CancellationToken ct = default);
    Task<PositionResult> GetPositionAsync(string nostroId, CancellationToken ct = default);
    Task<List<PositionResult>> GetAllPositionsAsync(string bankId, CancellationToken ct = default);
    Task<ReconciliationResult> ReconcileNostroAsync(string nostroId, string lickSignature, CancellationToken ct = default);
    Task<ReconciliationResult> BulkReconcileAsync(string bankId, string lickSignature, CancellationToken ct = default);
    Task<LiquidityResult> OptimizeLiquidityAsync(string bankId, string lickSignature, CancellationToken ct = default);
    Task<StatementResult> GetNostroStatementAsync(string nostroId, StatementQuery query, CancellationToken ct = default);
    Task<SwiftResult> SendMT950Async(string nostroId, string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record RegisterNostroRequest(string BankId, string CorrespondentBankId, string Currency, string AccountNumber, string SwiftBic, string AccountType, Dictionary<string, object>? Metadata, string LickSignature);
public record UpdateNostroRequest(string? Status, string? AccountNumber, Dictionary<string, object>? Metadata);
public record NostroQuery(string? BankId, string? Currency, string? Status, int Limit = 100);
public record NostroResult(bool Success, string NostroId, string Status, string? LickSignature, DateTime Timestamp, string? Error);
public record NostroEntity(string NostroId, string BankId, string CorrespondentBankId, string Currency, string AccountNumber, string SwiftBic, string AccountType, string Status, decimal Balance, DateTime CreatedAt, Dictionary<string, object>? Metadata);
public record PositionResult(bool Success, string NostroId, string Currency, decimal Balance, decimal AvailableBalance, decimal PendingIn, decimal PendingOut, DateTime Timestamp, string? Error);
public record ReconciliationResult(bool Success, string NostroId, string Status, int Matched, int Unmatched, int Exceptions, DateTime Timestamp, string? Error);
public record LiquidityResult(bool Success, string BankId, List<Dictionary<string, object>> Recommendations, decimal TotalExcess, decimal TotalDeficit, string? Error);
public record StatementQuery(DateTime? FromDate, DateTime? ToDate, int Limit = 100);
public record StatementResult(bool Success, string NostroId, List<Dictionary<string, object>> Entries, decimal OpeningBalance, decimal ClosingBalance, DateTime FromDate, DateTime ToDate, string? Error);
public record SwiftResult(bool Success, string NostroId, string MessageType, string MessageId, string Status, DateTime Timestamp, string? Error);
