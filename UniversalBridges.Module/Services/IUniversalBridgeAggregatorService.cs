namespace UniversalBridges.Module.Services;

/// <summary>
/// Universal bridge aggregator — discovers best bridge route across all integrated
/// protocols (KoreBridge, Wormhole, LayerZero, Stargate, Across, Hop, Synapse),
/// executes optimised transfers, and tracks cross-chain state.
/// </summary>
public interface IUniversalBridgeAggregatorService
{
    // ── Route Discovery ───────────────────────────────────────────────────────
    Task<IReadOnlyList<BridgeRouteDto>> GetAllRoutesAsync(BridgeRouteRequestDto request, CancellationToken ct = default);
    Task<BridgeRouteDto>                GetBestRouteAsync(BridgeRouteRequestDto request, BridgeOptimisationMode mode, CancellationToken ct = default);
    Task<BridgeRouteDto>                GetRouteAsync(string routeId, string correlationId, CancellationToken ct = default);

    // ── Execution ─────────────────────────────────────────────────────────────
    Task<UniversalBridgeResultDto>      ExecuteBridgeAsync(ExecuteBridgeRequestDto request, CancellationToken ct = default);
    Task<UniversalBridgeStatusDto>      GetTransferStatusAsync(string transferId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<UniversalBridgeStatusDto>> GetActiveTransfersAsync(string walletAddress, string correlationId, CancellationToken ct = default);
    Task<UniversalBridgeResultDto>      RetryFailedTransferAsync(string transferId, string correlationId, CancellationToken ct = default);

    // ── Protocol Health ───────────────────────────────────────────────────────
    Task<IReadOnlyList<BridgeProtocolStatusDto>> GetProtocolStatusesAsync(string correlationId, CancellationToken ct = default);
    Task<BridgeProtocolStatusDto>       GetProtocolStatusAsync(string protocolId, string correlationId, CancellationToken ct = default);

    // ── Liquidity Intelligence ────────────────────────────────────────────────
    Task<AggregateLiquidityDto>         GetAggregateLiquidityAsync(string assetSymbol, string chainId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<string>>         GetSupportedChainPairsAsync(string assetSymbol, string correlationId, CancellationToken ct = default);
    Task<UniversalBridgeStatsDto>       GetAggregatorStatsAsync(string correlationId, CancellationToken ct = default);
}

public enum BridgeOptimisationMode { LowestFee, FastestTime, HighestLiquidity, BestRate }

// ── DTOs ─────────────────────────────────────────────────────────────────────

public record BridgeRouteRequestDto(
    string FromChainId, string ToChainId,
    string AssetSymbol, decimal Amount,
    string SenderAddress, string CorrelationId);

public record BridgeRouteDto(
    string RouteId, string ProtocolId, string ProtocolName,
    string FromChainId, string ToChainId, string AssetSymbol,
    decimal InputAmount, decimal OutputAmount,
    decimal TotalFee, decimal FeeUsd,
    int EstimatedSeconds, decimal LiquidityScore,
    DateTimeOffset ValidUntil);

public record ExecuteBridgeRequestDto(
    string RouteId, string SenderAddress,
    string RecipientAddress, string CorrelationId);

public record UniversalBridgeResultDto(
    bool Success, string TransferId, string ProtocolId,
    string OriginTxHash, decimal SentAmount, string AssetSymbol,
    string FromChainId, string ToChainId,
    DateTimeOffset EstimatedArrival, string? ErrorMessage);

public record UniversalBridgeStatusDto(
    string TransferId, string ProtocolId, string Status,
    string FromChainId, string ToChainId, string AssetSymbol,
    decimal SentAmount, decimal? ReceivedAmount,
    string OriginTxHash, string? DestinationTxHash,
    int ConfirmationsRequired, int CurrentConfirmations,
    DateTimeOffset CreatedAt, DateTimeOffset? CompletedAt);

public record BridgeProtocolStatusDto(
    string ProtocolId, string ProtocolName, string Status,
    bool IsOperational, decimal TotalLockedValue,
    decimal UptimePct, int SupportedChains, DateTime LastChecked);

public record AggregateLiquidityDto(
    string AssetSymbol, string ChainId,
    decimal TotalAvailableLiquidity,
    IReadOnlyList<ProtocolLiquidityDto> ByProtocol);

public record ProtocolLiquidityDto(
    string ProtocolId, string ProtocolName,
    decimal Available, decimal FeeBps);

public record UniversalBridgeStatsDto(
    long TotalTransfers, decimal TotalVolumeUsd,
    decimal Volume24hUsd, long Transfers24h,
    decimal AverageFeeUsd, double AverageCompletionSeconds,
    int ActiveProtocols, DateTime AsOf);
