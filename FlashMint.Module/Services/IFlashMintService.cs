namespace FlashMint.Module.Services;

/// <summary>
/// KoreNet Flash Mint / Flash Loan facility — atomic single-block borrow, use, repay.
/// Supports EVM chains, KoreChain native, and cross-protocol composability.
/// </summary>
public interface IFlashMintService
{
    // ── Flash Mint ────────────────────────────────────────────────────────────
    Task<FlashMintResultDto>      ExecuteFlashMintAsync(FlashMintRequestDto request, CancellationToken ct = default);
    Task<FlashMintStatusDto>      GetFlashMintStatusAsync(string operationId, string correlationId, CancellationToken ct = default);
    Task<FlashMintLimitsDto>      GetFlashMintLimitsAsync(string assetSymbol, string chainId, string correlationId, CancellationToken ct = default);

    // ── Flash Loan ────────────────────────────────────────────────────────────
    Task<FlashLoanResultDto>      ExecuteFlashLoanAsync(FlashLoanRequestDto request, CancellationToken ct = default);
    Task<FlashLoanStatusDto>      GetFlashLoanStatusAsync(string loanId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<FlashLoanPoolDto>> GetAvailablePoolsAsync(string chainId, string correlationId, CancellationToken ct = default);
    Task<FlashLoanPoolDto>        GetPoolAsync(string poolId, string correlationId, CancellationToken ct = default);

    // ── Fee Calculation ───────────────────────────────────────────────────────
    Task<FlashFeeQuoteDto>        QuoteFlashMintFeeAsync(string assetSymbol, decimal amount, string chainId, string correlationId, CancellationToken ct = default);
    Task<FlashFeeQuoteDto>        QuoteFlashLoanFeeAsync(string assetSymbol, decimal amount, string poolId, string correlationId, CancellationToken ct = default);

    // ── Arbitrage Bundles ─────────────────────────────────────────────────────
    Task<ArbBundleResultDto>      ExecuteArbitrageBundleAsync(ArbBundleRequestDto request, CancellationToken ct = default);
    Task<ArbBundleResultDto>      SimulateArbitrageBundleAsync(ArbBundleRequestDto request, CancellationToken ct = default);

    // ── Statistics ────────────────────────────────────────────────────────────
    Task<FlashMintStatsDto>       GetProtocolStatsAsync(string chainId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<FlashMintResultDto>> GetHistoryAsync(string walletAddress, DateTimeOffset from, DateTimeOffset to, string correlationId, CancellationToken ct = default);
}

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
