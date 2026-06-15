using System.Collections.Concurrent;
using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class LiquidityReportingService : ILiquidityReportingService
{
    private readonly ILogger<LiquidityReportingService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IPredictiveLiquidityService _predictive;
    private readonly IRailIntelligenceService _railIntelligence;
    private readonly IInterventionEngineService _interventionEngine;
    private readonly ConcurrentDictionary<string, LiquidityReport> _reports = new();
    private readonly ConcurrentDictionary<string, ReportSubscription> _subscriptions = new();

    public LiquidityReportingService(
        ILogger<LiquidityReportingService> logger,
        IAuditTrail auditTrail,
        IPredictiveLiquidityService predictive,
        IRailIntelligenceService railIntelligence,
        IInterventionEngineService interventionEngine)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _predictive = predictive;
        _railIntelligence = railIntelligence;
        _interventionEngine = interventionEngine;
    }

    public async Task<LiquidityReport> GenerateReportAsync(
        ReportType type, DateTime? periodStart = null, DateTime? periodEnd = null,
        CancellationToken ct = default)
    {
        var start = periodStart ?? DateTime.UtcNow.Date;
        var end = periodEnd ?? DateTime.UtcNow;

        var systemIndex = await _predictive.CalculateSystemIndexAsync(ct);
        var railMetrics = await _railIntelligence.GetAllRailMetricsAsync(ct);
        var activeActions = await _interventionEngine.GetActiveActionsAsync(ct);

        var report = new LiquidityReport
        {
            ReportId = $"RPT-{Guid.NewGuid():N}",
            Type = type,
            PeriodStart = start,
            PeriodEnd = end,
            SystemIndex = systemIndex,
            AssetScores = new List<LiquidityScore>(),
            Alerts = new List<LiquidityAlert>(),
            Interventions = activeActions.ToList(),
            RailPerformance = railMetrics.ToList(),
            SummaryMetrics = new Dictionary<string, decimal>
            {
                ["globalLiquidityScore"] = systemIndex.GlobalLiquidityScore,
                ["systemicRiskIndex"] = systemIndex.SystemicRiskIndex,
                ["congestionIndex"] = systemIndex.CongestionIndex,
                ["stabilityIndex"] = systemIndex.StabilityIndex,
                ["totalAssetsMonitored"] = systemIndex.TotalAssetsMonitored,
                ["activeInterventions"] = activeActions.Count,
                ["averageRailReliability"] = railMetrics.Any() ? Math.Round(railMetrics.Average(r => r.Reliability), 4) : 0m,
                ["averageRailLatency"] = railMetrics.Any() ? Math.Round(railMetrics.Average(r => r.Latency), 2) : 0m
            },
            Narrative = GenerateNarrative(type, systemIndex, railMetrics, activeActions)
        };

        _reports[report.ReportId] = report;

        await _auditTrail.LogAsync("ALIE.ReportGenerated", new
        {
            reportId = report.ReportId,
            type = type.ToString(),
            periodStart = start,
            periodEnd = end,
            metricCount = report.SummaryMetrics.Count
        });

        _logger.LogInformation("Report generated: {ReportId} type={Type}", report.ReportId, type);

        return report;
    }

    public async Task<DashboardSnapshot> GetDashboardSnapshotAsync(CancellationToken ct = default)
    {
        var systemIndex = await _predictive.CalculateSystemIndexAsync(ct);
        var railMetrics = await _railIntelligence.GetAllRailMetricsAsync(ct);

        var snapshot = new DashboardSnapshot
        {
            SnapshotId = $"SNAP-{Guid.NewGuid():N}",
            SystemIndex = systemIndex,
            AssetHeatmap = GenerateHeatmap(),
            RailEfficiency = railMetrics.ToList(),
            RiskSurface = GenerateRiskSurface(),
            ForecastTimelines = new List<LiquidityForecast>(),
            ActiveAlerts = new List<LiquidityAlert>(),
            Anomalies = new List<AnomalyEntry>()
        };

        _logger.LogInformation("Dashboard snapshot generated: {SnapshotId}", snapshot.SnapshotId);

        return snapshot;
    }

    public async Task<ReportSubscription> SubscribeAsync(
        ReportSubscription subscription, CancellationToken ct = default)
    {
        var created = subscription with
        {
            SubscriptionId = string.IsNullOrEmpty(subscription.SubscriptionId)
                ? $"SUB-{Guid.NewGuid():N}"
                : subscription.SubscriptionId,
            IsActive = true
        };

        _subscriptions[created.SubscriptionId] = created;

        await _auditTrail.LogAsync("ALIE.ReportSubscribed", new
        {
            subscriptionId = created.SubscriptionId,
            subscriberId = created.SubscriberId,
            reportType = created.ReportType.ToString(),
            frequency = created.Frequency,
            channel = created.DeliveryChannel
        });

        return created;
    }

    public async Task UnsubscribeAsync(string subscriptionId, CancellationToken ct = default)
    {
        if (_subscriptions.TryGetValue(subscriptionId, out var sub))
        {
            _subscriptions[subscriptionId] = sub with { IsActive = false };

            await _auditTrail.LogAsync("ALIE.ReportUnsubscribed", new { subscriptionId });
        }
    }

    public Task<IReadOnlyList<ReportSubscription>> GetSubscriptionsAsync(
        string subscriberId, CancellationToken ct = default)
    {
        IReadOnlyList<ReportSubscription> result = _subscriptions.Values
            .Where(s => s.SubscriberId == subscriberId && s.IsActive)
            .ToList();
        return Task.FromResult(result);
    }

    public Task<IReadOnlyList<LiquidityReport>> GetReportHistoryAsync(
        ReportType? type, int limit = 20, CancellationToken ct = default)
    {
        var query = _reports.Values.AsEnumerable();
        if (type.HasValue)
            query = query.Where(r => r.Type == type.Value);

        IReadOnlyList<LiquidityReport> result = query
            .OrderByDescending(r => r.GeneratedAt)
            .Take(limit)
            .ToList();
        return Task.FromResult(result);
    }

    private static string GenerateNarrative(
        ReportType type, SystemLiquidityIndex index,
        IReadOnlyList<RailMetrics> rails, IReadOnlyList<LiquidityAction> actions)
    {
        var riskLevel = index.SystemicRiskIndex > 0.5m ? "elevated" :
                        index.SystemicRiskIndex > 0.3m ? "moderate" : "low";

        return type switch
        {
            ReportType.DailyLiquidity =>
                $"Daily Liquidity Report: Global liquidity score {index.GlobalLiquidityScore:P1} with {riskLevel} systemic risk. " +
                $"{rails.Count} rails monitored with average reliability {(rails.Any() ? rails.Average(r => r.Reliability) : 0):P1}. " +
                $"{actions.Count} active interventions. Congestion index at {index.CongestionIndex:P1}.",

            ReportType.StabilityReport =>
                $"Stability Report: System stability index at {index.StabilityIndex:P1}. " +
                $"Systemic risk index at {index.SystemicRiskIndex:P1} ({riskLevel}). " +
                $"{index.AssetsAtRisk} assets flagged for risk monitoring.",

            ReportType.TreasuryEfficiency =>
                $"Treasury Efficiency Report: Global liquidity {index.GlobalLiquidityScore:P1}. " +
                $"Capital utilization optimized across {index.TotalAssetsMonitored} monitored assets.",

            ReportType.RailPerformance =>
                $"Rail Performance Report: {rails.Count} rails evaluated. " +
                $"Best reliability: {(rails.Any() ? rails.Max(r => r.Reliability) : 0):P1}. " +
                $"Lowest latency: {(rails.Any() ? rails.Min(r => r.Latency) : 0):F1}ms.",

            ReportType.SystemicRisk =>
                $"Systemic Risk Summary: Risk index at {index.SystemicRiskIndex:P1} ({riskLevel}). " +
                $"Congestion: {index.CongestionIndex:P1}. {actions.Count} interventions active. " +
                $"{index.AssetsAtRisk} assets at elevated risk.",

            ReportType.ComplianceReport =>
                $"Compliance Report: System operational with {riskLevel} risk level. " +
                $"{index.TotalAssetsMonitored} assets monitored across jurisdictions. " +
                $"{actions.Count} active interventions under regulatory review.",

            _ => $"ALIE Report: System operational. Global score {index.GlobalLiquidityScore:P1}."
        };
    }

    private static List<AssetHeatmapEntry> GenerateHeatmap() => new()
    {
        new() { AssetId = "USD-STABLE", AssetName = "USD Stablecoin", LiquidityHealth = 0.95m, Stability = 0.98m, SystemicRisk = 0.05m, HeatLevel = "cool" },
        new() { AssetId = "EUR-STABLE", AssetName = "EUR Stablecoin", LiquidityHealth = 0.90m, Stability = 0.95m, SystemicRisk = 0.08m, HeatLevel = "cool" },
        new() { AssetId = "BTC-VAULT", AssetName = "Bitcoin Vault", LiquidityHealth = 0.75m, Stability = 0.65m, SystemicRisk = 0.25m, HeatLevel = "warm" },
        new() { AssetId = "ETH-VAULT", AssetName = "Ethereum Vault", LiquidityHealth = 0.78m, Stability = 0.68m, SystemicRisk = 0.22m, HeatLevel = "warm" },
        new() { AssetId = "TREASURY-RESERVE", AssetName = "Treasury Reserve", LiquidityHealth = 0.92m, Stability = 0.96m, SystemicRisk = 0.03m, HeatLevel = "cool" },
        new() { AssetId = "ZAR-POOL", AssetName = "ZAR Liquidity Pool", LiquidityHealth = 0.82m, Stability = 0.80m, SystemicRisk = 0.15m, HeatLevel = "warm" }
    };

    private static List<RiskSurfacePoint> GenerateRiskSurface() => new()
    {
        new() { AssetId = "USD-STABLE", ProbabilityOfDefault = 0.001m, LossGivenDefault = 0.02m, ExposureAtDefault = 0.95m, ContagionProbability = 0.05m },
        new() { AssetId = "BTC-VAULT", ProbabilityOfDefault = 0.01m, LossGivenDefault = 0.15m, ExposureAtDefault = 0.75m, ContagionProbability = 0.20m },
        new() { AssetId = "ETH-VAULT", ProbabilityOfDefault = 0.008m, LossGivenDefault = 0.12m, ExposureAtDefault = 0.78m, ContagionProbability = 0.18m },
        new() { AssetId = "TREASURY-RESERVE", ProbabilityOfDefault = 0.0005m, LossGivenDefault = 0.01m, ExposureAtDefault = 0.92m, ContagionProbability = 0.02m }
    };
}
