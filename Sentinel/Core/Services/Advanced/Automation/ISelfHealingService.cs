using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Advanced.Automation;

public interface ISelfHealingService
{
    Task<HealingResult> DetectAndHealAsync(string resourceId, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> PerformHealthCheckAsync(string resourceId, CancellationToken cancellationToken = default);
    Task RegisterHealingStrategyAsync(string issueType, HealingStrategy strategy, CancellationToken cancellationToken = default);
    Task<List<HealingAction>> GetHealingHistoryAsync(string resourceId, CancellationToken cancellationToken = default);
}

public interface IAutoOptimizationService
{
    Task<OptimizationResult> OptimizeResourcesAsync(string resourceId, CancellationToken cancellationToken = default);
    Task<PerformanceTuningResult> TunePerformanceAsync(string applicationId, CancellationToken cancellationToken = default);
    Task<CostOptimizationResult> OptimizeCostsAsync(CancellationToken cancellationToken = default);
    Task<ConfigurationRecommendations> GetConfigurationRecommendationsAsync(string resourceId, CancellationToken cancellationToken = default);
}

public interface IChaosEngineeringService
{
    Task<ChaosExperimentResult> RunChaosExperimentAsync(ChaosExperiment experiment, CancellationToken cancellationToken = default);
    Task<List<ChaosExperiment>> GetExperimentLibraryAsync(CancellationToken cancellationToken = default);
    Task<ResilienceScore> CalculateResilienceScoreAsync(string applicationId, CancellationToken cancellationToken = default);
}

public class HealingResult
{
    public bool WasHealed { get; set; }
    public List<string> ActionsPerformed { get; set; } = new();
    public string IssueType { get; set; } = string.Empty;
    public TimeSpan HealingDuration { get; set; }
}

public class HealthCheckResult
{
    public string ResourceId { get; set; } = string.Empty;
    public bool IsHealthy { get; set; }
    public double HealthScore { get; set; }
    public List<HealthIssue> Issues { get; set; } = new();
}

public class HealthIssue
{
    public string IssueType { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
}

public class HealingStrategy
{
    public string StrategyId { get; set; } = string.Empty;
    public string IssueType { get; set; } = string.Empty;
    public List<string> Actions { get; set; } = new();
    public int MaxRetries { get; set; }
}

public class HealingAction
{
    public DateTime Timestamp { get; set; }
    public string IssueType { get; set; } = string.Empty;
    public string ActionTaken { get; set; } = string.Empty;
    public bool Success { get; set; }
}

public class OptimizationResult
{
    public string ResourceId { get; set; } = string.Empty;
    public List<string> OptimizationsApplied { get; set; } = new();
    public Dictionary<string, double> ImprovementMetrics { get; set; } = new();
}

public class PerformanceTuningResult
{
    public string ApplicationId { get; set; } = string.Empty;
    public Dictionary<string, string> TunedParameters { get; set; } = new();
    public double PerformanceImprovement { get; set; }
}

public class CostOptimizationResult
{
    public decimal EstimatedSavings { get; set; }
    public List<CostSavingRecommendation> Recommendations { get; set; } = new();
}

public class CostSavingRecommendation
{
    public string ResourceType { get; set; } = string.Empty;
    public string Recommendation { get; set; } = string.Empty;
    public decimal EstimatedSaving { get; set; }
}

public class ConfigurationRecommendations
{
    public string ResourceId { get; set; } = string.Empty;
    public List<ConfigurationRecommendation> Recommendations { get; set; } = new();
}

public class ConfigurationRecommendation
{
    public string Parameter { get; set; } = string.Empty;
    public string CurrentValue { get; set; } = string.Empty;
    public string RecommendedValue { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
}

public class ChaosExperimentResult
{
    public string ExperimentId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public TimeSpan Duration { get; set; }
    public List<ObservedImpact> Impacts { get; set; } = new();
}

public class ChaosExperiment
{
    public string ExperimentId { get; set; } = string.Empty;
    public string ExperimentType { get; set; } = string.Empty;
    public string TargetResource { get; set; } = string.Empty;
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class ObservedImpact
{
    public string ImpactType { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
}

public class ResilienceScore
{
    public string ApplicationId { get; set; } = string.Empty;
    public double Score { get; set; }
    public Dictionary<string, double> CategoryScores { get; set; } = new();
}
