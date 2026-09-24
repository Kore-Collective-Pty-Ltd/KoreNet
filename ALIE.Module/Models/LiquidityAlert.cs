namespace ALIE.Module.Models;

public sealed class LiquidityAlert
{
    public string AlertId { get; init; } = string.Empty;
    public string AssetId { get; init; } = string.Empty;
    public AlertSeverity Severity { get; init; }
    public AlertCategory Category { get; init; }
    public string Title { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public decimal ThresholdValue { get; init; }
    public decimal CurrentValue { get; init; }
    public bool IsAcknowledged { get; init; }
    public string AcknowledgedBy { get; init; } = string.Empty;
    public DateTime CreatedAt { get; init; } = DateTime.UtcNow;
    public DateTime? AcknowledgedAt { get; init; }
    public string RecommendedAction { get; init; } = string.Empty;
    public string DecisionId { get; init; } = string.Empty;
}

public enum AlertSeverity
{
    Info,
    Warning,
    Critical,
    Emergency
}

public enum AlertCategory
{
    LowLiquidity,
    HighCongestion,
    HighVolatility,
    RunRisk,
    LedgerDrift,
    SettlementFailure,
    RailOutage,
    SystemicRisk,
    ContagionRisk,
    RedemptionSurge
}
