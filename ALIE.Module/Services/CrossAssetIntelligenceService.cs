using ALIE.Module.Models;
using Fabric.Data.Data.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class CrossAssetIntelligenceService : ICrossAssetIntelligenceService
{
    private readonly ILogger<CrossAssetIntelligenceService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILiquidityTelemetryService _telemetry;

    public CrossAssetIntelligenceService(
        ILogger<CrossAssetIntelligenceService> logger,
        IAuditTrail auditTrail,
        ILiquidityTelemetryService telemetry)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _telemetry = telemetry;
    }

    public async Task<IReadOnlyList<CrossAssetRelationship>> AnalyzeRelationshipsAsync(
        string assetId, CancellationToken ct = default)
    {
        var signals = await _telemetry.GetLatestSignalsAsync(assetId, ct);
        var baseVolatility = signals.FirstOrDefault(s => s.Type == SignalType.VolatilityIndex)?.Value ?? 0.2m;

        var relationships = new List<CrossAssetRelationship>
        {
            BuildRelationship(assetId, "USD-STABLE", 0.95m, 0.8m, baseVolatility),
            BuildRelationship(assetId, "EUR-STABLE", 0.82m, 0.6m, baseVolatility),
            BuildRelationship(assetId, "BTC-VAULT", 0.45m, 0.3m, baseVolatility),
            BuildRelationship(assetId, "ETH-VAULT", 0.52m, 0.35m, baseVolatility),
            BuildRelationship(assetId, "TREASURY-RESERVE", 0.70m, 0.5m, baseVolatility)
        };

        await _auditTrail.LogAsync("ALIE.CrossAssetAnalysis", new
        {
            assetId,
            relationshipCount = relationships.Count,
            maxCorrelation = relationships.Max(r => r.Correlation),
            maxContagionRisk = relationships.Max(r => r.ContagionRisk)
        });

        return relationships;
    }

    public async Task<decimal> CalculateCorrelationAsync(
        string assetIdA, string assetIdB, CancellationToken ct = default)
    {
        var signalsA = await _telemetry.GetLatestSignalsAsync(assetIdA, ct);
        var signalsB = await _telemetry.GetLatestSignalsAsync(assetIdB, ct);

        var volatilityA = signalsA.FirstOrDefault(s => s.Type == SignalType.VolatilityIndex)?.Value ?? 0.3m;
        var volatilityB = signalsB.FirstOrDefault(s => s.Type == SignalType.VolatilityIndex)?.Value ?? 0.3m;

        var correlation = Math.Clamp(1m - Math.Abs(volatilityA - volatilityB), -1m, 1m);

        _logger.LogInformation("Correlation {AssetA} <-> {AssetB}: {Correlation:F4}",
            assetIdA, assetIdB, correlation);

        return Math.Round(correlation, 4);
    }

    public async Task<decimal> CalculateContagionRiskAsync(string assetId, CancellationToken ct = default)
    {
        var relationships = await AnalyzeRelationshipsAsync(assetId, ct);
        if (relationships.Count == 0)
            return 0m;

        var avgContagion = relationships.Average(r => r.ContagionRisk);
        var maxContagion = relationships.Max(r => r.ContagionRisk);
        var riskScore = avgContagion * 0.6m + maxContagion * 0.4m;

        await _auditTrail.LogAsync("ALIE.ContagionRiskCalculated", new
        {
            assetId,
            avgContagion,
            maxContagion,
            riskScore = Math.Round(riskScore, 4)
        });

        return Math.Round(Math.Clamp(riskScore, 0m, 1m), 4);
    }

    public Task<IReadOnlyList<string>> FindSubstitutionPathsAsync(
        string sourceAssetId, string targetAssetId, CancellationToken ct = default)
    {
        IReadOnlyList<string> paths = new List<string>
        {
            $"{sourceAssetId} -> USD-STABLE -> {targetAssetId}",
            $"{sourceAssetId} -> TREASURY-RESERVE -> {targetAssetId}",
            $"{sourceAssetId} -> EUR-STABLE -> USD-STABLE -> {targetAssetId}"
        };

        _logger.LogInformation("Found {Count} substitution paths from {Source} to {Target}",
            paths.Count, sourceAssetId, targetAssetId);

        return Task.FromResult(paths);
    }

    public async Task<decimal> CalculateConcentrationRiskAsync(string entityId, CancellationToken ct = default)
    {
        var signals = await _telemetry.GetLatestSignalsAsync(entityId, ct);
        var exposure = signals.FirstOrDefault(s => s.Type == SignalType.EntityExposure)?.Value ?? 0.3m;
        var depth = signals.FirstOrDefault(s => s.Type == SignalType.PoolDepth)?.Value ?? 0.5m;

        var concentrationRisk = Math.Clamp(exposure / Math.Max(depth, 0.01m) * 0.5m, 0m, 1m);

        await _auditTrail.LogAsync("ALIE.ConcentrationRiskCalculated", new
        {
            entityId,
            exposure,
            depth,
            concentrationRisk = Math.Round(concentrationRisk, 4)
        });

        return Math.Round(concentrationRisk, 4);
    }

    private static CrossAssetRelationship BuildRelationship(
        string assetIdA, string assetIdB, decimal baseCorrelation, decimal baseDependency, decimal volatility)
    {
        var adjustedCorrelation = Math.Clamp(baseCorrelation + (volatility - 0.2m) * 0.1m, -1m, 1m);
        var contagionRisk = Math.Clamp(adjustedCorrelation * baseDependency * 0.5m + volatility * 0.2m, 0m, 1m);
        var systemicContribution = Math.Clamp(adjustedCorrelation * 0.3m + baseDependency * 0.4m + volatility * 0.3m, 0m, 1m);

        return new CrossAssetRelationship
        {
            RelationshipId = $"REL-{Guid.NewGuid():N}",
            AssetIdA = assetIdA,
            AssetIdB = assetIdB,
            Correlation = Math.Round(adjustedCorrelation, 4),
            DependencyScore = Math.Round(baseDependency, 4),
            SystemicRiskContribution = Math.Round(systemicContribution, 4),
            ContagionRisk = Math.Round(contagionRisk, 4),
            SubstitutionPaths = new List<string>
            {
                $"{assetIdA} -> TREASURY-RESERVE -> {assetIdB}",
                $"{assetIdA} -> USD-STABLE -> {assetIdB}"
            }
        };
    }
}
