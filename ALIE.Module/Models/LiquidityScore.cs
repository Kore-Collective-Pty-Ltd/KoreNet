namespace ALIE.Module.Models;

public sealed class LiquidityScore
{
    public string ScoreId { get; init; } = string.Empty;
    public string AssetId { get; init; } = string.Empty;
    public decimal LiquidityHealth { get; init; }
    public decimal Stability { get; init; }
    public decimal Resilience { get; init; }
    public decimal FlowEfficiency { get; init; }
    public decimal SystemicRisk { get; init; }
    public decimal OverallScore { get; init; }
    public DateTime CalculatedAt { get; init; } = DateTime.UtcNow;
    public string ModelVersion { get; init; } = string.Empty;
    public Dictionary<string, decimal> ComponentScores { get; init; } = new();
}

public sealed class SystemLiquidityIndex
{
    public string IndexId { get; init; } = string.Empty;
    public decimal GlobalLiquidityScore { get; init; }
    public decimal SystemicRiskIndex { get; init; }
    public decimal CongestionIndex { get; init; }
    public decimal StabilityIndex { get; init; }
    public int TotalAssetsMonitored { get; init; }
    public int AssetsAtRisk { get; init; }
    public int ActiveInterventions { get; init; }
    public DateTime CalculatedAt { get; init; } = DateTime.UtcNow;
    public Dictionary<string, decimal> RegionalIndices { get; init; } = new();
}
