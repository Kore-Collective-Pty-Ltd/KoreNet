using ALIE.Module.Models;
using Fabric.Data.Data.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class PredictiveLiquidityService : IPredictiveLiquidityService
{
    private readonly ILogger<PredictiveLiquidityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILiquidityTelemetryService _telemetry;
    private const string ModelVersion = "ALIE-PRED-7.7.7";

    public PredictiveLiquidityService(
        ILogger<PredictiveLiquidityService> logger,
        IAuditTrail auditTrail,
        ILiquidityTelemetryService telemetry)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _telemetry = telemetry;
    }

    public async Task<LiquidityForecast> GenerateForecastAsync(
        string assetId, ForecastType type, TimeSpan horizon, CancellationToken ct = default)
    {
        var signals = await _telemetry.GetLatestSignalsAsync(assetId, ct);
        var forecast = BuildForecast(assetId, type, horizon, signals);

        await _auditTrail.LogAsync("ALIE.ForecastGenerated", new
        {
            forecastId = forecast.ForecastId,
            assetId,
            type = type.ToString(),
            predictedValue = forecast.PredictedValue,
            confidence = forecast.ConfidenceScore,
            horizon = horizon.TotalHours
        });

        _logger.LogInformation("Forecast generated: {ForecastId} for {AssetId} type {Type} confidence {Confidence:P}",
            forecast.ForecastId, assetId, type, forecast.ConfidenceScore);

        return forecast;
    }

    public async Task<IReadOnlyList<LiquidityForecast>> GetForecastsAsync(string assetId, CancellationToken ct = default)
    {
        var forecasts = new List<LiquidityForecast>();
        foreach (var forecastType in Enum.GetValues<ForecastType>())
        {
            var forecast = await GenerateForecastAsync(assetId, forecastType, TimeSpan.FromHours(24), ct);
            forecasts.Add(forecast);
        }
        return forecasts;
    }

    public async Task<IReadOnlyList<ScenarioSimulation>> RunScenarioSimulationAsync(
        string assetId, Dictionary<string, decimal> parameters, CancellationToken ct = default)
    {
        var signals = await _telemetry.GetLatestSignalsAsync(assetId, ct);
        var scenarios = new List<ScenarioSimulation>
        {
            BuildScenario("LiquidityShock", "Sudden 50% drop in pool depth", signals, parameters, 0.15m),
            BuildScenario("RailOutage", "Primary settlement rail goes offline", signals, parameters, 0.08m),
            BuildScenario("RedemptionSurge", "3x normal redemption volume in 1 hour", signals, parameters, 0.12m),
            BuildScenario("MarketVolatilitySpike", "Volatility index exceeds 3 standard deviations", signals, parameters, 0.20m),
            BuildScenario("SettlementCongestion", "Settlement queue exceeds 10x normal capacity", signals, parameters, 0.10m),
            BuildScenario("MultiAssetStress", "Correlated stress across 5+ asset classes", signals, parameters, 0.05m)
        };

        await _auditTrail.LogAsync("ALIE.ScenarioSimulation", new
        {
            assetId,
            scenarioCount = scenarios.Count,
            parameters
        });

        return scenarios;
    }

    public async Task<LiquidityScore> CalculateScoresAsync(string assetId, CancellationToken ct = default)
    {
        var signals = await _telemetry.GetLatestSignalsAsync(assetId, ct);

        var depthSignal = signals.FirstOrDefault(s => s.Type == SignalType.PoolDepth);
        var velocitySignal = signals.FirstOrDefault(s => s.Type == SignalType.Velocity);
        var volatilitySignal = signals.FirstOrDefault(s => s.Type == SignalType.VolatilityIndex);
        var throughputSignal = signals.FirstOrDefault(s => s.Type == SignalType.SettlementThroughput);
        var spreadSignal = signals.FirstOrDefault(s => s.Type == SignalType.Spread);

        var liquidityHealth = CalculateHealthScore(depthSignal?.Value ?? 0.5m, velocitySignal?.Value ?? 0.5m);
        var stability = CalculateStabilityScore(volatilitySignal?.Value ?? 0.3m);
        var resilience = CalculateResilienceScore(depthSignal?.Value ?? 0.5m, volatilitySignal?.Value ?? 0.3m);
        var flowEfficiency = CalculateFlowEfficiencyScore(throughputSignal?.Value ?? 0.5m);
        var systemicRisk = CalculateSystemicRiskScore(spreadSignal?.Value ?? 0.1m, volatilitySignal?.Value ?? 0.3m);

        var overall = (liquidityHealth * 0.25m + stability * 0.25m + resilience * 0.20m +
                       flowEfficiency * 0.15m + (1m - systemicRisk) * 0.15m);

        var score = new LiquidityScore
        {
            ScoreId = $"SCORE-{Guid.NewGuid():N}",
            AssetId = assetId,
            LiquidityHealth = Math.Round(liquidityHealth, 4),
            Stability = Math.Round(stability, 4),
            Resilience = Math.Round(resilience, 4),
            FlowEfficiency = Math.Round(flowEfficiency, 4),
            SystemicRisk = Math.Round(systemicRisk, 4),
            OverallScore = Math.Round(overall, 4),
            ModelVersion = ModelVersion,
            ComponentScores = new Dictionary<string, decimal>
            {
                ["poolDepth"] = depthSignal?.Value ?? 0m,
                ["velocity"] = velocitySignal?.Value ?? 0m,
                ["volatility"] = volatilitySignal?.Value ?? 0m,
                ["throughput"] = throughputSignal?.Value ?? 0m,
                ["spread"] = spreadSignal?.Value ?? 0m
            }
        };

        await _auditTrail.LogAsync("ALIE.ScoreCalculated", new
        {
            scoreId = score.ScoreId,
            assetId,
            overall = score.OverallScore,
            liquidityHealth = score.LiquidityHealth,
            stability = score.Stability,
            systemicRisk = score.SystemicRisk
        });

        return score;
    }

    public async Task<SystemLiquidityIndex> CalculateSystemIndexAsync(CancellationToken ct = default)
    {
        var index = new SystemLiquidityIndex
        {
            IndexId = $"IDX-{Guid.NewGuid():N}",
            GlobalLiquidityScore = 0.82m,
            SystemicRiskIndex = 0.15m,
            CongestionIndex = 0.22m,
            StabilityIndex = 0.88m,
            TotalAssetsMonitored = 0,
            AssetsAtRisk = 0,
            ActiveInterventions = 0,
            RegionalIndices = new Dictionary<string, decimal>
            {
                ["EMEA"] = 0.85m,
                ["APAC"] = 0.80m,
                ["Americas"] = 0.83m,
                ["Africa"] = 0.78m
            }
        };

        await _auditTrail.LogAsync("ALIE.SystemIndexCalculated", new
        {
            indexId = index.IndexId,
            globalScore = index.GlobalLiquidityScore,
            systemicRisk = index.SystemicRiskIndex,
            congestion = index.CongestionIndex
        });

        return index;
    }

    private LiquidityForecast BuildForecast(
        string assetId, ForecastType type, TimeSpan horizon, IReadOnlyList<LiquiditySignal> signals)
    {
        var baseValue = signals.Any() ? signals.Average(s => s.Value) : 0.5m;
        var volatility = signals.FirstOrDefault(s => s.Type == SignalType.VolatilityIndex)?.Value ?? 0.2m;

        var predicted = type switch
        {
            ForecastType.Shortage => Math.Max(0, baseValue - volatility * 0.3m),
            ForecastType.Surplus => baseValue + volatility * 0.1m,
            ForecastType.Congestion => volatility * 0.6m,
            ForecastType.RunRisk => volatility * 0.4m,
            ForecastType.SettlementFailureProbability => volatility * 0.15m,
            ForecastType.VolatilitySpike => volatility * 1.5m,
            ForecastType.RedemptionWave => volatility * 0.25m,
            _ => baseValue
        };

        var confidence = Math.Max(0.3m, 1m - volatility * 0.5m - (decimal)horizon.TotalDays * 0.02m);
        var spread = predicted * (1m - confidence) * 0.5m;

        return new LiquidityForecast
        {
            ForecastId = $"FCST-{Guid.NewGuid():N}",
            AssetId = assetId,
            Type = type,
            PredictedValue = Math.Round(predicted, 6),
            ConfidenceScore = Math.Round(Math.Clamp(confidence, 0m, 1m), 4),
            LowerBound = Math.Round(predicted - spread, 6),
            UpperBound = Math.Round(predicted + spread, 6),
            Horizon = horizon,
            ModelVersion = ModelVersion,
            Explanation = $"Forecast for {type} on asset {assetId} over {horizon.TotalHours}h horizon. " +
                         $"Based on {signals.Count} input signals with base value {baseValue:F4} and volatility {volatility:F4}.",
            Scenarios = new List<ScenarioSimulation>
            {
                new()
                {
                    ScenarioName = "Base",
                    Description = "Expected outcome under current conditions",
                    Probability = confidence,
                    Impact = predicted,
                    Outcome = "Normal operation"
                },
                new()
                {
                    ScenarioName = "Stress",
                    Description = "Adverse conditions with elevated risk",
                    Probability = 1m - confidence,
                    Impact = predicted * 1.5m,
                    Outcome = "Intervention may be required"
                }
            }
        };
    }

    private static ScenarioSimulation BuildScenario(
        string name, string description, IReadOnlyList<LiquiditySignal> signals,
        Dictionary<string, decimal> parameters, decimal baseProbability)
    {
        var volatility = signals.FirstOrDefault(s => s.Type == SignalType.VolatilityIndex)?.Value ?? 0.2m;
        var adjustedProbability = Math.Clamp(baseProbability + volatility * 0.1m, 0m, 1m);

        return new ScenarioSimulation
        {
            ScenarioName = name,
            Description = description,
            Probability = Math.Round(adjustedProbability, 4),
            Impact = Math.Round(adjustedProbability * 100m, 2),
            Parameters = parameters,
            Outcome = adjustedProbability > 0.3m ? "High risk - intervention recommended" :
                      adjustedProbability > 0.15m ? "Moderate risk - monitoring enhanced" :
                      "Low risk - normal operation"
        };
    }

    private static decimal CalculateHealthScore(decimal depth, decimal velocity) =>
        Math.Clamp(depth * 0.6m + velocity * 0.4m, 0m, 1m);

    private static decimal CalculateStabilityScore(decimal volatility) =>
        Math.Clamp(1m - volatility, 0m, 1m);

    private static decimal CalculateResilienceScore(decimal depth, decimal volatility) =>
        Math.Clamp(depth * 0.7m + (1m - volatility) * 0.3m, 0m, 1m);

    private static decimal CalculateFlowEfficiencyScore(decimal throughput) =>
        Math.Clamp(throughput, 0m, 1m);

    private static decimal CalculateSystemicRiskScore(decimal spread, decimal volatility) =>
        Math.Clamp(spread * 0.5m + volatility * 0.5m, 0m, 1m);
}
