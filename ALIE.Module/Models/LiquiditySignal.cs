namespace ALIE.Module.Models;

public sealed record LiquiditySignal
{
    public string SignalId { get; init; } = string.Empty;
    public string AssetId { get; init; } = string.Empty;
    public SignalType Type { get; init; }
    public decimal Value { get; init; }
    public string Unit { get; init; } = string.Empty;
    public string Source { get; init; } = string.Empty;
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
    public string Signature { get; init; } = string.Empty;
    public bool IsNormalized { get; init; }
    public string DeduplicationKey { get; init; } = string.Empty;
    public Dictionary<string, string> Metadata { get; init; } = new();
}

public enum SignalType
{
    AssetLiquidityLevel,
    PoolDepth,
    Spread,
    Velocity,
    TransferFlow,
    SettlementThroughput,
    RedemptionPressure,
    MintRate,
    BurnRate,
    LedgerDrift,
    CrossRailLatency,
    TreasuryBalance,
    EntityExposure,
    VolatilityIndex,
    CongestionIndex
}
