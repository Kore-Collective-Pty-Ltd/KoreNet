namespace ALIE.Module.Models;

public sealed record LiquidityStrategy
{
    public string StrategyId { get; init; } = string.Empty;
    public string Name { get; init; } = string.Empty;
    public StrategyType Type { get; init; }
    public string Version { get; init; } = string.Empty;
    public bool IsActive { get; init; }
    public bool IsSandboxed { get; init; }
    public string Description { get; init; } = string.Empty;
    public string Explanation { get; init; } = string.Empty;
    public Dictionary<string, decimal> Parameters { get; init; } = new();
    public Dictionary<string, decimal> Thresholds { get; init; } = new();
    public List<string> TargetAssets { get; init; } = new();
    public DateTime CreatedAt { get; init; } = DateTime.UtcNow;
    public DateTime? ActivatedAt { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
    public List<StrategyTestResult> TestResults { get; init; } = new();
}

public enum StrategyType
{
    YieldOptimization,
    TreasuryBalancing,
    ReserveAllocation,
    RoutingOptimization,
    CapitalEfficiency,
    ConcentrationReduction,
    ContagionMitigation,
    EmergencyLiquidity
}

public enum StrategyStatus
{
    Draft,
    Testing,
    Active,
    Monitoring,
    Deactivated
}

public sealed class StrategyTestResult
{
    public string TestId { get; init; } = string.Empty;
    public string ScenarioName { get; init; } = string.Empty;
    public bool Passed { get; init; }
    public decimal PerformanceScore { get; init; }
    public DateTime ExecutedAt { get; init; }
    public Dictionary<string, decimal> Metrics { get; init; } = new();
}
