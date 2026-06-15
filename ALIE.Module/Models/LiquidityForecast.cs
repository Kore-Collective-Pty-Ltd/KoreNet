namespace ALIE.Module.Models;

public sealed class LiquidityForecast
{
    public string ForecastId { get; init; } = string.Empty;
    public string AssetId { get; init; } = string.Empty;
    public ForecastType Type { get; init; }
    public decimal PredictedValue { get; init; }
    public decimal ConfidenceScore { get; init; }
    public decimal LowerBound { get; init; }
    public decimal UpperBound { get; init; }
    public TimeSpan Horizon { get; init; }
    public DateTime GeneratedAt { get; init; } = DateTime.UtcNow;
    public string ModelVersion { get; init; } = string.Empty;
    public string Explanation { get; init; } = string.Empty;
    public List<ScenarioSimulation> Scenarios { get; init; } = new();
}

public enum ForecastType
{
    Shortage,
    Surplus,
    Congestion,
    RunRisk,
    SettlementFailureProbability,
    VolatilitySpike,
    RedemptionWave
}

public sealed class ScenarioSimulation
{
    public string ScenarioName { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public decimal Probability { get; init; }
    public decimal Impact { get; init; }
    public Dictionary<string, decimal> Parameters { get; init; } = new();
    public string Outcome { get; init; } = string.Empty;
}
