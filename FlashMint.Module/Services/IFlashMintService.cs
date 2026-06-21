namespace FlashMint.Module.Services;

/// <summary>
/// KoreNet Flash Mint / Flash Loan facility — atomic single-block borrow, use, repay.
/// Supports EVM chains, KoreChain native, and cross-protocol composability.
/// </summary>
public interface IFlashMintService
{
    Task<FlashResult> ExecuteFlashMintAsync(FlashMintRequest request, CancellationToken ct = default);
    Task<FlashResult> GetFlashMintStatusAsync(string operationId, CancellationToken ct = default);
    Task<List<FlashMintRecord>> GetFlashMintHistoryAsync(string? chain, int limit = 100, CancellationToken ct = default);
    Task<FlashMintConfig> GetFlashMintConfigAsync(string chain, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record FlashMintRequest(
    string Chain, string TokenAddress, decimal Amount, string RecipientAddress,
    string? CallbackContract = null, string? CallbackData = null, string? LickSignature = null);

public record FlashResult(
    bool Success, string OperationId, string Status, string? TxHash,
    decimal Amount, string Chain, DateTime ExecutedAt, string? ErrorMessage);

public record FlashMintRecord(
    string OperationId, string Chain, string TokenAddress, decimal Amount,
    string Recipient, string Status, string? TxHash, DateTime ExecutedAt);

public record FlashMintConfig(
    string Chain, decimal MaxMintAmount, decimal FeeRate, List<string> SupportedAssets);

// ── DTOs ─────────────────────────────────────────────────────────────────────

public record FlashMintRequestDto(
    string AssetSymbol, decimal Amount, string ChainId,
    string BorrowerContractAddress, string CallbackData,
    string CorrelationId);

public record FlashMintResultDto(
    bool Success, string OperationId, string TxHash,
    decimal AmountMinted, decimal FeePaid, string AssetSymbol,
    string ChainId, DateTime ExecutedAt, string? ErrorMessage);

public record FlashMintStatusDto(
    string OperationId, string Status, string AssetSymbol,
    decimal Amount, string TxHash, DateTime UpdatedAt);

public record FlashMintLimitsDto(
    string AssetSymbol, string ChainId,
    decimal MaxMintAmount, decimal MaxFeeRate,
    decimal CurrentAvailableLiquidity, bool IsEnabled);

public record FlashLoanRequestDto(
    string AssetSymbol, decimal Amount, string PoolId,
    string BorrowerContractAddress, string CallbackData,
    string CorrelationId);

public record FlashLoanResultDto(
    bool Success, string LoanId, string TxHash,
    decimal AmountBorrowed, decimal FeePaid, string AssetSymbol,
    string PoolId, DateTime ExecutedAt, string? ErrorMessage);

public record FlashLoanStatusDto(
    string LoanId, string Status, string AssetSymbol,
    decimal Amount, decimal FeePaid, string TxHash, DateTime UpdatedAt);

public record FlashLoanPoolDto(
    string PoolId, string AssetSymbol, string ChainId,
    decimal TotalLiquidity, decimal AvailableLiquidity,
    decimal FeeRateBps, bool IsActive);

public record FlashFeeQuoteDto(
    string AssetSymbol, decimal Amount, decimal FeeAmount,
    decimal FeeRateBps, string ChainId, DateTimeOffset ValidUntil);

public record ArbBundleRequestDto(
    string ChainId, string ExecutorContractAddress,
    IReadOnlyList<ArbStepDto> Steps,
    string BorrowAsset, decimal BorrowAmount,
    string CorrelationId);

public record ArbStepDto(
    int StepNumber, string Protocol, string Action,
    string InputAsset, decimal InputAmount,
    string OutputAsset, decimal MinOutputAmount, string CallData);

public record ArbBundleResultDto(
    bool Success, string BundleId, string TxHash,
    decimal GrossProfit, decimal NetProfit, decimal TotalFees,
    bool IsSimulation, DateTime ExecutedAt, string? ErrorMessage);

public record FlashMintStatsDto(
    string ChainId, decimal TotalVolumeAllTime,
    decimal TotalFeesCollected, long TotalTransactions,
    decimal Volume24h, long Transactions24h, DateTime AsOf);
