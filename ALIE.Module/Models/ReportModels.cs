namespace ALIE.Module.Models;

public sealed class LiquidityReport
{
    public string ReportId { get; init; } = string.Empty;
    public ReportType Type { get; init; }
    public DateTime PeriodStart { get; init; }
    public DateTime PeriodEnd { get; init; }
    public DateTime GeneratedAt { get; init; } = DateTime.UtcNow;
    public SystemLiquidityIndex SystemIndex { get; init; } = new();
    public List<LiquidityScore> AssetScores { get; init; } = new();
    public List<LiquidityAlert> Alerts { get; init; } = new();
    public List<LiquidityAction> Interventions { get; init; } = new();
    public List<RailMetrics> RailPerformance { get; init; } = new();
    public Dictionary<string, decimal> SummaryMetrics { get; init; } = new();
    public string Narrative { get; init; } = string.Empty;
}

public enum ReportType
{
    DailyLiquidity,
    StabilityReport,
    TreasuryEfficiency,
    RailPerformance,
    SystemicRisk,
    ComplianceReport,
    AdHoc
}

public sealed class DashboardSnapshot
{
    public string SnapshotId { get; init; } = string.Empty;
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
    public SystemLiquidityIndex SystemIndex { get; init; } = new();
    public List<AssetHeatmapEntry> AssetHeatmap { get; init; } = new();
    public List<RailMetrics> RailEfficiency { get; init; } = new();
    public List<RiskSurfacePoint> RiskSurface { get; init; } = new();
    public List<LiquidityForecast> ForecastTimelines { get; init; } = new();
    public List<LiquidityAlert> ActiveAlerts { get; init; } = new();
    public List<AnomalyEntry> Anomalies { get; init; } = new();
}

public sealed class AssetHeatmapEntry
{
    public string AssetId { get; init; } = string.Empty;
    public string AssetName { get; init; } = string.Empty;
    public decimal LiquidityHealth { get; init; }
    public decimal Stability { get; init; }
    public decimal SystemicRisk { get; init; }
    public string HeatLevel { get; init; } = string.Empty;
}

public sealed class RiskSurfacePoint
{
    public string AssetId { get; init; } = string.Empty;
    public decimal ProbabilityOfDefault { get; init; }
    public decimal LossGivenDefault { get; init; }
    public decimal ExposureAtDefault { get; init; }
    public decimal ContagionProbability { get; init; }
}

public sealed class AnomalyEntry
{
    public string AnomalyId { get; init; } = string.Empty;
    public string AssetId { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public decimal DeviationScore { get; init; }
    public DateTime DetectedAt { get; init; }
    public bool IsResolved { get; init; }
}

public sealed record ReportSubscription
{
    public string SubscriptionId { get; init; } = string.Empty;
    public string SubscriberId { get; init; } = string.Empty;
    public ReportType ReportType { get; init; }
    public string Frequency { get; init; } = string.Empty;
    public string DeliveryChannel { get; init; } = string.Empty;
    public bool IsActive { get; init; }
    public DateTime CreatedAt { get; init; } = DateTime.UtcNow;
}
