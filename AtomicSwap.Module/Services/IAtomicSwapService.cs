namespace AtomicSwap.Module.Services;

/// <summary>
/// Atomic cross-chain swap via Hash Time-Locked Contracts (HTLC).
/// Supports BTC, ETH, MATIC, BNB, KoreChain, Stellar, and all EVM-compatible chains.
/// </summary>
public interface IAtomicSwapService
{
    // ── HTLC Lifecycle ────────────────────────────────────────────────────────
    Task<CreateHtlcResultDto>     CreateHtlcAsync(CreateHtlcRequestDto request, CancellationToken ct = default);
    Task<HtlcInfoDto>             GetHtlcAsync(string htlcId, string correlationId, CancellationToken ct = default);
    Task<RedeemHtlcResultDto>     RedeemHtlcAsync(RedeemHtlcRequestDto request, CancellationToken ct = default);
    Task<RefundHtlcResultDto>     RefundHtlcAsync(string htlcId, string correlationId, CancellationToken ct = default);
    Task<bool>                    IsHtlcExpiredAsync(string htlcId, string correlationId, CancellationToken ct = default);

    // ── Swap Coordination ─────────────────────────────────────────────────────
    Task<InitiateSwapResultDto>   InitiateSwapAsync(InitiateSwapRequestDto request, CancellationToken ct = default);
    Task<SwapStatusDto>           GetSwapStatusAsync(string swapId, string correlationId, CancellationToken ct = default);
    Task<CompleteSwapResultDto>   CompleteSwapAsync(string swapId, string preImage, string correlationId, CancellationToken ct = default);
    Task<SwapActionResultDto>     CancelSwapAsync(string swapId, string reason, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<SwapStatusDto>> GetActiveSwapsAsync(string walletAddress, string correlationId, CancellationToken ct = default);

    // ── Rate & Quote ──────────────────────────────────────────────────────────
    Task<SwapQuoteDto>            GetSwapQuoteAsync(SwapQuoteRequestDto request, CancellationToken ct = default);
    Task<SwapRouteDto>            FindBestRouteAsync(SwapRouteRequestDto request, CancellationToken ct = default);

    // ── Verification ─────────────────────────────────────────────────────────
    Task<bool>                    VerifyPreImageAsync(string hashLock, string preImage, string correlationId, CancellationToken ct = default);
    Task<OnChainVerificationDto>  VerifyOnChainAsync(string htlcId, string chainId, string correlationId, CancellationToken ct = default);
}

// ── DTOs ─────────────────────────────────────────────────────────────────────

public record CreateHtlcRequestDto(
    string ChainId, string SenderAddress, string ReceiverAddress,
    decimal Amount, string AssetSymbol, string HashLock,
    int TimelockSeconds, string CorrelationId);

public record CreateHtlcResultDto(
    bool Success, string HtlcId, string ContractAddress,
    string TxHash, string HashLock, DateTimeOffset ExpiresAt,
    string ChainId, string? ErrorMessage);

public record HtlcInfoDto(
    string HtlcId, string ChainId, string ContractAddress,
    string SenderAddress, string ReceiverAddress,
    decimal Amount, string AssetSymbol, string HashLock,
    string Status, DateTimeOffset ExpiresAt, string? PreImage);

public record RedeemHtlcRequestDto(
    string HtlcId, string PreImage, string ReceiverAddress, string CorrelationId);

public record RedeemHtlcResultDto(
    bool Success, string HtlcId, string TxHash,
    decimal AmountReceived, string AssetSymbol, DateTime RedeemedAt, string? ErrorMessage);

public record RefundHtlcResultDto(
    bool Success, string HtlcId, string TxHash,
    decimal AmountRefunded, string AssetSymbol, DateTime RefundedAt, string? ErrorMessage);

public record InitiateSwapRequestDto(
    string FromChainId, string ToChainId,
    string FromAsset, string ToAsset,
    decimal FromAmount, string InitiatorAddress,
    string CounterpartyAddress, int TimelockSeconds, string CorrelationId);

public record InitiateSwapResultDto(
    bool Success, string SwapId, string InitiatorHtlcId,
    string HashLock, DateTimeOffset ExpiresAt, string? ErrorMessage);

public record SwapStatusDto(
    string SwapId, string Status, string FromChainId, string ToChainId,
    string FromAsset, string ToAsset, decimal FromAmount, decimal? ToAmount,
    string InitiatorHtlcId, string? CounterpartyHtlcId,
    DateTimeOffset CreatedAt, DateTimeOffset? CompletedAt);

public record CompleteSwapResultDto(
    bool Success, string SwapId, string TxHashInitiator,
    string TxHashCounterparty, decimal AmountSwapped,
    string ToAsset, DateTime CompletedAt, string? ErrorMessage);

public record SwapActionResultDto(
    bool Success, string SwapId, string NewStatus,
    DateTime ProcessedAt, string? ErrorMessage);

public record SwapQuoteRequestDto(
    string FromChainId, string ToChainId,
    string FromAsset, string ToAsset, decimal Amount, string CorrelationId);

public record SwapQuoteDto(
    string FromAsset, string ToAsset, decimal FromAmount,
    decimal ToAmount, decimal Rate, decimal ProtocolFee,
    decimal NetworkFee, DateTimeOffset ValidUntil, string CorrelationId);

public record SwapRouteRequestDto(
    string FromChainId, string ToChainId,
    string FromAsset, string ToAsset, decimal Amount, string CorrelationId);

public record SwapRouteDto(
    string RouteId, IReadOnlyList<SwapHopDto> Hops,
    decimal TotalFee, decimal EstimatedOutputAmount, int EstimatedSeconds);

public record SwapHopDto(
    int HopNumber, string ChainId, string InputAsset,
    string OutputAsset, decimal InputAmount, decimal OutputAmount, string Protocol);

public record OnChainVerificationDto(
    bool IsVerified, string HtlcId, string ChainId,
    string Status, decimal LockedAmount, string AssetSymbol, string? TxHash);
