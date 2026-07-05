using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using GSSC.Module.Data;
using GSSC.Module.Entities;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class SRIComputationService : ISRIComputationService
{
    private readonly GSSCDbContext _db;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<SRIComputationService> _logger;

    private const double WeightAssetRisk = 0.20;
    private const double WeightLiquidityHealth = 0.20;
    private const double WeightRailReliability = 0.15;
    private const double WeightDependencyFragility = 0.15;
    private const double WeightIdentityAnomaly = 0.15;
    private const double WeightSovereignConstraint = 0.15;

    public SRIComputationService(GSSCDbContext db, ISimulationContext simCtx, ILogger<SRIComputationService> logger)
    {
        _db = db;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<SRISnapshot> ComputeCurrentSRIAsync()
    {
        var windowStart = DateTime.UtcNow.AddHours(-1);
        var isSimulation = false;
        var signals = await _db.SystemicSignals
            .Where(s => s.Timestamp >= windowStart && !s.Deduplicated && s.IsSimulation == isSimulation)
            .ToListAsync();

        var assetRisk = ComputeCategoryScore(signals, nameof(SignalCategory.AssetRisk));
        var liquidityHealth = ComputeCategoryScore(signals, nameof(SignalCategory.LiquidityHealth));
        var railReliability = ComputeCategoryScore(signals, nameof(SignalCategory.RailReliability));
        var dependencyFragility = ComputeCategoryScore(signals, nameof(SignalCategory.CrossIntegrationDependency));
        var identityAnomaly = ComputeCategoryScore(signals, nameof(SignalCategory.IdentityAnomaly));
        var sovereignConstraint = ComputeCategoryScore(signals, nameof(SignalCategory.SovereignConstraint));

        var overall = Math.Round(
            assetRisk * WeightAssetRisk +
            liquidityHealth * WeightLiquidityHealth +
            railReliability * WeightRailReliability +
            dependencyFragility * WeightDependencyFragility +
            identityAnomaly * WeightIdentityAnomaly +
            sovereignConstraint * WeightSovereignConstraint, 4);

        overall = Math.Clamp(overall, 0, 100);

        var riskTier = ClassifyRiskTier(overall);
        var prefix = "GSSC-SRI";
        var indexId = $"{prefix}-{Guid.NewGuid():N}"[..28];

        var components = new Dictionary<string, double>
        {
            ["asset_risk"] = assetRisk,
            ["liquidity_health"] = liquidityHealth,
            ["rail_reliability"] = railReliability,
            ["dependency_fragility"] = dependencyFragility,
            ["identity_anomaly"] = identityAnomaly,
            ["sovereign_constraint"] = sovereignConstraint,
            ["signal_count"] = signals.Count
        };

        var indexEntity = new SystemicIndex
        {
            IndexId = indexId,
            OverallScore = overall,
            AssetRiskScore = assetRisk,
            LiquidityHealthScore = liquidityHealth,
            RailReliabilityScore = railReliability,
            DependencyFragilityScore = dependencyFragility,
            IdentityAnomalyScore = identityAnomaly,
            SovereignConstraintScore = sovereignConstraint,
            RiskTier = riskTier.ToString(),
            ComponentsJson = JsonSerializer.Serialize(components),
            Signature = ComputeSignature(indexId, overall),
            IsSimulation = false,
            ComputedAt = DateTime.UtcNow
        };

        _db.SystemicIndices.Add(indexEntity);
        await _db.SaveChangesAsync();

        _logger.LogInformation("Computed SRI={Score} tier={Tier} signals={Count}",
            overall, riskTier, signals.Count);

        return new SRISnapshot(
            indexId, overall, assetRisk, liquidityHealth, railReliability,
            dependencyFragility, identityAnomaly, sovereignConstraint,
            riskTier.ToString(), components, DateTime.UtcNow);
    }

    public async Task<List<SRISnapshot>> GetSRITimelineAsync(DateTime since, int limit)
    {
        var indices = await _db.SystemicIndices
            .Where(i => i.ComputedAt >= since && !i.IsSimulation)
            .OrderByDescending(i => i.ComputedAt)
            .Take(limit)
            .ToListAsync();

        return indices.Select(i => new SRISnapshot(
            i.IndexId, i.OverallScore, i.AssetRiskScore, i.LiquidityHealthScore,
            i.RailReliabilityScore, i.DependencyFragilityScore, i.IdentityAnomalyScore,
            i.SovereignConstraintScore, i.RiskTier,
            JsonSerializer.Deserialize<Dictionary<string, double>>(i.ComponentsJson) ?? new(),
            i.ComputedAt)).ToList();
    }

    public async Task<SRISnapshot?> GetLatestSRIAsync()
    {
        var isSimulation = false;
        var latest = await _db.SystemicIndices
            .Where(i => i.IsSimulation == isSimulation)
            .OrderByDescending(i => i.ComputedAt)
            .FirstOrDefaultAsync();

        if (latest is null) return null;

        return new SRISnapshot(
            latest.IndexId, latest.OverallScore, latest.AssetRiskScore,
            latest.LiquidityHealthScore, latest.RailReliabilityScore,
            latest.DependencyFragilityScore, latest.IdentityAnomalyScore,
            latest.SovereignConstraintScore, latest.RiskTier,
            JsonSerializer.Deserialize<Dictionary<string, double>>(latest.ComponentsJson) ?? new(),
            latest.ComputedAt);
    }

    public RiskTier ClassifyRiskTier(double score) => score switch
    {
        <= 30 => Models.RiskTier.NORMAL,
        <= 55 => Models.RiskTier.ELEVATED,
        <= 75 => Models.RiskTier.HIGH,
        _ => Models.RiskTier.CRITICAL
    };

    private static double ComputeCategoryScore(List<SystemicSignal> signals, string category)
    {
        var categorySignals = signals.Where(s => s.Category == category).ToList();
        if (categorySignals.Count == 0) return 0;

        var severityWeights = new Dictionary<string, double>
        {
            ["INFO"] = 0.1,
            ["LOW"] = 0.25,
            ["MEDIUM"] = 0.5,
            ["HIGH"] = 0.75,
            ["CRITICAL"] = 1.0
        };

        var weightedSum = categorySignals.Sum(s =>
        {
            var weight = severityWeights.GetValueOrDefault(s.Severity, 0.5);
            return Math.Clamp(s.Value * weight, 0, 100);
        });

        return Math.Clamp(weightedSum / Math.Max(categorySignals.Count, 1), 0, 100);
    }

    private static string ComputeSignature(string indexId, double score)
    {
        var data = $"{indexId}:{score}:{DateTime.UtcNow:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexStringLower(bytes);
    }
}
