namespace ALIE.Module.Models;

public sealed class RailMetrics
{
    public string MetricsId { get; init; } = string.Empty;
    public string RailId { get; init; } = string.Empty;
    public string RailName { get; init; } = string.Empty;
    public RailType RailType { get; init; }
    public decimal Latency { get; init; }
    public decimal Reliability { get; init; }
    public decimal Congestion { get; init; }
    public decimal FailureRate { get; init; }
    public decimal Throughput { get; init; }
    public decimal Cost { get; init; }
    public decimal OverallScore { get; init; }
    public bool IsOperational { get; init; }
    public DateTime MeasuredAt { get; init; } = DateTime.UtcNow;
    public Dictionary<string, decimal> AdditionalMetrics { get; init; } = new();
}

public enum RailType
{
    Blockchain,
    Fedwire,
    SWIFT,
    SEPA,
    SASWITCH,
    CBDC,
    Internal,
    CrossBorder
}

public sealed class CrossAssetRelationship
{
    public string RelationshipId { get; init; } = string.Empty;
    public string AssetIdA { get; init; } = string.Empty;
    public string AssetIdB { get; init; } = string.Empty;
    public decimal Correlation { get; init; }
    public decimal DependencyScore { get; init; }
    public decimal SystemicRiskContribution { get; init; }
    public decimal ContagionRisk { get; init; }
    public List<string> SubstitutionPaths { get; init; } = new();
    public DateTime CalculatedAt { get; init; } = DateTime.UtcNow;
}

public sealed class OptimizationResult
{
    public string OptimizationId { get; init; } = string.Empty;
    public OptimizationTarget Target { get; init; }
    public string AssetId { get; init; } = string.Empty;
    public string RecommendedRailId { get; init; } = string.Empty;
    public decimal ExpectedCost { get; init; }
    public decimal ExpectedLatency { get; init; }
    public decimal StabilityScore { get; init; }
    public decimal UtilizationScore { get; init; }
    public decimal SystemicRiskScore { get; init; }
    public List<RoutingStep> RoutingPlan { get; init; } = new();
    public DateTime CalculatedAt { get; init; } = DateTime.UtcNow;
}

public enum OptimizationTarget
{
    MinimizeCost,
    MinimizeLatency,
    MaximizeStability,
    MaximizeUtilization,
    MinimizeSystemicRisk,
    Balanced
}

public sealed class RoutingStep
{
    public int Order { get; init; }
    public string FromEntity { get; init; } = string.Empty;
    public string ToEntity { get; init; } = string.Empty;
    public string RailId { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public decimal EstimatedLatency { get; init; }
    public decimal EstimatedCost { get; init; }
}

public sealed class SovereignContext
{
    public string Platform { get; init; } = string.Empty;
    public string Jurisdiction { get; init; } = string.Empty;
    public List<string> NationPolicies { get; init; } = new();
    public List<string> SovereignRestrictions { get; init; } = new();
    public List<string> CrossBorderLimitations { get; init; } = new();
    public bool IsKoreNet { get; init; }
    public bool IsKoreNation { get; init; }
}
