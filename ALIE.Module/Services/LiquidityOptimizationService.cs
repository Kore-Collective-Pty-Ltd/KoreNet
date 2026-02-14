using System.Collections.Concurrent;
using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class LiquidityOptimizationService : ILiquidityOptimizationService
{
    private readonly ILogger<LiquidityOptimizationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IRailIntelligenceService _railIntelligence;
    private readonly ILiquidityTelemetryService _telemetry;
    private readonly ConcurrentBag<OptimizationResult> _history = new();

    public LiquidityOptimizationService(
        ILogger<LiquidityOptimizationService> logger,
        IAuditTrail auditTrail,
        IRailIntelligenceService railIntelligence,
        ILiquidityTelemetryService telemetry)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _railIntelligence = railIntelligence;
        _telemetry = telemetry;
    }

    public async Task<OptimizationResult> OptimizeRoutingAsync(
        string assetId, decimal amount, OptimizationTarget target, CancellationToken ct = default)
    {
        var rails = await _railIntelligence.GetAllRailMetricsAsync(ct);
        var signals = await _telemetry.GetLatestSignalsAsync(assetId, ct);

        var operationalRails = rails.Where(r => r.IsOperational).ToList();
        if (operationalRails.Count == 0)
        {
            _logger.LogWarning("No operational rails available for asset {AssetId}", assetId);
            return CreateFallbackResult(assetId, target);
        }

        var bestRail = target switch
        {
            OptimizationTarget.MinimizeCost => operationalRails.OrderBy(r => r.Cost).First(),
            OptimizationTarget.MinimizeLatency => operationalRails.OrderBy(r => r.Latency).First(),
            OptimizationTarget.MaximizeStability => operationalRails.OrderByDescending(r => r.Reliability).First(),
            OptimizationTarget.MaximizeUtilization => operationalRails.OrderByDescending(r => r.Throughput).First(),
            OptimizationTarget.MinimizeSystemicRisk => operationalRails.OrderBy(r => r.FailureRate).First(),
            OptimizationTarget.Balanced => operationalRails.OrderByDescending(r => r.OverallScore).First(),
            _ => operationalRails.OrderByDescending(r => r.OverallScore).First()
        };

        var result = new OptimizationResult
        {
            OptimizationId = $"OPT-{Guid.NewGuid():N}",
            Target = target,
            AssetId = assetId,
            RecommendedRailId = bestRail.RailId,
            ExpectedCost = Math.Round(bestRail.Cost * amount / 10000m, 2),
            ExpectedLatency = bestRail.Latency,
            StabilityScore = Math.Round(bestRail.Reliability, 4),
            UtilizationScore = Math.Round(bestRail.Throughput / 100m, 4),
            SystemicRiskScore = Math.Round(bestRail.FailureRate, 4),
            RoutingPlan = new List<RoutingStep>
            {
                new()
                {
                    Order = 1,
                    FromEntity = "SourceVault",
                    ToEntity = "TargetVault",
                    RailId = bestRail.RailId,
                    Amount = amount,
                    Currency = "USD",
                    EstimatedLatency = bestRail.Latency,
                    EstimatedCost = Math.Round(bestRail.Cost * amount / 10000m, 2)
                }
            }
        };

        _history.Add(result);

        await _auditTrail.LogAsync("ALIE.RoutingOptimized", new
        {
            optimizationId = result.OptimizationId,
            assetId,
            target = target.ToString(),
            selectedRail = bestRail.RailId,
            expectedCost = result.ExpectedCost,
            expectedLatency = result.ExpectedLatency
        });

        _logger.LogInformation("Routing optimized: {OptId} rail={Rail} target={Target}",
            result.OptimizationId, bestRail.RailId, target);

        return result;
    }

    public async Task<OptimizationResult> OptimizeSettlementAsync(string transferId, CancellationToken ct = default)
    {
        return await OptimizeRoutingAsync(transferId, 0m, OptimizationTarget.MinimizeLatency, ct);
    }

    public async Task<OptimizationResult> OptimizeCollateralUsageAsync(string assetId, CancellationToken ct = default)
    {
        return await OptimizeRoutingAsync(assetId, 0m, OptimizationTarget.MaximizeUtilization, ct);
    }

    public async Task<OptimizationResult> OptimizeLiquidityAllocationAsync(
        IEnumerable<string> assetIds, CancellationToken ct = default)
    {
        var results = new List<OptimizationResult>();
        foreach (var assetId in assetIds)
        {
            var result = await OptimizeRoutingAsync(assetId, 0m, OptimizationTarget.Balanced, ct);
            results.Add(result);
        }

        return results.OrderByDescending(r => r.StabilityScore).FirstOrDefault()
               ?? CreateFallbackResult("system", OptimizationTarget.Balanced);
    }

    public Task<IReadOnlyList<OptimizationResult>> GetOptimizationHistoryAsync(
        string assetId, int limit = 50, CancellationToken ct = default)
    {
        IReadOnlyList<OptimizationResult> result = _history
            .Where(o => o.AssetId == assetId)
            .OrderByDescending(o => o.CalculatedAt)
            .Take(limit)
            .ToList();

        return Task.FromResult(result);
    }

    private static OptimizationResult CreateFallbackResult(string assetId, OptimizationTarget target) =>
        new()
        {
            OptimizationId = $"OPT-FALLBACK-{Guid.NewGuid():N}",
            Target = target,
            AssetId = assetId,
            RecommendedRailId = "internal-fallback",
            ExpectedCost = 0m,
            ExpectedLatency = 0m,
            StabilityScore = 0m,
            UtilizationScore = 0m,
            SystemicRiskScore = 1m,
            RoutingPlan = new List<RoutingStep>()
        };
}
