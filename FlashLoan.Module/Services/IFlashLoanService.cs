namespace FlashLoan.Module.Services;

public interface IFlashLoanService
{
    Task<FlashLoanResult> ExecuteFlashLoanAsync(FlashLoanRequest request, CancellationToken ct = default);
    Task<FlashLoanResult> GetFlashLoanStatusAsync(string operationId, CancellationToken ct = default);
    Task<List<FlashLoanRecord>> GetFlashLoanHistoryAsync(string? chain, int limit = 100, CancellationToken ct = default);
    Task<FlashLoanConfig> GetFlashLoanConfigAsync(string chain, CancellationToken ct = default);
    Task<FlashLoanResult> CalculateFlashLoanFeeAsync(string chain, string tokenAddress, decimal amount, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record FlashLoanRequest(string Chain, string TokenAddress, decimal Amount, string BorrowerAddress, string CallbackContract, string CallbackData, string LickSignature);
public record FlashLoanResult(bool Success, string OperationId, string Status, string? TransactionHash, decimal Amount, decimal Fee, string Chain, DateTime Timestamp, string? ErrorMessage);
public record FlashLoanRecord(string OperationId, string Chain, string TokenAddress, decimal Amount, decimal Fee, string BorrowerAddress, string Status, string? TransactionHash, DateTime ExecutedAt);
public record FlashLoanConfig(string Chain, decimal MaxLoanAmount, decimal FeeRate, List<string> SupportedTokens, decimal AvailableLiquidity);
